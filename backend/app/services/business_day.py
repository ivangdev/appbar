"""Dia operativo (corte del dia) — unica fuente de la regla de negocio.

El bar trabaja de noche y cruza medianoche: el "dia" de los reportes no es
el calendario sino la jornada que abrio esa tarde. Una fecha `D` (dia
operativo) cubre desde el cierre de D-1 hasta su propio cierre:

- cierre manual: fila en `day_closures` (instante real, `closed_by`).
- sin cierre manual: respaldo automatico a las 06:00 America/Bogota
  (`BUSINESS_DAY_CUTOFF_HOUR`), asi la madrugada pertenece a la noche anterior.

Los timestamps reales no se modifican: solo cambia la etiqueta de reporte.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.config import settings
from app.core.constants import TIMEZONE
from app.core.errors import DomainError
from app.models.day_closure import DayClosure
from app.models.enums import OrderStatus
from app.models.order import Order
from app.models.table import Table
from app.models.user import User

BOGOTA = ZoneInfo(TIMEZONE)

ACTIVE_ORDER_STATUSES = (
    OrderStatus.OPEN.value,
    OrderStatus.CLOSED.value,
    OrderStatus.PARTIALLY_PAID.value,
)


@dataclass(frozen=True)
class PeriodBounds:
    """Limites reales [start, end) de un dia operativo."""

    business_date: dt.date
    start: dt.datetime
    end: dt.datetime
    closure: DayClosure | None

    @property
    def closed_at(self) -> dt.datetime | None:
        return self.closure.closes_at if self.closure is not None else None


def cutoff_hour() -> int:
    return settings.BUSINESS_DAY_CUTOFF_HOUR


def cutoff_at(day: dt.date) -> dt.datetime:
    """Instante de corte automatico asociado a `day` (06:00 Bogota)."""
    return dt.datetime.combine(day, dt.time(hour=cutoff_hour()), tzinfo=BOGOTA)


def current_business_date(now: dt.datetime | None = None) -> dt.date:
    """Dia operativo en curso: antes de la hora de corte manda el dia anterior."""
    local = (now or dt.datetime.now(dt.UTC)).astimezone(BOGOTA)
    day = local.date()
    if local.hour < cutoff_hour():
        day -= dt.timedelta(days=1)
    return day


def get_closure(db: Session, business_date: dt.date) -> DayClosure | None:
    return db.scalar(select(DayClosure).where(DayClosure.business_date == business_date))


def closures_between(db: Session, first: dt.date, last: dt.date) -> dict[dt.date, DayClosure]:
    """Cierres manuales con business_date en [first, last]."""
    rows = db.scalars(
        select(DayClosure).where(
            DayClosure.business_date >= first,
            DayClosure.business_date <= last,
        )
    ).all()
    return {row.business_date: row for row in rows}


def period_bounds(db: Session, business_date: dt.date) -> PeriodBounds:
    """[start, end) reales del dia operativo `business_date` (con su cierre)."""
    window = closures_between(
        db, business_date - dt.timedelta(days=2), business_date + dt.timedelta(days=1)
    )
    return bounds_from_map(window, business_date)


def bounds_from_map(closures: dict[dt.date, DayClosure], business_date: dt.date) -> PeriodBounds:
    closure = closures.get(business_date)
    end = (
        closure.closes_at
        if closure is not None
        else cutoff_at(business_date + dt.timedelta(days=1))
    )
    previous = closures.get(business_date - dt.timedelta(days=1))
    start = previous.closes_at if previous is not None else cutoff_at(business_date)
    return PeriodBounds(business_date=business_date, start=start, end=end, closure=closure)


def range_bounds(
    db: Session, from_date: dt.date, to_date: dt.date
) -> tuple[dt.datetime, dt.datetime]:
    """[start, end) que cubre los dias operativos from_date..to_date inclusive."""
    start = period_bounds(db, from_date).start
    end = period_bounds(db, to_date).end
    return start, end


def business_date_for_timestamp(closures: dict[dt.date, DayClosure], ts: dt.datetime) -> dt.date:
    """Etiqueta de dia operativo de un instante (para listados en memoria)."""
    local = ts.astimezone(BOGOTA)
    candidate = (local - dt.timedelta(hours=cutoff_hour())).date()
    for _ in range(5):
        bounds = bounds_from_map(closures, candidate)
        if ts < bounds.start:
            candidate -= dt.timedelta(days=1)
            continue
        if ts >= bounds.end:
            candidate += dt.timedelta(days=1)
            continue
        return candidate
    return candidate


def business_date_expr(
    db: Session,
    column: InstrumentedAttribute[dt.datetime | None],
    from_date: dt.date,
    to_date: dt.date,
) -> ColumnElement[dt.date]:
    """Expresion SQL: dia operativo de `column` (timestamptz) en el rango dado.

    Por defecto es la fecha Bogota corrida `cutoff_hour` horas (la madrugada
    cae en el dia anterior). Cada cierre manual (±1 dia) abre un CASE con el
    intervalo real de ese periodo, porque su borde difiere del automatico.
    """
    closures = closures_between(
        db, from_date - dt.timedelta(days=3), to_date + dt.timedelta(days=2)
    )
    default = func.date(column.op("AT TIME ZONE")(TIMEZONE) - dt.timedelta(hours=cutoff_hour()))
    if not closures:
        return default
    special = sorted(
        {
            day + dt.timedelta(days=delta)
            for day in closures
            for delta in (-1, 0, 1)
            if from_date - dt.timedelta(days=1) <= day + dt.timedelta(days=delta) <= to_date
        }
    )
    if not special:
        return default
    cases = []
    for day in special:
        bounds = bounds_from_map(closures, day)
        cases.append(((column >= bounds.start) & (column < bounds.end), day))
    return case(*cases, else_=default)


def pending_orders(db: Session, start: dt.datetime, end: dt.datetime) -> list[tuple[int, int]]:
    """(table_number, amount_due) de ordenes creadas en [start, end) sin pagar."""
    due = Order.total_amount - Order.amount_paid
    rows = db.execute(
        select(Table.table_number, due)
        .join(Table, Table.id == Order.table_id)
        .where(
            Order.created_at >= start,
            Order.created_at < end,
            Order.status.in_(ACTIVE_ORDER_STATUSES),
            due > 0,
        )
        .order_by(Table.table_number)
    ).all()
    return [(int(number), int(amount)) for number, amount in rows]


def close_business_day(
    db: Session,
    user: User,
    business_date: dt.date | None,
    now: dt.datetime | None = None,
) -> DayClosure:
    """Registra el cierre manual del dia operativo (sin commit)."""
    now_dt = now or dt.datetime.now(dt.UTC)
    current = current_business_date(now_dt)
    target = business_date or current
    if target != current:
        raise DomainError(
            "validation_error",
            "Solo se puede cerrar el dia operativo en curso",
            status_code=422,
        )
    if get_closure(db, target) is not None:
        raise DomainError("conflict", "El dia ya esta cerrado")
    start = period_bounds(db, target).start
    if now_dt <= start:
        raise DomainError(
            "validation_error",
            "El dia operativo aun no abre",
            status_code=422,
        )
    closure = DayClosure(business_date=target, closes_at=now_dt, closed_by=user.id)
    db.add(closure)
    db.flush()
    return closure


def reopen_business_day(db: Session, business_date: dt.date) -> None:
    """Borra el cierre manual del dia (vuelve al cierre automatico)."""
    closure = get_closure(db, business_date)
    if closure is None:
        raise DomainError(
            "not_found",
            "Ese dia no tiene cierre manual",
            status_code=404,
        )
    db.delete(closure)
    db.flush()
