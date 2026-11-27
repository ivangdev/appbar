"""Tests de integracion del control de inventario simple."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.user import User


def _create_category(client: TestClient, name: str) -> dict[str, object]:
    response = client.post("/v1/categories", json={"name": name})
    assert response.status_code == 201
    return response.json()


def _create_product_with_stock(
    client: TestClient,
    category_id: str,
    name: str,
    stock: int,
    min_stock: int = 0,
) -> dict[str, object]:
    response = client.post(
        "/v1/products",
        json={
            "name": name,
            "category_id": category_id,
            "price": 5000,
            "cost": 3000,
            "stock": stock,
            "min_stock": min_stock,
        },
    )
    assert response.status_code == 201
    return response.json()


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


def _unique_table_number(client: TestClient) -> int:
    import random

    existing = {t["table_number"] for t in client.get("/v1/tables").json()}
    for _ in range(100):
        candidate = random.randint(1, 999)
        if candidate not in existing:
            return candidate
    raise RuntimeError("No hay numeros de mesa libres")


def test_admin_can_set_and_update_stock(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Cervezas Stock")

    created = _create_product_with_stock(client, category["id"], "Poker", stock=10, min_stock=2)
    assert created["stock"] == 10
    assert created["min_stock"] == 2
    assert created["is_low_stock"] is False

    response = client.patch(
        f"/v1/products/{created['id']}",
        json={"stock": 1},
    )
    assert response.status_code == 200
    assert response.json()["is_low_stock"] is True


def test_waiter_cannot_see_stock_fields(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Cervezas Stock Waiter")
    created = _create_product_with_stock(client, category["id"], "Aguila", stock=5)
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    products = client.get("/v1/products").json()
    mine = next(p for p in products if p["id"] == created["id"])
    assert "stock" not in mine
    assert "min_stock" not in mine
    assert "is_low_stock" not in mine


def test_full_payment_deducts_stock(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Stock Deduccion")
    product = _create_product_with_stock(client, category["id"], "Club", stock=5)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"], quantity=2)

    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 10000, "method": "cash"},
    )
    assert response.status_code == 200

    # stock pasa de 5 a 3
    login(admin_user.email)
    fetched = next(p for p in client.get("/v1/products").json() if p["id"] == product["id"])
    assert fetched["stock"] == 3


def test_partial_payment_deducts_stock_proportionally(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Stock Parcial")
    product = _create_product_with_stock(client, category["id"], "Corona", stock=6)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    item = _add_item(client, order["id"], product["id"], quantity=4)

    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={
            "amount": 10000,
            "method": "cash",
            "allocations": [{"item_id": item["id"], "quantity": 2}],
        },
    )
    assert response.status_code == 200

    login(admin_user.email)
    fetched = next(p for p in client.get("/v1/products").json() if p["id"] == product["id"])
    assert fetched["stock"] == 4


def test_payment_fails_when_stock_not_enough(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
    db_session: Session,
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Stock Insuficiente")
    product = _create_product_with_stock(client, category["id"], "Stella", stock=1)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"], quantity=2)

    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 10000, "method": "cash"},
    )
    assert response.status_code == 409
    assert "Stock" in response.json()["detail"]

    # El stock no se descuenta parcialmente.
    product_obj = db_session.get(Product, product["id"])
    assert product_obj is not None
    db_session.refresh(product_obj)
    assert product_obj.stock == 1


def test_cancel_payment_restores_stock(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Stock Cancelacion")
    product = _create_product_with_stock(client, category["id"], "Budweiser", stock=5)
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"], quantity=2)

    payment = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 10000, "method": "cash"},
    ).json()["payment"]

    login(admin_user.email)
    before = next(p for p in client.get("/v1/products").json() if p["id"] == product["id"])
    assert before["stock"] == 3

    # Cualquier rol autorizado (waiter/admin) puede cancelar
    login(waiter_user.email)
    cancel = client.post(f"/v1/payments/{payment['id']}/cancel")
    assert cancel.status_code == 200

    login(admin_user.email)
    after = next(p for p in client.get("/v1/products").json() if p["id"] == product["id"])
    assert after["stock"] == 5


def test_products_without_stock_control_are_not_deducted(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Sin Stock")
    response = client.post(
        "/v1/products",
        json={
            "name": "Shot",
            "category_id": category["id"],
            "price": 8000,
            "cost": 2000,
        },
    )
    assert response.status_code == 201
    product = response.json()
    assert product["stock"] is None
    table = client.post("/v1/tables", json={"table_number": _unique_table_number(client)}).json()
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    order = _open_order(client, table["id"])
    _add_item(client, order["id"], product["id"], quantity=3)

    pay = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": 24000, "method": "cash"},
    )
    assert pay.status_code == 200

    login(admin_user.email)
    fetched = next(p for p in client.get("/v1/products").json() if p["id"] == product["id"])
    assert fetched["stock"] is None


def test_low_stock_report_only_admin(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Alertas Stock")
    product = _create_product_with_stock(client, category["id"], "Heineken", stock=1, min_stock=2)
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    assert client.get("/v1/reports/low-stock").status_code == 403
    client.post("/v1/auth/logout")

    login(admin_user.email)
    report = client.get("/v1/reports/low-stock").json()
    mine = next(r for r in report if r["id"] == product["id"])
    assert mine["stock"] == 1
    assert mine["min_stock"] == 2
    assert mine["category_name"] == "Alertas Stock"
