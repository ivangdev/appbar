"""Tests de analitica (GET /reports/analytics).

Aserciones relativas: la BD de tests puede contener ventas de otras pruebas.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.models.user import User

BOGOTA = ZoneInfo("America/Bogota")


def _sell_paid(
    client: TestClient, table_id: str, product_id: str, quantity: int, unit_price: int
) -> None:
    """Abre orden, agrega items y paga el total (deja la mesa archivada)."""
    order = client.post("/v1/orders", json={"table_id": table_id}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product_id, "quantity": quantity},
    )
    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": quantity * unit_price, "method": "cash"},
    )
    assert response.status_code == 200


def test_analytics_requires_auth(client: TestClient) -> None:
    assert client.get("/v1/reports/analytics").status_code == 401


def test_analytics_admin_sees_margins(
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    _sell_paid(client, table["id"], product["id"], 2, 5000)

    client.post("/v1/auth/logout")
    login(admin_user.email)
    today = dt.datetime.now(BOGOTA).date().isoformat()
    report = client.get(f"/v1/reports/analytics?from={today}&to={today}").json()

    summary = report["summary"]
    # Relativo: puede haber ventas de otros tests en la misma BD.
    assert summary["net_sales"] >= 10000
    assert summary["paid_orders"] >= 1
    assert summary["units_sold"] >= 2
    assert summary["has_costs"] is True
    assert summary["cogs"] is not None and summary["cogs"] >= 6000
    assert summary["gross_profit"] == summary["net_sales"] - summary["cogs"]
    assert summary["average_ticket"] >= 1
    assert 0 <= summary["gross_margin_pct"] <= 100

    mine = [p for p in report["by_product"] if p["name"] == product["name"]]
    assert mine == [
        {
            "name": product["name"],
            "units": 2,
            "revenue": 10000,
            "gross_profit": 10000 - 6000,
        }
    ]

    mine_cat = [
        c
        for c in report["by_category"]
        if c["name"] == menu["category"]["name"]  # type: ignore[union-attr]
    ]
    assert mine_cat and mine_cat[0]["revenue"] == 10000

    mine_table = [t for t in report["by_table"] if t["table_number"] == table["table_number"]]
    assert mine_table == [
        {"table_number": table["table_number"], "revenue": 10000, "paid_orders": 1}
    ]

    # Hoy (Bogota) debe estar en by_day con al menos nuestras ventas.
    today_row = [d for d in report["by_day"] if d["date"] == today]
    assert today_row and today_row[0]["net_sales"] >= 10000


def test_analytics_waiter_never_sees_costs(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """El mesero ve ventas y unidades, pero cogs/margen siempre son null."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    _sell_paid(client, table["id"], product["id"], 1, 5000)

    today = dt.datetime.now(BOGOTA).date().isoformat()
    report = client.get(f"/v1/reports/analytics?from={today}&to={today}").json()

    summary = report["summary"]
    assert summary["net_sales"] >= 5000
    assert summary["cogs"] is None
    assert summary["gross_profit"] is None
    assert summary["gross_margin_pct"] is None
    assert all(p["gross_profit"] is None for p in report["by_product"])
    assert all(c["gross_profit"] is None for c in report["by_category"])


def test_analytics_empty_range(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Rango sin ventas: KPIs en 0, margenes null, listas vacias."""
    login(admin_user.email)
    # Fecha muy antigua: impossible que haya ventas.
    empty = dt.date(2001, 1, 1)
    report = client.get(
        f"/v1/reports/analytics?from={empty.isoformat()}&to={empty.isoformat()}"
    ).json()

    assert report["summary"] == {
        "net_sales": 0,
        "paid_orders": 0,
        "average_ticket": 0,
        "units_sold": 0,
        "has_costs": False,
        "cogs": None,
        "gross_profit": None,
        "gross_margin_pct": None,
    }
    assert report["by_day"] == []
    assert report["by_product"] == []
    assert report["by_category"] == []
    assert report["by_table"] == []
    assert report["from_date"] == empty.isoformat()
    assert report["to_date"] == empty.isoformat()


def test_analytics_no_margins_when_costs_zero(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Sin costos registrados (cost=0, como el catalogo real hoy): margen null,
    nunca un 100 % enganoso."""
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8]
    category = client.post("/v1/categories", json={"name": f"Otros {suffix}"}).json()
    product = client.post(
        "/v1/products",
        json={
            "name": f"Agua {suffix}",
            "category_id": category["id"],
            "price": 3000,
            "cost": 0,
        },
    ).json()
    number = max((t["table_number"] for t in client.get("/v1/tables").json()), default=0) + 1
    table = client.post("/v1/tables", json={"table_number": number}).json()

    _sell_paid(client, table["id"], product["id"], 1, 3000)

    today = dt.datetime.now(BOGOTA).date().isoformat()
    report = client.get(f"/v1/reports/analytics?from={today}&to={today}").json()

    summary = report["summary"]
    assert summary["net_sales"] >= 3000
    assert summary["has_costs"] is False
    assert summary["cogs"] is None
    assert summary["gross_profit"] is None
    assert summary["gross_margin_pct"] is None
    mine = [p for p in report["by_product"] if p["name"] == product["name"]]
    assert mine and mine[0]["gross_profit"] is None


def test_analytics_invalid_range_returns_422(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """from > to -> 422 con contrato {code, detail}."""
    login(admin_user.email)
    response = client.get("/v1/reports/analytics?from=2026-05-10&to=2026-05-01")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"


def test_analytics_excludes_unpaid_and_other_days(
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Orden sin pagar no cuenta; una fecha antigua excluye ventas de hoy."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)

    login(waiter_user.email)
    order = client.post("/v1/orders", json={"table_id": table["id"]}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product["id"], "quantity": 1},
    )

    client.post("/v1/auth/logout")
    login(admin_user.email)
    old = dt.date(2001, 1, 2)
    report = client.get(f"/v1/reports/analytics?from={old.isoformat()}&to={old.isoformat()}").json()
    assert all(p["name"] != product["name"] for p in report["by_product"])
    assert report["summary"]["net_sales"] == 0
