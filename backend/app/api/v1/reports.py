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
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.constants import READ_ONLY_RATE_LIMIT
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
