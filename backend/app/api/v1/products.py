"""Endpoints de productos del catalogo.

- GET: mesero/admin. El mesero NO recibe `cost` (solo price).
- POST/PUT/PATCH/DELETE: solo admin.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.db import get_db
from app.core.errors import DomainError
from app.models.enums import UserRole
from app.models.product import Product
from app.models.user import User
from app.schemas.product import (
    ProductCreate,
    ProductRead,
    ProductReadAdmin,
    ProductUpdate,
)
from app.services import catalog as catalog_service

router = APIRouter(prefix="/products", tags=["products"])


def _product_conflict(exc: IntegrityError) -> DomainError:
    message = str(exc.orig).lower() if exc.orig else str(exc).lower()
    if "sku" in message:
        detail = "Ya existe un producto con ese SKU"
    elif "category" in message:
        detail = "Categoria no encontrada"
    else:
        detail = "Conflicto al guardar el producto"
    return DomainError(code="conflict", detail=detail, status_code=409)


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _product_conflict(exc) from exc


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


def _serialize(product: Product, include_cost: bool) -> ProductRead | ProductReadAdmin:
    """Devuelve el schema con o sin `cost` segun el rol."""
    if include_cost:
        return ProductReadAdmin.model_validate(product)
    return ProductRead.model_validate(product)


@router.get("", response_model=list[ProductRead | ProductReadAdmin])
def list_products(
    user: CurrentUser,
    db: DbSession,
    category_id: uuid.UUID | None = None,
) -> list[ProductRead | ProductReadAdmin]:
    """Lista productos (filtrable por categoria). El mesero solo ve activos y sin cost."""
    stmt = select(Product).order_by(Product.name)
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)

    is_admin = user.role == UserRole.ADMIN.value
    if not is_admin:
        stmt = stmt.where(Product.is_active.is_(True))

    products = db.scalars(stmt).all()
    return [_serialize(product, is_admin) for product in products]


@router.post("", response_model=ProductReadAdmin, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: DbSession, _user: AdminUser) -> Product:
    """Crea un producto (admin)."""
    product = catalog_service.create_product(db, payload)
    _commit_or_conflict(db)
    db.refresh(product)
    return product


@router.put("/{id}", response_model=ProductReadAdmin)
def update_product(
    id: uuid.UUID,  # noqa: A002
    payload: ProductCreate,
    db: DbSession,
    _user: AdminUser,
) -> Product:
    """Actualiza un producto (admin)."""
    product = db.get(Product, id)
    if product is None:
        raise DomainError(code="not_found", detail="Producto no encontrado", status_code=404)
    catalog_service.update_product(db, product, payload)
    _commit_or_conflict(db)
    db.refresh(product)
    return product


@router.patch("/{id}", response_model=ProductReadAdmin)
def patch_product(
    id: uuid.UUID,  # noqa: A002
    payload: ProductUpdate,
    db: DbSession,
    _user: AdminUser,
) -> Product:
    """Actualiza parcialmente un producto (admin), incluido is_active/SKU."""
    product = db.get(Product, id)
    if product is None:
        raise DomainError(code="not_found", detail="Producto no encontrado", status_code=404)
    catalog_service.patch_product(db, product, payload)
    _commit_or_conflict(db)
    db.refresh(product)
    return product


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(id: uuid.UUID, db: DbSession, _user: AdminUser) -> None:  # noqa: A002
    """Soft-delete de un producto (admin): is_active = False."""
    product = db.get(Product, id)
    if product is None:
        raise DomainError(code="not_found", detail="Producto no encontrado", status_code=404)

    product.is_active = False
    db.commit()
