"""Tests del dia operativo y cierre manual del dia (corte hasta ~05:00).

Regla: la madrugada (00:00-06:00) pertenece a la noche anterior; un cierre
manual (POST /reports/business-day/close) mueve el borde al instante real.
Las mesas sin pagar al cerrar quedan pendientes: no suman a esa noche y
cuentan en el dia en que se pagan.

Aserciones relativas a la mesa/producto de la prueba (BD compartida).
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.day_closure import DayClosure
from app.models.order import Order
from app.models.user import User

BOGOTA = ZoneInfo("America/Bogota")

FRI = dt.date(2026, 12, 11)
SAT = dt.date(2026, 12, 12)
SUN = dt.date(2026, 12, 13)
MON = dt.date(2026, 12, 14)


def _at(day: dt.date, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(hour, minute), tzinfo=BOGOTA)


def _sell_paid_at(
    db_session: Session,
    client: TestClient,
    table_id: str,
    product_id: str,
    paid_at: dt.datetime,
    quantity: int = 1,
) -> str:
    """Crea y paga una orden por API, luego le fija paid_at/created_at historicos."""
    order = client.post("/v1/orders", json={"table_id": table_id}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product_id, "quantity": quantity},
    )
    response = client.post(
        f"/v1/orders/{order['id']}/pay",
        json={"amount": quantity * 5000, "method": "cash"},
    )
    assert response.status_code == 200, response.text
    db_session.execute(
        update(Order)
        .where(Order.id == uuid.UUID(order["id"]))
        .values(paid_at=paid_at, created_at=paid_at)
    )
    db_session.flush()
    return str(order["id"])


def _open_order_at(
    db_session: Session,
    client: TestClient,
    table_id: str,
    product_id: str,
    created_at: dt.datetime,
    quantity: int = 1,
) -> str:
    """Crea una orden abierta (sin pagar) y le fija created_at historico."""
    order = client.post("/v1/orders", json={"table_id": table_id}).json()
    client.post(
        f"/v1/orders/{order['id']}/items",
        json={"product_id": product_id, "quantity": quantity},
    )
    db_session.execute(
        update(Order).where(Order.id == uuid.UUID(order["id"])).values(created_at=created_at)
    )
    db_session.flush()
    return str(order["id"])


def _daily_for_table(client: TestClient, day: dt.date, table_number: int) -> dict | None:
    report = client.get(f"/v1/reports/daily?date={day.isoformat()}").json()
    rows = [r for r in report["by_table"] if r["table_number"] == table_number]
    return rows[0] if rows else None


def test_after_midnight_payments_belong_to_previous_business_day(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(FRI, 23, 0))
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 1, 30))
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 10))

    assert _daily_for_table(client, FRI, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 15000,
    }
    assert _daily_for_table(client, SAT, table["table_number"]) is None


def test_payment_after_default_cutoff_counts_next_business_day(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 6, 30))

    assert _daily_for_table(client, FRI, table["table_number"]) is None
    assert _daily_for_table(client, SAT, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }


def test_manual_close_moves_the_boundary(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 10))
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 20))

    db_session.add(
        DayClosure(
            business_date=FRI,
            closes_at=_at(SAT, 5, 12),
            closed_by=admin_user.id,
        )
    )
    db_session.flush()

    assert _daily_for_table(client, FRI, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }
    assert _daily_for_table(client, SAT, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }

    report = client.get(f"/v1/reports/daily?date={FRI.isoformat()}").json()
    assert report["closed_at"] is not None
    assert report["period_end"] is not None


def test_pending_table_stays_out_of_closed_day_and_counts_when_paid(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(FRI, 23, 0))
    pending_id = _open_order_at(db_session, client, table["id"], product["id"], _at(FRI, 22, 0))

    friday = client.get(f"/v1/reports/daily?date={FRI.isoformat()}").json()
    assert _daily_for_table(client, FRI, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }
    assert {
        "table_number": table["table_number"],
        "amount_due": 5000,
    } in friday["pending_orders"]

    # La mesa se cobra el sabado a la noche: cuenta en el sabado, ya no pendiente.
    db_session.execute(
        update(Order)
        .where(Order.id == uuid.UUID(pending_id))
        .values(
            status="paid",
            amount_paid=5000,
            paid_at=_at(SAT, 20, 0),
        )
    )
    db_session.flush()

    saturday = client.get(f"/v1/reports/daily?date={SAT.isoformat()}").json()
    assert {
        "table_number": table["table_number"],
        "amount_due": 5000,
    } not in saturday["pending_orders"]
    assert _daily_for_table(client, SAT, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }


def test_analytics_groups_by_business_day(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 1, 30))

    friday = client.get(f"/v1/reports/analytics?from={FRI.isoformat()}&to={SAT.isoformat()}").json()
    by_day = {d["date"]: d for d in friday["by_day"]}
    assert by_day[FRI.isoformat()]["net_sales"] >= 5000
    assert SAT.isoformat() not in by_day


def test_order_history_uses_business_day(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    order_id = _open_order_at(db_session, client, table["id"], product["id"], _at(SAT, 2, 0))

    friday_ids = {o["id"] for o in client.get(f"/v1/orders/history?date={FRI.isoformat()}").json()}
    saturday_ids = {
        o["id"] for o in client.get(f"/v1/orders/history?date={SAT.isoformat()}").json()
    }
    assert order_id in friday_ids
    assert order_id not in saturday_ids


def test_sunday_night_into_monday_stays_in_sunday(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _sell_paid_at(db_session, client, table["id"], product["id"], _at(MON, 4, 0))

    assert _daily_for_table(client, SUN, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }
    assert _daily_for_table(client, MON, table["table_number"]) is None


def test_tables_list_marks_pending_from_previous_business_day(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _open_order_at(db_session, client, table["id"], product["id"], _at(FRI, 22, 0))

    rows = [t for t in client.get("/v1/tables").json() if t["id"] == table["id"]]
    assert rows and rows[0]["active_order_business_date"] == FRI.isoformat()
    assert rows[0]["active_order_amount_due"] == 5000


def _current_business_date() -> dt.date:
    now = dt.datetime.now(BOGOTA)
    return now.date() - dt.timedelta(days=1) if now.hour < 6 else now.date()


def test_close_and_reopen_business_day_endpoints(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    _open_order_at(
        db_session,
        client,
        table["id"],
        product["id"],
        dt.datetime.now(dt.UTC),
    )

    today = _current_business_date()
    closed = client.post("/v1/reports/business-day/close", json={})
    assert closed.status_code == 201, closed.text
    body = closed.json()
    assert body["business_date"] == today.isoformat()
    assert body["closed_by_name"] == waiter_user.name
    assert {
        "table_number": table["table_number"],
        "amount_due": 5000,
    } in body["pending_orders"]

    again = client.post("/v1/reports/business-day/close", json={})
    assert again.status_code == 409

    daily = client.get(f"/v1/reports/daily?date={today.isoformat()}").json()
    assert daily["closed_at"] is not None
    assert daily["closed_by_name"] == waiter_user.name

    # El mesero no puede reabrir; el admin si.
    assert client.post(f"/v1/reports/business-day/{today.isoformat()}/reopen").status_code == 403
    client.post("/v1/auth/logout")
    login(admin_user.email)
    assert client.post(f"/v1/reports/business-day/{today.isoformat()}/reopen").status_code == 204
    assert client.post("/v1/reports/business-day/close", json={}).status_code == 201


def test_close_rejects_past_and_future_business_dates(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    """Solo se cierra el dia operativo en curso (evita solapes de periodos)."""
    login(admin_user.email)
    today = _current_business_date()

    past = today - dt.timedelta(days=1)
    response = client.post("/v1/reports/business-day/close", json={"date": past.isoformat()})
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "validation_error"

    future = today + dt.timedelta(days=1)
    response_future = client.post(
        "/v1/reports/business-day/close", json={"date": future.isoformat()}
    )
    assert response_future.status_code == 422
    # Nada de eso cerro el dia actual: sigue pudiendose cerrar.
    assert client.post("/v1/reports/business-day/close").status_code == 201


def test_reopen_without_manual_closure_returns_404(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    some_day = dt.date(2001, 1, 1).isoformat()
    response = client.post(f"/v1/reports/business-day/{some_day}/reopen")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_exact_cutoff_and_closure_boundaries(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Bordes exclusivos: 06:00 exacto y cierre manual exacto son del dia siguiente."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    # Sin cierre manual: 05:59:59 es de la noche anterior; 06:00:00 ya del dia.
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 59))
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 6, 0))
    assert _daily_for_table(client, FRI, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }
    assert _daily_for_table(client, SAT, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }

    # Con cierre manual a las 05:12: el pago en 05:12:00 exacto es del dia siguiente.
    db_session.add(
        DayClosure(
            business_date=SUN,
            closes_at=_at(MON, 5, 12),
            closed_by=admin_user.id,
        )
    )
    db_session.flush()
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(MON, 5, 11))
    _sell_paid_at(db_session, client, table["id"], product["id"], _at(MON, 5, 12))
    assert _daily_for_table(client, SUN, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }
    assert _daily_for_table(client, MON, table["table_number"]) == {
        "table_number": table["table_number"],
        "total": 5000,
    }


def test_manual_closure_applies_to_analytics_and_history(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    db_session.add(
        DayClosure(
            business_date=FRI,
            closes_at=_at(SAT, 5, 12),
            closed_by=admin_user.id,
        )
    )
    db_session.flush()
    paid_fri_id = _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 10))
    paid_sat_id = _sell_paid_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 30))
    open_id = _open_order_at(db_session, client, table["id"], product["id"], _at(SAT, 5, 15))

    analytics = client.get(
        f"/v1/reports/analytics?from={FRI.isoformat()}&to={SAT.isoformat()}"
    ).json()
    by_day = {d["date"]: d for d in analytics["by_day"]}
    # by_table agrega el rango completo: ambas ordenes (FRI 5000 + SAT 5000).
    mine = [t for t in analytics["by_table"] if t["table_number"] == table["table_number"]]
    assert mine == [{"table_number": table["table_number"], "revenue": 10000, "paid_orders": 2}]
    # by_day agrupa por dia operativo: cada fecha tiene su venta de 5000.
    assert by_day[FRI.isoformat()]["paid_orders"] >= 1
    assert by_day[FRI.isoformat()]["net_sales"] >= 5000
    assert by_day[SAT.isoformat()]["paid_orders"] >= 1
    assert by_day[SAT.isoformat()]["net_sales"] >= 5000

    # Historial por created_at sobre el periodo: 05:10 -> viernes; 05:15 y 05:30 -> sabado.
    friday_history = client.get(f"/v1/orders/history?date={FRI.isoformat()}").json()
    saturday_history = client.get(f"/v1/orders/history?date={SAT.isoformat()}").json()
    friday_ids = {o["id"] for o in friday_history}
    saturday_ids = {o["id"] for o in saturday_history}
    assert paid_fri_id in friday_ids
    assert paid_fri_id not in saturday_ids
    assert {open_id, paid_sat_id} <= saturday_ids
    assert open_id not in friday_ids


def test_consecutive_manual_closures_chain_without_gaps_or_overlaps(
    db_session: Session,
    client: TestClient,
    menu: dict[str, object],
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Viernes cierra sab 03:30 y sabado cierra dom 04:15; todos los bordes."""
    table, product = menu["table"], menu["product"]
    assert isinstance(table, dict) and isinstance(product, dict)
    login(waiter_user.email)

    db_session.add_all(
        [
            DayClosure(business_date=FRI, closes_at=_at(SAT, 3, 30), closed_by=admin_user.id),
            DayClosure(business_date=SAT, closes_at=_at(SUN, 4, 15), closed_by=admin_user.id),
        ]
    )
    db_session.flush()

    timestamps = [
        _at(FRI, 6, 0),
        _at(FRI, 23, 0),
        _at(SAT, 3, 29),
        _at(SAT, 3, 30),
        _at(SAT, 20, 0),
        _at(SUN, 4, 14),
        _at(SUN, 4, 15),
        _at(MON, 5, 59),
        _at(MON, 6, 0),
    ]
    for ts in timestamps:
        _sell_paid_at(db_session, client, table["id"], product["id"], ts)

    expected = {FRI: 15000, SAT: 15000, SUN: 10000, MON: 5000}
    for day, total in expected.items():
        assert _daily_for_table(client, day, table["table_number"]) == {
            "table_number": table["table_number"],
            "total": total,
        }, f"corte incorrecto para {day}"

    analytics = client.get(
        f"/v1/reports/analytics?from={FRI.isoformat()}&to={MON.isoformat()}"
    ).json()
    by_day = {d["date"]: (d["net_sales"], d["paid_orders"]) for d in analytics["by_day"]}
    assert by_day == {
        FRI.isoformat(): (15000, 3),
        SAT.isoformat(): (15000, 3),
        SUN.isoformat(): (10000, 2),
        MON.isoformat(): (5000, 1),
    }
    assert analytics["summary"]["net_sales"] == 45000
    assert analytics["summary"]["paid_orders"] == 9
