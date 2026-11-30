"""Punto de entrada de la aplicacion FastAPI (Bolirana Los Bros).

Ejecutar en dev:
    ./.venv/bin/uvicorn app.main:app --reload
Docs interactivas: http://localhost:8000/docs
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.auth import router as auth_router
from app.api.v1.categories import router as categories_router
from app.api.v1.orders import router as orders_router
from app.api.v1.payments import router as payments_router
from app.api.v1.products import router as products_router
from app.api.v1.reports import router as reports_router
from app.api.v1.tables import router as tables_router
from app.api.v1.users import router as users_router
from app.api.ws import router as ws_router
from app.core.db import get_db
from app.core.errors import add_exception_handlers
from app.core.rate_limit import limiter
from app.core.websocket import manager


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Liga el event loop del servidor para poder emitir eventos WebSocket."""
    manager.bind_loop(asyncio.get_running_loop())
    yield


app = FastAPI(title="Bolirana Los Bros API", version="1.7.2", lifespan=lifespan)

# Rate limiting (slowapi): estado + manejador de error 429.
app.state.limiter = limiter
# El handler de slowapi tipa el segundo argumento como RateLimitExceeded (mas
# especifico que Exception); es compatible en runtime pero mypy es estricto.
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,  # type: ignore[arg-type]
)

# Handlers globales de errores (DomainError, IntegrityError, validacion, ...).
add_exception_handlers(app)

API_PREFIX = "/v1"
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(categories_router, prefix=API_PREFIX)
app.include_router(products_router, prefix=API_PREFIX)
app.include_router(tables_router, prefix=API_PREFIX)
app.include_router(orders_router, prefix=API_PREFIX)
app.include_router(payments_router, prefix=API_PREFIX)
app.include_router(reports_router, prefix=API_PREFIX)
app.include_router(users_router, prefix=API_PREFIX)

# WebSocket fuera de /v1 (ruta /ws/tables).
app.include_router(ws_router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Liveness: el proceso esta arriba."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def health_ready(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Readiness: el proceso puede atender consultas (la BD responde)."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Base de datos no disponible",
        ) from exc
    return {"status": "ready"}
