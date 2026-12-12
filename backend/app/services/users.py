"""Logica de negocio de usuarios.

Centraliza las consultas reutilizables por varios modulos (auth y el router de
usuarios): busqueda de email case-insensitive y conteo de admins activos, que
protege la regla "el sistema nunca se queda sin admin".
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import secrets
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.user import PasswordResetCode, User

RESET_CODE_TTL = dt.timedelta(minutes=10)
RESET_CODE_MAX_ATTEMPTS = 5


def _hash_code(user_id: uuid.UUID, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()


def create_reset_code(db: Session, user: User) -> tuple[str, dt.datetime]:
    """Genera un codigo de recuperacion (10 min, un solo uso) para el usuario.

    Invalida los codigos vigentes anteriores. Devuelve (codigo, expiracion);
    el codigo en claro solo existe en esta respuesta.
    """
    now = dt.datetime.now(dt.UTC)
    db.execute(
        update(PasswordResetCode)
        .where(PasswordResetCode.user_id == user.id, PasswordResetCode.used_at.is_(None))
        .values(used_at=now)
    )
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = now + RESET_CODE_TTL
    db.add(
        PasswordResetCode(
            user_id=user.id,
            code_hash=_hash_code(user.id, code),
            expires_at=expires_at,
        )
    )
    db.commit()
    return code, expires_at


def consume_reset_code(db: Session, user: User, code: str) -> bool:
    """Valida el codigo vigente y lo consume. False si invalido/expirado/usado.

    Cada intento fallido suma `attempts` al codigo vigente; a los 5 se
    invalida. Persiste el resultado (commit) en todos los caminos.
    """
    now = dt.datetime.now(dt.UTC)
    row = db.scalar(
        select(PasswordResetCode)
        .where(PasswordResetCode.user_id == user.id, PasswordResetCode.used_at.is_(None))
        .order_by(PasswordResetCode.created_at.desc())
        .limit(1)
    )
    if row is None:
        return False
    if row.expires_at <= now or row.attempts >= RESET_CODE_MAX_ATTEMPTS:
        row.used_at = now
        db.commit()
        return False
    if not hmac.compare_digest(row.code_hash, _hash_code(user.id, code)):
        row.attempts += 1
        if row.attempts >= RESET_CODE_MAX_ATTEMPTS:
            row.used_at = now
        db.commit()
        return False
    row.used_at = now
    db.commit()
    return True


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
