"""Endpoints de categorias del catalogo.

- GET: mesero/admin (el mesero solo ve activas).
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
from app.models.category import Category
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services import catalog as catalog_service

router = APIRouter(prefix="/categories", tags=["categories"])


def _category_conflict() -> DomainError:
    return DomainError(
        code="conflict",
        detail="Ya existe una categoria con ese nombre",
        status_code=409,
    )


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _category_conflict() from exc


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated["Session", Depends(get_db)]


@router.get("", response_model=list[CategoryRead])
def list_categories(user: CurrentUser, db: DbSession) -> list[Category]:
    """Lista categorias ordenadas. El mesero solo ve las activas."""
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where(Category.is_active.is_(True))
    return list(db.scalars(stmt).all())


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, db: DbSession, _user: AdminUser) -> Category:
    """Crea una categoria (admin). 409 si el nombre ya existe (constraint de BD)."""
    category = catalog_service.create_category(db, payload)
    _commit_or_conflict(db)
    db.refresh(category)
    return category


@router.put("/{id}", response_model=CategoryRead)
def update_category(
    id: uuid.UUID,  # noqa: A002
    payload: CategoryCreate,
    db: DbSession,
    _user: AdminUser,
) -> Category:
    """Actualiza una categoria (admin)."""
    category = db.get(Category, id)
    if category is None:
        raise DomainError(code="not_found", detail="Categoria no encontrada", status_code=404)
    catalog_service.update_category(db, category, payload)
    _commit_or_conflict(db)
    db.refresh(category)
    return category


@router.patch("/{id}", response_model=CategoryRead)
def patch_category(
    id: uuid.UUID,  # noqa: A002
    payload: CategoryUpdate,
    db: DbSession,
    _user: AdminUser,
) -> Category:
    """Actualiza parcialmente una categoria (admin), incluido is_active."""
    category = db.get(Category, id)
    if category is None:
        raise DomainError(code="not_found", detail="Categoria no encontrada", status_code=404)
    catalog_service.patch_category(db, category, payload)
    _commit_or_conflict(db)
    db.refresh(category)
    return category


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(id: uuid.UUID, db: DbSession, _user: AdminUser) -> None:  # noqa: A002
    """Soft-delete de una categoria (admin): is_active = False."""
    category = db.get(Category, id)
    if category is None:
        raise DomainError(code="not_found", detail="Categoria no encontrada", status_code=404)

    category.is_active = False
    db.commit()
