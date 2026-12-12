"""Endpoints de autenticacion: login, logout y usuario actual.

La sesion viaja en una cookie HttpOnly (`access_token`); el token nunca se
expone en la URL ni en el cuerpo mas alla del login.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.constants import AUTH_RATE_LIMIT
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    ACCESS_COOKIE_NAME,
    create_access_token,
    hash_password,
    verify_password,
)
from app.core.websocket import manager
from app.models.user import User
from app.schemas.auth import ChangePassword, PasswordReset, Token, UserLogin
from app.schemas.user import UserRead
from app.services.users import consume_reset_code, get_by_email

router = APIRouter(prefix="/auth", tags=["auth"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


def _set_auth_cookie(response: Response, token: str) -> None:
    """Setea la cookie HttpOnly con el JWT."""
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_HOURS * 3600,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


@router.post("/token", response_model=Token)
@limiter.limit(AUTH_RATE_LIMIT)
def login(request: Request, payload: UserLogin, response: Response, db: DbSession) -> Token:
    """Valida credenciales, emite el JWT y lo setea en cookie HttpOnly."""
    email = payload.email.strip().lower()
    user = get_by_email(db, email)
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    token = create_access_token(str(user.id), user.role)
    _set_auth_cookie(response, token)
    return Token(access_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, user: CurrentUser) -> None:
    """Borra la cookie de sesion y cierra las conexiones WS del usuario."""
    manager.close_user_connections(str(user.id))
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(AUTH_RATE_LIMIT)
def change_password(
    request: Request,
    payload: ChangePassword,
    user: CurrentUser,
    db: DbSession,
) -> None:
    """Cambia la password del usuario autenticado.

    La sesion actual se mantiene: el JWT sigue siendo valido. Las demas
    sesiones emitidas antes del cambio tambien siguen validas hasta expirar;
    invalidarlas requiere un token version (mejora futura).
    """
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Password actual incorrecta")

    if payload.new_password == payload.current_password:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "La nueva password debe ser diferente a la actual",
        )

    user.password_hash = hash_password(payload.new_password)
    db.commit()


_RESET_GENERIC_ERROR = HTTPException(status.HTTP_401_UNAUTHORIZED, "Codigo invalido o expirado")


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(AUTH_RATE_LIMIT)
def reset_password(request: Request, payload: PasswordReset, db: DbSession) -> None:
    """Restablece la password con un codigo de recuperacion (sin sesion).

    El error es generico (email inexistente, inactivo, codigo invalido,
    expirado o ya usado) para no revelar que cuentas existen.
    """
    user = get_by_email(db, str(payload.email))
    if user is None or not user.is_active:
        raise _RESET_GENERIC_ERROR
    if not consume_reset_code(db, user, payload.code):
        raise _RESET_GENERIC_ERROR
    user.password_hash = hash_password(payload.new_password)
    db.commit()


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> User:
    """Devuelve el usuario autenticado."""
    return user
