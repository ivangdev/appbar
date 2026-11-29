"""Errores de dominio y handlers globales de excepciones.

Contrato de error (PDR v1.6):
  {"code": "<codigo_estable>", "detail": "<mensaje legible>"}

La UI y los tests dependen de `code`; `detail` puede cambiar.
No se exponen nunca SQL, nombres de tablas ni stack traces.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError


class DomainError(Exception):
    """Error de dominio con codigo estable y status HTTP."""

    def __init__(
        self,
        code: str,
        detail: str,
        status_code: int = status.HTTP_409_CONFLICT,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.status_code = status_code
        self.detail = detail


def _error_response(code: str, detail: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "detail": detail},
    )


def _field_errors(errors: Sequence[Any]) -> list[dict[str, Any]]:
    """Normaliza los errores de Pydantic a {loc, msg}."""
    simplified: list[dict[str, Any]] = []
    for err in errors:
        loc = err.get("loc", [])
        simplified.append(
            {
                "loc": list(loc) if not isinstance(loc, list) else loc,
                "msg": err.get("msg", "Error de validacion"),
                "type": err.get("type", "value_error"),
            }
        )
    return simplified


async def _domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return _error_response(exc.code, exc.detail, exc.status_code)


async def _http_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """HTTPException sin `code` sigue funcionando; se le asigna uno generico."""
    from fastapi import HTTPException

    status_code = (
        exc.status_code if isinstance(exc, HTTPException) else status.HTTP_500_INTERNAL_SERVER_ERROR
    )
    detail = exc.detail if isinstance(exc, HTTPException) else "Error interno del servidor"

    code_map = {
        status.HTTP_400_BAD_REQUEST: "validation_error",
        status.HTTP_401_UNAUTHORIZED: "unauthorized",
        status.HTTP_403_FORBIDDEN: "forbidden",
        status.HTTP_404_NOT_FOUND: "not_found",
        status.HTTP_409_CONFLICT: "conflict",
        status.HTTP_422_UNPROCESSABLE_ENTITY: "validation_error",
        status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
        status.HTTP_500_INTERNAL_SERVER_ERROR: "internal_error",
    }
    return _error_response(
        code=code_map.get(status_code, "internal_error"),
        detail=str(detail),
        status_code=status_code,
    )


async def _validation_error_handler(
    _request: Request, exc: RequestValidationError | ResponseValidationError
) -> JSONResponse:
    errors = _field_errors(exc.errors())
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "code": "validation_error",
            "detail": "Error de validacion en los datos enviados",
            "errors": errors,
        },
    )


async def _integrity_error_handler(_request: Request, exc: IntegrityError) -> JSONResponse:
    """Violacion de constraint de BD -> 409 conflict sin exponer SQL."""
    # Intentamos dar un mensaje util basado en el nombre del constraint.
    message = str(exc.orig) if exc.orig else str(exc)
    lower = message.lower()

    if "tables_number_active" in lower or "table_number" in lower:
        detail = "El numero de mesa ya esta en uso entre las mesas activas"
    elif "categories_name" in lower or "category" in lower:
        detail = "Ya existe una categoria con ese nombre"
    elif "products_sku" in lower or "sku" in lower:
        detail = "Ya existe un producto con ese SKU"
    elif "users_email" in lower or "email" in lower:
        detail = "Ya existe un usuario con ese correo"
    elif "orders_one_active_per_table" in lower:
        detail = "La mesa ya tiene una orden activa"
    else:
        detail = "Conflicto con los datos existentes"

    return _error_response("conflict", detail, status.HTTP_409_CONFLICT)


async def _generic_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return _error_response(
        "internal_error",
        "Error interno del servidor",
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def add_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers globales de excepciones en la app FastAPI."""
    from fastapi import HTTPException

    app.add_exception_handler(DomainError, _domain_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ResponseValidationError, _validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(IntegrityError, _integrity_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _generic_exception_handler)
