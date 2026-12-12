"""Tests de integracion de ordenes e items."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User


def _open_order(client: TestClient, table_id: str) -> dict[str, object]:
    response = client.post("/v1/orders", json={"table_id": table_id})
    assert response.status_code == 201
    return response.json()


def _add_item(client: TestClient, order_id: str, product_id: str, quantity: int = 1) -> dict:
    response = client.post(
        f"/v1/orders/{order_id}/items",
        json={"product_id": product_id, "quantity": quantity},
    )
    assert response.status_code == 201
    return response.json()


def test_open_order_sets_table_occupied(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
    table_status: Callable[[str], str],
) -> None:
    table = menu["table"]
    assert isinstance(table, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    assert order["status"] == "open"

    assert table_status(table["id"]) == "occupied"


def test_open_second_order_conflict(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table = menu["table"]
    assert isinstance(table, dict)
    login(waiter_user.email)
    _open_order(client, table["id"])
    response = client.post("/v1/orders", json={"table_id": table["id"]})
    assert response.status_code == 409


def test_add_item_snapshots_price(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    item = _add_item(client, order["id"], product["id"], quantity=2)
    assert item["unit_price"] == 5000
    assert item["total_price"] == 10000
    assert item["paid_quantity"] == 0


def test_get_active_order_and_404(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table = menu["table"]
    assert isinstance(table, dict)
    login(waiter_user.email)

    assert client.get(f"/v1/orders?table_id={table['id']}").status_code == 404
    order = _open_order(client, table["id"])
    fetched = client.get(f"/v1/orders?table_id={table['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == order["id"]


def test_update_item_recomputes_total(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    item = _add_item(client, order["id"], product["id"], quantity=1)

    updated = client.patch(f"/v1/orders/items/{item['id']}", json={"quantity": 3})
    assert updated.status_code == 200
    assert updated.json()["total_price"] == 15000

    fetched = client.get(f"/v1/orders?table_id={table['id']}").json()
    assert fetched["total_amount"] == 15000


def test_delete_item(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    item = _add_item(client, order["id"], product["id"])

    assert client.delete(f"/v1/orders/items/{item['id']}").status_code == 204
    fetched = client.get(f"/v1/orders?table_id={table['id']}").json()
    assert fetched["total_amount"] == 0


def test_close_and_cancel_order(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
    table_status: Callable[[str], str],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"])

    closed = client.post(f"/v1/orders/{order['id']}/close")
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    # no se puede cerrar dos veces
    assert client.post(f"/v1/orders/{order['id']}/close").status_code == 409

    cancelled = client.post(f"/v1/orders/{order['id']}/cancel")
    assert cancelled.status_code == 200  # cerrada sin pagos: se puede cancelar
    assert cancelled.json()["status"] == "cancelled"
    assert table_status(table["id"]) == "free"


def test_cancel_open_order_frees_table(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
    table_status: Callable[[str], str],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"])

    cancelled = client.post(f"/v1/orders/{order['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert table_status(table["id"]) == "free"


def test_order_history(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table = menu["table"]
    assert isinstance(table, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    history = client.get("/v1/orders/history")
    assert history.status_code == 200
    # La BD compartida tiene otras ordenes: verificar que la nuestra esta.
    ids = [o["id"] for o in history.json()]
    assert order["id"] in ids


def test_clear_item_notes(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Enviar notes=null borra la nota (no se ignora el null)."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)
    order = _open_order(client, table["id"])
    item = client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product["id"], "quantity": 1, "notes": "sin hielo"},
    ).json()
    assert item["notes"] == "sin hielo"

    cleared = client.patch(f"/v1/orders/items/{item['id']}", json={"notes": None})
    assert cleared.status_code == 200
    assert cleared.json()["notes"] is None


def test_item_order_stable_after_quantity_update(
    client: TestClient,
    db_session: Session,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Subir/bajar la cantidad no debe mover el item de lugar en la orden."""
    table, category, product = menu["table"], menu["category"], menu["product"]
    assert isinstance(table, dict) and isinstance(category, dict) and isinstance(product, dict)

    # La sesion sigue logueada como admin (fixture menu): 2 productos extra.
    suffix = uuid.uuid4().hex[:8]
    product_ids = [str(product["id"])]
    for name in (f"Corona {suffix}", f"Club Colombia {suffix}"):
        created = client.post(
            "/v1/products",
            json={"name": name, "category_id": category["id"], "price": 5000, "cost": 3000},
        )
        assert created.status_code == 201, created.text
        product_ids.append(str(created.json()["id"]))

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    added = [_add_item(client, order["id"], pid) for pid in product_ids]

    # expire_all simula una sesion nueva por request (como en produccion).
    db_session.expire_all()
    before = client.get(f"/v1/orders?table_id={table['id']}").json()
    before_ids = [i["id"] for i in before["items"]]
    assert set(before_ids) == {a["id"] for a in added}

    middle = before["items"][1]
    patched = client.patch(f"/v1/orders/items/{middle['id']}", json={"quantity": 2})
    assert patched.status_code == 200, patched.text

    db_session.expire_all()
    after = client.get(f"/v1/orders?table_id={table['id']}").json()
    assert [i["id"] for i in after["items"]] == before_ids
    assert after["items"][1]["quantity"] == 2
