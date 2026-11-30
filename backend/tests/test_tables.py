"""Tests de integracion de mesas (tables)."""

from __future__ import annotations

import random
from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User


def _unique_table_number(client: TestClient) -> int:
    """Numero de mesa libre (la BD de desarrollo puede tener datos reales)."""
    existing = {t["table_number"] for t in client.get("/v1/tables").json()}
    for _ in range(100):
        candidate = random.randint(1, 999)
        if candidate not in existing:
            return candidate
    raise RuntimeError("No hay numeros de mesa libres")


def test_create_table_admin(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    number = _unique_table_number(client)
    response = client.post("/v1/tables", json={"table_number": number, "label": "Terraza"})
    assert response.status_code == 201
    body = response.json()
    assert body["table_number"] == number
    assert body["status"] == "free"


def test_create_table_allowed_for_waiter(
    client: TestClient, waiter_user: User, login: Callable[[str], None]
) -> None:
    """El mesero tambien puede crear mesas (v1.7)."""
    login(waiter_user.email)
    response = client.post("/v1/tables", json={"table_number": _unique_table_number(client)})
    assert response.status_code == 201


def test_create_table_duplicate_conflict(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    number = _unique_table_number(client)
    client.post("/v1/tables", json={"table_number": number})
    response = client.post("/v1/tables", json={"table_number": number})
    assert response.status_code == 409


def test_update_and_list_tables(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    updated = client.patch(f"/v1/tables/{table['id']}", json={"label": "Ventana"})
    assert updated.status_code == 200
    assert updated.json()["label"] == "Ventana"
    listed = {t["id"]: t for t in client.get("/v1/tables").json()}
    assert listed[table["id"]]["label"] == "Ventana"


def test_delete_table_empty_ok(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    assert client.delete(f"/v1/tables/{table['id']}").status_code == 204


def test_delete_table_with_orders_conflict(
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table = menu["table"]
    assert isinstance(table, dict)

    # El mesero abre una orden en la mesa.
    login(waiter_user.email)
    client.post("/v1/orders", json={"table_id": table["id"]})

    # El admin intenta borrar la mesa con ordenes -> 409.
    login(admin_user.email)
    response = client.delete(f"/v1/tables/{table['id']}")
    assert response.status_code == 409
