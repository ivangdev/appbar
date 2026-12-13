"""Schemas del reporte diario (corte de caja)."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, Field


class ReportByTable(BaseModel):
    """Total vendido (pagado) por mesa."""

    table_number: int
    total: int


class ReportByProduct(BaseModel):
    """Unidades y recaudo por producto."""

    name: str
    qty: int
    revenue: int


class PendingOrder(BaseModel):
    """Mesa creada en el periodo aun sin pagar: queda pendiente, no suma."""

    table_number: int
    amount_due: int = Field(description="total_amount - amount_paid, pesos COP")


class DailyReport(BaseModel):
    """Corte del dia operativo (TZ America/Bogota). Solo ordenes pagadas."""

    date: dt.date = Field(description="etiqueta del dia operativo")
    total: int
    period_start: dt.datetime | None = Field(
        default=None, description="inicio real del periodo (cierre anterior)"
    )
    period_end: dt.datetime | None = Field(
        default=None, description="fin real del periodo (manual o automatico)"
    )
    closed_at: dt.datetime | None = Field(
        default=None, description="cierre manual; null si cierra automatico"
    )
    closed_by_name: str | None = Field(default=None, description="quien cerro el dia")
    pending_orders: list[PendingOrder] = Field(default_factory=list)
    by_table: list[ReportByTable] = Field(default_factory=list)
    by_product: list[ReportByProduct] = Field(default_factory=list)


class BusinessDayCloseRequest(BaseModel):
    """Cierre manual del dia operativo actual (o del indicado)."""

    date: dt.date | None = None


class BusinessDayClosure(BaseModel):
    """Resultado de cerrar el dia: instante, autor y mesas que quedan pendientes."""

    business_date: dt.date
    closes_at: dt.datetime
    closed_by_name: str
    pending_orders: list[PendingOrder] = Field(default_factory=list)


class LowStockProduct(BaseModel):
    """Producto con stock controlado y stock bajo (<= min_stock)."""

    id: uuid.UUID
    name: str
    category_name: str
    stock: int
    min_stock: int


# ---------------------------------------------------------------------------
# Analitica (pestana Metricas de /report) — PDR v1.6 analytics
# ---------------------------------------------------------------------------
class AnalyticsSummary(BaseModel):
    """Totales del rango. cogs/margen son null si no hay costos registrados
    o si el usuario no es admin."""

    net_sales: int = Field(ge=0, description="pesos COP")
    paid_orders: int = Field(ge=0)
    average_ticket: int = Field(ge=0, description="pesos COP, ROUND_HALF_UP")
    units_sold: int = Field(ge=0)
    has_costs: bool
    cogs: int | None = Field(default=None, description="pesos COP; SOLO admin")
    gross_profit: int | None = Field(default=None, description="pesos COP; SOLO admin")
    gross_margin_pct: float | None = Field(default=None, description="0-100; SOLO admin")


class AnalyticsByDay(BaseModel):
    date: dt.date
    net_sales: int
    paid_orders: int


class AnalyticsByCategory(BaseModel):
    name: str
    revenue: int
    units: int
    gross_profit: int | None = None


class AnalyticsByProduct(BaseModel):
    name: str
    units: int
    revenue: int
    gross_profit: int | None = None


class AnalyticsByTable(BaseModel):
    table_number: int
    revenue: int
    paid_orders: int


class AnalyticsReport(BaseModel):
    """Analitica de ventas por rango (TZ America/Bogota)."""

    from_date: dt.date
    to_date: dt.date
    summary: AnalyticsSummary
    by_day: list[AnalyticsByDay] = Field(default_factory=list)
    by_category: list[AnalyticsByCategory] = Field(default_factory=list)
    by_product: list[AnalyticsByProduct] = Field(default_factory=list)
    by_table: list[AnalyticsByTable] = Field(default_factory=list)
