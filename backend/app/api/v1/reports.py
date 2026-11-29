"""Endpoints de reportes.

El corte del dia usa la zona horaria America/Bogota y solo cuenta ordenes
en estado `paid`.
"""

from __future__ import annotations

import datetime as dt
import typing
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.constants import READ_ONLY_RATE_LIMIT
from app.core.db import get_db
from app.core.errors import DomainError
from app.core.rate_limit import limiter
from app.models.category import Category
from app.models.enums import UserRole
from app.models.order import Order
from app.models.product import Product
from app.models.user import User
from app.schemas.report import (
    AnalyticsReport,
    DailyReport,
    LowStockProduct,
    ReportByProduct,
    ReportByTable,
)
from app.services.analytics import build_analytics

router = APIRouter(prefix="/reports", tags=["reports"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]

BOGOTA = ZoneInfo("America/Bogota")


@router.get("/daily", response_model=DailyReport)
@limiter.limit(READ_ONLY_RATE_LIMIT)
def daily_report(
    request: Request,
    _user: CurrentUser,
    db: DbSession,
    date: Annotated[dt.date | None, Query()] = None,
) -> DailyReport:
    """Corte del dia (admin + mesero). Solo ordenes `paid`."""
    day = date or dt.datetime.now(BOGOTA).date()
    start = dt.datetime.combine(day, dt.time.min, tzinfo=BOGOTA)
    end = start + dt.timedelta(days=1)

    orders = db.scalars(
        select(Order).where(
            Order.status == "paid",
            Order.paid_at >= start,
            Order.paid_at < end,
        )
    ).all()

    total = 0
    by_table: dict[int, int] = {}
    by_product: dict[str, list[int]] = {}

    for order in orders:
        total += order.total_amount
        number = order.table.table_number
        by_table[number] = by_table.get(number, 0) + order.total_amount
        for item in order.items:
            name = item.product.name
            acc = by_product.setdefault(name, [0, 0])
            acc[0] += item.quantity
            acc[1] += item.total_price

    return DailyReport(
        date=day,
        total=total,
        by_table=[
            ReportByTable(table_number=number, total=amount)
            for number, amount in sorted(by_table.items())
        ],
        by_product=[
            ReportByProduct(name=name, qty=values[0], revenue=values[1])
            for name, values in sorted(by_product.items(), key=lambda kv: -kv[1][1])
        ],
    )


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
    """Analitica del rango (admin + mesero). Costos/margen solo para admin.

    Por defecto: ultimos 30 dias (inclusive, TZ America/Bogota).
    """
    today = dt.datetime.now(BOGOTA).date()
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
