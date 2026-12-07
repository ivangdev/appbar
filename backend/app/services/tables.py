"""Logica de negocio de mesas (tables).

Centraliza la creacion, archivado y helpers de listado. Mantiene la regla del
indice unico parcial: table_number solo debe ser unico entre mesas activas.
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.core.websocket import broadcast_event
from app.models.enums import OrderStatus
from app.models.order import Order
from app.models.table import Table
from app.schemas.table import TableCreate, TableUpdate


def list_tables(db: Session, *, include_inactive: bool = False) -> list[Table]:
    """Lista mesas ordenadas por numero. Por defecto solo activas."""
    stmt = select(Table).order_by(Table.table_number)
    if not include_inactive:
        stmt = stmt.where(Table.is_active.is_(True))
    return list(db.scalars(stmt).all())


def has_orders(db: Session, table_id: uuid.UUID) -> bool:
    """True si la mesa tiene alguna orden (impiden el borrado fisico)."""
    return db.scalar(select(Order.id).where(Order.table_id == table_id).limit(1)) is not None


def create_table(db: Session, payload: TableCreate) -> Table:
    """Crea una mesa activa (sin commit)."""
    table = Table(
        table_number=payload.table_number,
        label=payload.label,
        status="free",
        is_active=True,
    )
    db.add(table)
    return table


def update_table(db: Session, table: Table, payload: TableUpdate) -> Table:
    """Actualiza la etiqueta de una mesa."""
    if payload.label is not None:
        table.label = payload.label
    db.flush()
    return table


def archive_table(db: Session, table: Table) -> Table:
    """Archiva una mesa si no tiene orden activa.

    El archivado puede ser manual o automatico tras pagar una orden. Es
    idempotente: si la mesa ya esta archivada no se toca `archived_at`.
    """
    active_order = next(
        (o for o in table.orders if o.status in _ACTIVE_ORDER_STATUSES),
        None,
    )
    if active_order is not None:
        raise DomainError(
            code="conflict",
            detail="No se puede archivar una mesa con una orden activa",
            status_code=409,
        )

    if table.is_active:
        table.is_active = False
        table.archived_at = dt.datetime.now(dt.UTC)
        table.status = "free"
        db.flush()
    return table


_ACTIVE_ORDER_STATUSES = {
    OrderStatus.OPEN.value,
    OrderStatus.CLOSED.value,
    OrderStatus.PARTIALLY_PAID.value,
}


def can_create_with_number(db: Session, table_number: int) -> bool:
    """Indica si un numero esta libre entre las mesas activas.

    No se usa para decidir (la BD lo impone), pero es util para tests y
    validaciones previas cuando se quiere un mensaje claro.
    """
    stmt = select(Table).where(
        Table.table_number == table_number,
        Table.is_active.is_(True),
    )
    return db.scalar(stmt) is None


def get_table_or_404(db: Session, table_id: uuid.UUID) -> Table:
    table = db.get(Table, table_id)
    if table is None:
        raise DomainError(
            code="not_found",
            detail="Mesa no encontrada",
            status_code=404,
        )
    return table


def table_created_event(table: Table) -> dict[str, object]:
    """Payload WebSocket para cuando se crea una mesa."""
    return {
        "type": "table_created",
        "data": {
            "table_id": str(table.id),
            "table_number": table.table_number,
            "label": table.label,
        },
    }


def table_archived_event(table: Table) -> dict[str, object]:
    """Payload WebSocket para cuando se archiva una mesa."""
    return {
        "type": "table_archived",
        "data": {
            "table_id": str(table.id),
            "table_number": table.table_number,
            "archived_at": table.archived_at.isoformat() if table.archived_at else None,
        },
    }


def emit_table_event(event_type: str, table: Table) -> None:
    """Difunde un evento de mesa por WebSocket."""
    if event_type == "table_created":
        broadcast_event(table_created_event(table))
    elif event_type == "table_archived":
        broadcast_event(table_archived_event(table))
