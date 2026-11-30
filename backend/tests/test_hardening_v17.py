"""Tests de v1.7: gestión de mesas desde /tables por mesero + WebSocket.

- Mesero puede crear, etiquetar, cerrar (archivar) y reutilizar mesas.
- Admin sigue siendo el único que puede eliminar mesas.
- Archivado idempotente: segundo POST /tables/{id}/archive no toca archived_at.
- WebSocket emite table_created al crear y table_archived al archivar.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.user import User


def _unique_table_number(client: TestClient) -> int:
    """Número de mesa libre entre las activas (la BD puede tener datos reales)."""
    existing = {t["table_number"] for t in client.get("/v1/tables").json()}
    for _ in range(100):
        candidate = random.randint(1, 999)
        if candidate not in existing:
            return candidate
    raise RuntimeError("No hay números de mesa libres para los tests")


def _capture_broadcast(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Reemplaza broadcast_event para acumular los eventos emitidos.

    Los servicios importan la funcion por nombre, asi que hay que parchear las
    referencias reales que usan en produccion.
    """
    events: list[dict[str, Any]] = []

    def _fake_broadcast(event: dict[str, Any]) -> None:
        events.append(event)

    monkeypatch.setattr("app.services.tables.broadcast_event", _fake_broadcast)
    monkeypatch.setattr("app.services.orders.broadcast_event", _fake_broadcast)
    return events


def test_waiter_can_create_table_and_emits_table_created(
    client: TestClient,
    waiter_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El mesero crea una mesa y se emite table_created por WS."""
    events = _capture_broadcast(monkeypatch)
    login(waiter_user.email)

    number = _unique_table_number(client)
    response = client.post("/v1/tables", json={"table_number": number, "label": "Terraza 1"})
    assert response.status_code == 201
    body = response.json()
    assert body["table_number"] == number
    assert body["label"] == "Terraza 1"
    assert body["status"] == "free"
    assert body["is_active"] is True

    created_events = [e for e in events if e.get("type") == "table_created"]
    assert len(created_events) == 1
    assert created_events[0]["data"]["table_id"] == body["id"]
    assert created_events[0]["data"]["table_number"] == number
    assert created_events[0]["data"]["label"] == "Terraza 1"


def test_waiter_can_update_table_label(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """El mesero puede cambiar la etiqueta de una mesa existente."""
    login(admin_user.email)
    table = client.post(
        "/v1/tables", json={"table_number": _unique_table_number(client)}
    ).json()

    login(waiter_user.email)
    response = client.patch(f"/v1/tables/{table['id']}", json={"label": "Ventana"})
    assert response.status_code == 200
    assert response.json()["label"] == "Ventana"


def test_waiter_can_archive_free_table_and_reuse_number(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El mesero archiva una mesa libre, se emite table_archived y reutiliza el número."""
    events = _capture_broadcast(monkeypatch)
    login(admin_user.email)
    table = client.post(
        "/v1/tables", json={"table_number": _unique_table_number(client)}
    ).json()

    login(waiter_user.email)
    response = client.post(f"/v1/tables/{table['id']}/archive")
    assert response.status_code == 200
    body = response.json()
    assert body["is_active"] is False
    assert body["archived_at"] is not None

    archived_events = [e for e in events if e.get("type") == "table_archived"]
    assert len(archived_events) == 1
    assert archived_events[0]["data"]["table_id"] == table["id"]
    assert archived_events[0]["data"]["table_number"] == table["table_number"]
    assert archived_events[0]["data"]["archived_at"] is not None

    # El mesero puede crear una nueva mesa con el mismo número.
    reused = client.post("/v1/tables", json={"table_number": table["table_number"]})
    assert reused.status_code == 201
    assert reused.json()["table_number"] == table["table_number"]
    assert reused.json()["id"] != table["id"]
    assert reused.json()["is_active"] is True


def test_waiter_cannot_delete_table(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Eliminar una mesa sigue siendo exclusivo del admin."""
    login(admin_user.email)
    table = client.post(
        "/v1/tables", json={"table_number": _unique_table_number(client)}
    ).json()

    login(waiter_user.email)
    response = client.delete(f"/v1/tables/{table['id']}")
    assert response.status_code == 403


def test_archive_table_is_idempotent(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Archivar dos veces no cambia archived_at ni reemite table_archived."""
    events = _capture_broadcast(monkeypatch)
    login(admin_user.email)
    table = client.post(
        "/v1/tables", json={"table_number": _unique_table_number(client)}
    ).json()

    first = client.post(f"/v1/tables/{table['id']}/archive")
    assert first.status_code == 200
    first_archived_at = first.json()["archived_at"]

    second = client.post(f"/v1/tables/{table['id']}/archive")
    assert second.status_code == 200
    assert second.json()["archived_at"] == first_archived_at
    assert second.json()["is_active"] is False

    archived_events = [e for e in events if e.get("type") == "table_archived"]
    assert len(archived_events) == 1


def test_full_payment_emits_table_archived(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Al pagar el total, se emiten order_paid y table_archived."""
    events = _capture_broadcast(monkeypatch)
    table = menu["table"]
    product = menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    order = client.post("/v1/orders", json={"table_id": table["id"]}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product["id"], "quantity": 2},
    )

    pay = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 10000, "method": "cash"},
    )
    assert pay.status_code == 200

    order_paid = [e for e in events if e.get("type") == "order_paid"]
    assert len(order_paid) == 1
    assert order_paid[0]["data"]["order_id"] == order["id"]
    assert order_paid[0]["data"]["status"] == "paid"

    archived = [e for e in events if e.get("type") == "table_archived"]
    assert len(archived) == 1
    assert archived[0]["data"]["table_id"] == table["id"]
    assert archived[0]["data"]["table_number"] == table["table_number"]
