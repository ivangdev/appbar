"""Endpoints de mesas.

- GET: mesero/admin (por defecto solo activas; cualquiera puede incluir archivadas).
- POST/PATCH: admin o mesero.
- DELETE: solo admin.
- POST /{id}/archive: admin o mesero.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.db import get_db
from app.core.errors import DomainError
from app.models.enums import UserRole
from app.models.order import Order
from app.models.table import Table
from app.models.user import User
from app.schemas.table import TableCreate, TableRead, TableUpdate
from app.services import tables as tables_service
from app.services.tables import emit_table_event, get_table_or_404

router = APIRouter(prefix="/tables", tags=["tables"])


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            code="conflict",
            detail="El numero de mesa ya esta en uso entre las mesas activas",
            status_code=409,
        ) from exc


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[TableRead])
def list_tables(
    _user: CurrentUser,
    db: DbSession,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[Table]:
    """Lista mesas activas + estado. include_inactive=true incluye archivadas."""
    return tables_service.list_tables(db, include_inactive=include_inactive)


@router.post("", response_model=TableRead, status_code=status.HTTP_201_CREATED)
def create_table(payload: TableCreate, db: DbSession, _user: CurrentUser) -> Table:
    """Crea una mesa (admin o mesero). 409 si el numero ya existe entre activas."""
    table = tables_service.create_table(db, payload)
    _commit_or_conflict(db)
    db.refresh(table)
    emit_table_event("table_created", table)
    return table


@router.patch("/{id}", response_model=TableRead)
def update_table(
    id: uuid.UUID,  # noqa: A002
    payload: TableUpdate,
    db: DbSession,
    _user: CurrentUser,
) -> Table:
    """Actualiza la etiqueta de una mesa (admin o mesero)."""
    table = get_table_or_404(db, id)
    tables_service.update_table(db, table, payload)
    db.commit()
    db.refresh(table)
    return table


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table(id: uuid.UUID, db: DbSession, _user: AdminUser) -> None:  # noqa: A002
    """Elimina una mesa (solo admin). 409 si tiene ordenes asociadas: usa /archive en su lugar."""
    table = get_table_or_404(db, id)

    has_orders = db.scalar(select(Order.id).where(Order.table_id == id).limit(1))
    if has_orders is not None:
        raise DomainError(
            code="conflict",
            detail="No se puede eliminar una mesa con ordenes asociadas",
            status_code=409,
        )

    db.delete(table)
    db.commit()


@router.post("/{id}/archive", response_model=TableRead)
def archive_table(
    id: uuid.UUID,  # noqa: A002
    db: DbSession,
    _user: CurrentUser,
) -> Table:
    """Archiva una mesa cuya ultima orden este paid/cancelled."""
    table = get_table_or_404(db, id)
    was_active = table.is_active
    archived = tables_service.archive_table(db, table)
    db.commit()
    db.refresh(archived)
    if was_active and not archived.is_active:
        emit_table_event("table_archived", archived)
    return archived
