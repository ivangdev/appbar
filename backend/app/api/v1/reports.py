"""Endpoints de reportes.

El corte del dia es por DIA OPERATIVO (America/Bogota): la madrugada
pertenece a la noche anterior y el cierre puede ser manual
(POST /business-day/close) o automatico a las 06:00. Solo cuenta ordenes
en estado `paid`; las mesas sin pagar quedan pendientes.
"""

from __future__ import annotations

import datetime as dt
import typing
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.constants import READ_ONLY_RATE_LIMIT, WRITE_RATE_LIMIT
from app.core.db import get_db
from app.core.errors import DomainError
from app.core.rate_limit import limiter
from app.models.category import Category
from app.models.enums import UserRole
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.table import Table
from app.models.user import User
from app.schemas.report import (
    AnalyticsReport,
    BusinessDayCloseRequest,
    BusinessDayClosure,
    DailyReport,
    LowStockProduct,
    PendingOrder,
    ReportByProduct,
    ReportByTable,
)
from app.services import business_day
from app.services.analytics import build_analytics

router = APIRouter(prefix="/reports", tags=["reports"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


def _closed_by_name(db: Session, bounds: business_day.PeriodBounds) -> str | None:
    if bounds.closure is None:
        return None
    user = db.get(User, bounds.closure.closed_by)
    return user.name if user is not None else None


def _pending_schemas(rows: list[tuple[int, int]]) -> list[PendingOrder]:
    return [PendingOrder(table_number=number, amount_due=amount) for number, amount in rows]


@router.get("/daily", response_model=DailyReport)
@limiter.limit(READ_ONLY_RATE_LIMIT)
def daily_report(
    request: Request,
    _user: CurrentUser,
    db: DbSession,
    date: Annotated[dt.date | None, Query()] = None,
) -> DailyReport:
    """Corte del dia operativo (admin + mesero). Solo ordenes `paid`."""
    day = date or business_day.current_business_date()
    bounds = business_day.period_bounds(db, day)
    start, end = bounds.start, bounds.end

    # Agregacion en SQL (antes: N+1 cargando ordenes/items/productos del dia,
    # >5 s con ~1000 ordenes pagadas bajo carga).
    condition = (
        Order.status == "paid",
        Order.paid_at >= start,
        Order.paid_at < end,
    )
    by_table = db.execute(
        select(Table.table_number, func.sum(Order.total_amount))
        .join(Table, Table.id == Order.table_id)
        .where(*condition)
        .group_by(Table.table_number)
        .order_by(Table.table_number)
    ).all()
    by_product = db.execute(
        select(Product.name, func.sum(OrderItem.quantity), func.sum(OrderItem.total_price))
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .where(*condition)
        .group_by(Product.name)
    ).all()

    return DailyReport(
        date=day,
        total=sum(int(amount) for _number, amount in by_table),
        period_start=start,
        period_end=end,
        closed_at=bounds.closed_at,
        closed_by_name=_closed_by_name(db, bounds),
        pending_orders=_pending_schemas(business_day.pending_orders(db, start, end)),
        by_table=[
            ReportByTable(table_number=int(number), total=int(amount))
            for number, amount in by_table
        ],
        by_product=sorted(
            (
                ReportByProduct(name=name, qty=int(qty), revenue=int(revenue))
                for name, qty, revenue in by_product
            ),
            key=lambda row: -row.revenue,
        ),
    )


@router.post(
    "/business-day/close",
    response_model=BusinessDayClosure,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(WRITE_RATE_LIMIT)
def close_business_day(
    request: Request,
    user: CurrentUser,
    db: DbSession,
    payload: Annotated[BusinessDayCloseRequest | None, Body()] = None,
) -> BusinessDayClosure:
    """Cierra el dia operativo ahora (admin + mesero).

    Las mesas sin pagar quedan pendientes: no se modifican y la respuesta
    las lista; al pagarse cuentan en el dia del pago.
    """
    target = (payload.date if payload is not None else None) or (
        business_day.current_business_date()
    )
    start = business_day.period_bounds(db, target).start
    closure = business_day.close_business_day(db, user, target)
    pending = _pending_schemas(business_day.pending_orders(db, start, closure.closes_at))
    db.commit()
    return BusinessDayClosure(
        business_date=closure.business_date,
        closes_at=closure.closes_at,
        closed_by_name=user.name,
        pending_orders=pending,
    )


@router.post(
    "/business-day/{date}/reopen",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit(WRITE_RATE_LIMIT)
def reopen_business_day(
    request: Request,
    _admin: AdminUser,
    db: DbSession,
    business_date: Annotated[dt.date, Path(alias="date")],
) -> None:
    """Reabre un dia cerrado manualmente (solo admin)."""
    business_day.reopen_business_day(db, business_date)
    db.commit()


@router.get("/low-stock", response_model=list[LowStockProduct])
@limiter.limit(READ_ONLY_RATE_LIMIT)
def low_stock_report(
    request: Request,
    db: DbSession,
    _admin: AdminUser,
) -> list[LowStockProduct]:
    """Productos con stock controlado (stock IS NOT NULL) y stock <= min_stock."""
    rows = db.execute(
        select(Product, Category.name.label("category_name"))
        .join(Category, Product.category_id == Category.id)
        .where(Product.stock != None, Product.stock <= Product.min_stock)  # noqa: E711
        .order_by(Product.stock.asc(), Product.name.asc())
    ).all()

    return [
        LowStockProduct(
            id=product.id,
            name=product.name,
            category_name=category_name,
            stock=typing.cast(int, product.stock),
            min_stock=product.min_stock,
        )
        for product, category_name in rows
    ]


@router.get("/analytics", response_model=AnalyticsReport)
@limiter.limit(READ_ONLY_RATE_LIMIT)
def analytics_report(
    request: Request,
    user: CurrentUser,
    db: DbSession,
    from_: Annotated[dt.date | None, Query(alias="from")] = None,
    to: Annotated[dt.date | None, Query()] = None,
) -> AnalyticsReport:
    """Analitica del rango de dias operativos (admin + mesero).

    Por defecto: ultimos 30 dias operativos hasta el actual (incluidos).
    """
    today = business_day.current_business_date()
    to_date = to or today
    from_date = from_ or (to_date - dt.timedelta(days=29))

    if from_date > to_date:
        raise DomainError(
            code="validation_error",
            detail="La fecha inicial no puede ser mayor a la final",
            status_code=422,
        )

    return build_analytics(
        db,
        from_date=from_date,
        to_date=to_date,
        include_costs=user.role == UserRole.ADMIN.value,
    )
