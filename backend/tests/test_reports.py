"""Tests de integracion del reporte diario."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User


def _pay_order(client: TestClient, table_id: str, product_id: str, quantity: int) -> None:
    order = client.post("/v1/orders", json={"table_id": table_id}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product_id, "quantity": quantity},
    )
    total = quantity * 5000
    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": total, "method": "cash"},
    )
    assert response.status_code == 200


def test_daily_report_counts_only_paid_orders(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    _pay_order(client, table["id"], product["id"], quantity=2)

    report = client.get("/v1/reports/daily").json()
    # Aserciones relativas: la BD compartida puede tener ventas de otros.
    by_table = [r for r in report["by_table"] if r["table_number"] == table["table_number"]]
    assert by_table == [{"table_number": table["table_number"], "total": 10000}]
    by_product = [r for r in report["by_product"] if r["name"] == product["name"]]
    assert by_product == [{"name": product["name"], "qty": 2, "revenue": 10000}]
    assert report["total"] >= 10000


def test_daily_report_excludes_unpaid_orders(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    order = client.post("/v1/orders", json={"table_id": table["id"]}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product["id"], "quantity": 1},
    )

    report = client.get("/v1/reports/daily").json()
    # La orden sin pagar de esta mesa no aporta: aserciones relativas.
    assert all(r["table_number"] != table["table_number"] for r in report["by_table"])
    assert all(r["name"] != product["name"] for r in report["by_product"])


def test_daily_report_requires_auth(client: TestClient) -> None:
    assert client.get("/v1/reports/daily").status_code == 401
