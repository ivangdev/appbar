"""Logica de negocio de usuarios.

Centraliza las consultas reutilizables por varios modulos (auth y el router de
usuarios): busqueda de email case-insensitive y conteo de admins activos, que
protege la regla "el sistema nunca se queda sin admin".
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.user import User


def get_by_email(db: Session, email: str, *, exclude_id: uuid.UUID | None = None) -> User | None:
    """Busca un usuario por email (case-insensitive).

    `exclude_id` se usa al editar un usuario para no chocar consigo mismo.
    """
    stmt = select(User).where(func.lower(User.email) == email.strip().lower())
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return db.scalar(stmt)


def count_active_admins(db: Session) -> int:
    """Cantidad de admins activos (para no dejar el sistema sin admin)."""
    total = db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
    )
    return int(total or 0)
