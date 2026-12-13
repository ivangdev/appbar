"""Logica de negocio de analitica (pestana Metricas de /report).

Reglas (PDR v1.6 + dia operativo):
- Solo ordenes `paid` cuyo `paid_at` cae en el rango de DIAS OPERATIVOS
  (cierre manual o automatico 06:00, TZ America/Bogota): la madrugada
  pertenece a la noche anterior, igual que en el corte diario.
- cogs = sum(quantity * product.cost); es None si ningun producto vendido
  tiene cost > 0 (margen no disponible, no un margen falso del 100 %).
- `include_costs=False` (mesero) serializa cogs/margen como None aunque
  existan costos: el mesero nunca ve cifras de costo.
- Agregacion en SQL (GROUP BY): no se traen las ordenes al proceso.
"""

from __future__ import annotations

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.enums import OrderStatus
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.table import Table
from app.schemas.report import (
    AnalyticsByCategory,
    AnalyticsByDay,
    AnalyticsByProduct,
    AnalyticsByTable,
    AnalyticsReport,
    AnalyticsSummary,
)
from app.services import business_day

PAID = OrderStatus.PAID.value

# Expresiones reutilizables por fila de item vendido.
_item_quantity = OrderItem.quantity
_item_revenue = OrderItem.total_price
_item_cogs = OrderItem.quantity * Product.cost
_sold_with_cost = case((Product.cost > 0, 1), else_=0)


def _round_half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _period_filters(
    db: Session, from_date: dt.date, to_date: dt.date
) -> tuple[ColumnElement[bool], ...]:
    """Filtro del rango de dias operativos -> comparacion con timestamptz UTC."""
    start, end = business_day.range_bounds(db, from_date, to_date)
    return (
        Order.status == PAID,
        Order.paid_at >= start,
        Order.paid_at < end,
    )


def _business_day(db: Session, from_date: dt.date, to_date: dt.date) -> ColumnElement[dt.date]:
    """Expresion SQL: dia operativo del paid_at (timestamptz)."""
    return business_day.business_date_expr(db, Order.paid_at, from_date, to_date)


def _row_profit(revenue: int, cogs: int, costed_rows: int, include_costs: bool) -> int | None:
    """Margen por fila de agregado: None si no hay costos o no es admin."""
    if not include_costs or not costed_rows:
        return None
    return int(revenue) - int(cogs)


def build_analytics(
    db: Session,
    *,
    from_date: dt.date,
    to_date: dt.date,
    include_costs: bool,
) -> AnalyticsReport:
    """Reporte de analitica del rango de dias operativos [from_date, to_date]."""
    period = _period_filters(db, from_date, to_date)

    # ---- summary: ordenes y ventas ----
    orders_count, net_sales = db.execute(
        select(func.count(Order.id), func.coalesce(func.sum(Order.total_amount), 0)).where(*period)
    ).one()

    average_ticket = (
        _round_half_up(Decimal(net_sales) / Decimal(orders_count)) if orders_count else 0
    )

    # ---- items agregados: unidades, COGS y si hay productos con costo ----
    units_sold, cogs_total, costed_rows, item_rows = db.execute(
        select(
            func.coalesce(func.sum(_item_quantity), 0),
            func.coalesce(func.sum(_item_cogs), 0),
            func.coalesce(func.sum(_sold_with_cost), 0),
            func.count(OrderItem.id),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
        .where(*period)
    ).one()

    has_costs = bool(costed_rows)
    cogs = int(cogs_total) if (include_costs and has_costs) else None
    gross_profit = (int(net_sales) - cogs) if cogs is not None else None
    gross_margin_pct: float | None = None
    if gross_profit is not None and net_sales:
        gross_margin_pct = round(float(Decimal(gross_profit) * 100 / Decimal(net_sales)), 1)

    summary = AnalyticsSummary(
        net_sales=int(net_sales),
        paid_orders=int(orders_count),
        average_ticket=average_ticket,
        units_sold=int(units_sold),
        has_costs=has_costs,
        cogs=cogs,
        gross_profit=gross_profit,
        gross_margin_pct=gross_margin_pct,
    )

    # ---- por dia ----
    day_rows = db.execute(
        select(
            _business_day(db, from_date, to_date).label("day"),
            func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
            func.count(Order.id).label("orders"),
        )
        .where(*period)
        .group_by("day")
        .order_by("day")
    ).all()
    by_day = [
        AnalyticsByDay(date=row.day, net_sales=int(row.revenue), paid_orders=int(row.orders))
        for row in day_rows
    ]

    # ---- por categoria ----
    category_rows = db.execute(
        select(
            Category.name.label("name"),
            func.coalesce(func.sum(_item_revenue), 0).label("revenue"),
            func.coalesce(func.sum(_item_quantity), 0).label("units"),
            func.coalesce(func.sum(_item_cogs), 0).label("cogs"),
            func.coalesce(func.sum(_sold_with_cost), 0).label("costed"),
        )
        .select_from(Category)
        .join(Product, Product.category_id == Category.id)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, OrderItem.order_id == Order.id)
        .where(*period)
        .group_by(Category.name)
        .order_by(func.coalesce(func.sum(_item_revenue), 0).desc())
    ).all()
    by_category = [
        AnalyticsByCategory(
            name=row.name,
            revenue=int(row.revenue),
            units=int(row.units),
            gross_profit=_row_profit(row.revenue, row.cogs, row.costed, include_costs),
        )
        for row in category_rows
    ]

    # ---- top productos ----
    product_rows = db.execute(
        select(
            Product.name.label("name"),
            func.coalesce(func.sum(_item_quantity), 0).label("units"),
            func.coalesce(func.sum(_item_revenue), 0).label("revenue"),
            func.coalesce(func.sum(_item_cogs), 0).label("cogs"),
            func.coalesce(func.sum(_sold_with_cost), 0).label("costed"),
        )
        .select_from(Product)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, OrderItem.order_id == Order.id)
        .where(*period)
        .group_by(Product.name)
        .order_by(func.coalesce(func.sum(_item_revenue), 0).desc())
    ).all()
    by_product = [
        AnalyticsByProduct(
            name=row.name,
            units=int(row.units),
            revenue=int(row.revenue),
            gross_profit=_row_profit(row.revenue, row.cogs, row.costed, include_costs),
        )
        for row in product_rows
    ]

    # ---- por mesa (numero historico: agrupa turnos archivados) ----
    table_rows = db.execute(
        select(
            Table.table_number.label("number"),
            func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
            func.count(Order.id).label("orders"),
        )
        .join(Table, Order.table_id == Table.id)
        .where(*period)
        .group_by(Table.table_number)
        .order_by(Table.table_number)
    ).all()
    by_table = [
        AnalyticsByTable(
            table_number=row.number, revenue=int(row.revenue), paid_orders=int(row.orders)
        )
        for row in table_rows
    ]

    return AnalyticsReport(
        from_date=from_date,
        to_date=to_date,
        summary=summary,
        by_day=by_day,
        by_category=by_category,
        by_product=by_product,
        by_table=by_table,
    )
