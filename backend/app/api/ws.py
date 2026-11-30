"""Endpoint WebSocket para el tablero de mesas.

Autenticacion por la cookie HttpOnly `access_token` del handshake (nunca por
la URL). Si el token falta o es invalido se rechaza la conexion (close 1008).
Validacion de Origin: se exige el header Origin en produccion y debe coincidir
con el mismo origen o con la lista blanca `WS_ALLOWED_ORIGINS`.
"""

from __future__ import annotations

import uuid
from typing import Annotated
from urllib.parse import urlparse

import jwt
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.security import ACCESS_COOKIE_NAME, decode_access_token
from app.core.websocket import manager
from app.models.user import User

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]


def _get_authorized_user(db: Session, token: str | None) -> User | None:
    """Valida el JWT de la cookie y devuelve el usuario si existe y esta activo."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError):
        return None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def _is_allowed_origin(origin: str | None, base_url: str) -> bool:
    """Decide si el header Origin del handshake es aceptable.

    - En desarrollo permite ausencia de Origin (clientes de test/native).
    - En produccion rechaza conexiones sin Origin.
    - Permite mismo-origen (scheme + netloc iguales al host del request).
    - Permite los origenes configurados en WS_ALLOWED_ORIGINS y localhost en dev.
    """
    if not origin:
        return not settings.is_production

    parsed_origin = urlparse(origin)
    parsed_base = urlparse(base_url)
    same_origin = (
        parsed_origin.scheme == parsed_base.scheme
        and parsed_origin.netloc == parsed_base.netloc
    )

    # localhost implicito en desarrollo (tambien util para tests locales).
    dev_origins = {
        "http://localhost",
        "http://localhost:3000",
        "https://localhost",
        "https://localhost:3000",
    }
    if not settings.is_production and origin in dev_origins:
        return True

    allowed = settings.allowed_ws_origins
    return same_origin or origin in allowed


@router.websocket("/ws/tables")
async def tables_websocket(websocket: WebSocket, db: DbSession) -> None:
    """Canal de eventos en vivo del tablero de mesas."""
    user = _get_authorized_user(db, websocket.cookies.get(ACCESS_COOKIE_NAME))
    if user is None:
        await websocket.close(code=1008)
        return

    origin = websocket.headers.get("origin")
    if not _is_allowed_origin(origin, str(websocket.base_url)):
        await websocket.close(code=1008)
        return

    await manager.connect(websocket, str(user.id))
    try:
        while True:
            # No esperamos mensajes del cliente; solo mantenemos viva la conexion.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, str(user.id))
