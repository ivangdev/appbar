"""Tests de hardening y nuevas reglas de v1.6.

- Errores con {code, detail}.
- Idempotencia de pagos (Idempotency-Key).
- Mesas archivadas y reutilizacion de numero.
- Constraints de BD (sin SELECT previo).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User


def _setup_order(
    client: TestClient, menu: dict[str, object], login: Callable[[str], None], waiter: User
) -> dict[str, object]:
    """Abre una orden con 2 unidades (total 10000)."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter.email)
    order = client.post("/v1/orders", json={"table_id": table["id"]}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product["id"], "quantity": 2},
    )
    return {"order": order, "table": table}


def test_error_response_has_code_and_detail(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Los 404/409 devuelven el contrato {code, detail}."""
    login(admin_user.email)
    response = client.delete(f"/v1/categories/{uuid.uuid4()}")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not_found"
    assert "detail" in body


def test_payment_idempotency_key_does_not_double_charge(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Reenviar el mismo Idempotency-Key no crea un segundo pago."""
    ctx = _setup_order(client, menu, login, waiter_user)
    order = ctx["order"]
    assert isinstance(order, dict)

    key = str(uuid.uuid4())
    payload = {"amount": 10000, "method": "cash"}

    first = client.post(
        f"/v1/orders/{order['id']}/pay",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert first.status_code == 200
    first_payment_id = first.json()["payment"]["id"]

    second = client.post(
        f"/v1/orders/{order['id']}/pay",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert second.status_code == 200
    assert second.json()["payment"]["id"] == first_payment_id

    # Solo hay un pago en la orden.
    history = client.get("/v1/orders/history").json()
    order_data = next(o for o in history if o["id"] == order["id"])
    assert len(order_data["payments"]) == 1


def test_different_idempotency_keys_create_two_payments(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Dos claves distintas en pagos parciales si crean dos pagos."""
    ctx = _setup_order(client, menu, login, waiter_user)
    order = ctx["order"]
    assert isinstance(order, dict)

    item = client.get(f"/v1/orders?table_id={ctx['table']['id']}").json()["items"][0]

    first = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={
            "amount": 5000,
            "method": "cash",
            "allocations": [{"item_id": item["id"], "quantity": 1}],
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert first.status_code == 200

    second = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={
            "amount": 5000,
            "method": "nequi",
            "allocations": [{"item_id": item["id"], "quantity": 1}],
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert second.status_code == 200

    # La orden ya no esta activa (quedo paid); la leemos del historial.
    history = client.get("/v1/orders/history").json()
    order_data = next(o for o in history if o["id"] == order["id"])
    assert len(order_data["payments"]) == 2


def test_table_archived_after_full_payment_and_number_reused(
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Pagar archiva la mesa; un admin puede crear otra con el mismo numero."""
    ctx = _setup_order(client, menu, login, waiter_user)
    order = ctx["order"]
    table = ctx["table"]
    assert isinstance(order, dict) and isinstance(table, dict)

    paid = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 10000, "method": "cash"},
    )
    assert paid.status_code == 200

    # La mesa original ya no esta activa.
    active_ids = {t["id"] for t in client.get("/v1/tables").json()}
    assert table["id"] not in active_ids

    # El admin puede verla archivada.
    login(admin_user.email)
    archived = [
        t for t in client.get("/v1/tables?include_inactive=true").json() if t["id"] == table["id"]
    ]
    assert len(archived) == 1
    assert archived[0]["is_active"] is False

    # Se puede crear una nueva mesa con el mismo numero.
    new = client.post("/v1/tables", json={"table_number": table["table_number"]})
    assert new.status_code == 201
    assert new.json()["table_number"] == table["table_number"]
    assert new.json()["id"] != table["id"]
    assert new.json()["is_active"] is True


def test_active_table_number_cannot_be_reused(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    """No se puede crear una mesa con el numero de una mesa activa."""
    login(admin_user.email)
    table = client.post("/v1/tables", json={"table_number": 777}).json()

    response = client.post("/v1/tables", json={"table_number": 777})
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "conflict"

    # Limpieza para no dejar datos de prueba colgados.
    client.delete(f"/v1/tables/{table['id']}")


def test_cannot_archive_table_with_active_order(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Archivar una mesa con orden activa devuelve 409."""
    table = menu["table"]
    assert isinstance(table, dict)
    login(waiter_user.email)
    client.post("/v1/orders", json={"table_id": table["id"]})

    response = client.post(f"/v1/tables/{table['id']}/archive")
    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


def test_duplicate_category_name_conflict(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Crear dos categorias con el mismo nombre devuelve 409 con codigo estable."""
    login(admin_user.email)
    name = f"Categoria-{uuid.uuid4().hex[:8]}"
    assert client.post("/v1/categories", json={"name": name}).status_code == 201

    response = client.post("/v1/categories", json={"name": name})
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "conflict"


def test_duplicate_sku_conflict(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Crear dos productos con el mismo SKU devuelve 409 con codigo estable."""
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8].upper()
    category = client.post("/v1/categories", json={"name": f"Cat {suffix}"}).json()
    sku = f"SKU-{suffix}"

    first = client.post(
        "/v1/products",
        json={
            "name": f"Prod 1 {suffix}",
            "category_id": category["id"],
            "price": 1000,
            "sku": sku,
        },
    )
    assert first.status_code == 201

    second = client.post(
        "/v1/products",
        json={
            "name": f"Prod 2 {suffix}",
            "category_id": category["id"],
            "price": 2000,
            "sku": sku,
        },
    )
    assert second.status_code == 409
    assert second.json()["code"] == "conflict"
