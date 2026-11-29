"""Logica de negocio del catalogo (categorias y productos).

Separa el HTTP de la persistencia. Los routers hacen commit y capturan
IntegrityError para convertirlo en DomainError('conflict').
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models.category import Category
from app.models.product import Product
from app.schemas.category import CategoryCreate, CategoryUpdate
from app.schemas.product import ProductCreate, ProductUpdate


def create_category(db: Session, payload: CategoryCreate) -> Category:
    """Crea una categoria (sin commit)."""
    category = Category(name=payload.name, sort_order=payload.sort_order)
    db.add(category)
    return category


def update_category(
    db: Session,
    category: Category,
    payload: CategoryCreate,
) -> Category:
    """Actualiza una categoria completa (PUT)."""
    category.name = payload.name
    category.sort_order = payload.sort_order
    return category


def patch_category(
    db: Session,
    category: Category,
    payload: CategoryUpdate,
) -> Category:
    """Actualiza parcialmente una categoria."""
    if payload.name is not None:
        category.name = payload.name
    if payload.sort_order is not None:
        category.sort_order = payload.sort_order
    if payload.is_active is not None:
        category.is_active = payload.is_active
    return category


def _ensure_category_exists(db: Session, category_id: uuid.UUID | None) -> None:
    """Valida que la categoria exista antes de crear/editar un producto."""
    if category_id is None:
        return
    if db.get(Category, category_id) is None:
        raise DomainError(
            code="not_found",
            detail="Categoria no encontrada",
            status_code=404,
        )


def create_product(db: Session, payload: ProductCreate) -> Product:
    """Crea un producto (sin commit)."""
    _ensure_category_exists(db, payload.category_id)
    product = Product(
        name=payload.name,
        category_id=payload.category_id,
        price=payload.price,
        cost=payload.cost,
        sku=payload.sku,
        stock=payload.stock,
        min_stock=payload.min_stock,
    )
    db.add(product)
    return product


def update_product(db: Session, product: Product, payload: ProductCreate) -> Product:
    """Actualiza un producto completo (PUT)."""
    _ensure_category_exists(db, payload.category_id)
    product.name = payload.name
    product.category_id = payload.category_id
    product.price = payload.price
    product.cost = payload.cost
    product.sku = payload.sku
    product.stock = payload.stock
    product.min_stock = payload.min_stock
    return product


def patch_product(db: Session, product: Product, payload: ProductUpdate) -> Product:
    """Actualiza parcialmente un producto."""
    _ensure_category_exists(db, payload.category_id)
    if payload.name is not None:
        product.name = payload.name
    if payload.category_id is not None:
        product.category_id = payload.category_id
    if payload.price is not None:
        product.price = payload.price
    if payload.cost is not None:
        product.cost = payload.cost
    if "sku" in payload.model_fields_set:
        product.sku = payload.sku
    if "stock" in payload.model_fields_set:
        product.stock = payload.stock
    if payload.min_stock is not None:
        product.min_stock = payload.min_stock
    if payload.is_active is not None:
        product.is_active = payload.is_active
    return product
