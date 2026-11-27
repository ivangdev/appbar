"""Schemas de productos.

`cost` (precio de compra) solo se incluye para el rol admin: el mesero
recibe `ProductRead` (sin cost), el admin recibe `ProductReadAdmin` (con cost).
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field


class ProductCreate(BaseModel):
    """Datos para crear/actualizar un producto (solo admin)."""

    name: str = Field(
        min_length=1,
        max_length=150,
        description="Nombre del producto (ej: Cerveza Artesanal)",
    )

    category_id: UUID = Field(
        description="ID de la categoría a la que pertenece",
    )

    price: int = Field(
        ge=0,
        le=10_000_000,
        description="Precio de venta al público en pesos COP (entero)",
    )

    cost: int = Field(
        default=0,
        ge=0,
        le=10_000_000,
        description="Precio de costo/margen en pesos COP (solo admin; el mesero nunca lo ve)",
    )

    sku: str | None = Field(
        default=None,
        max_length=64,
        pattern=r"^[A-Z0-9_-]+$",
        description="SKU único del producto (formato: mayúsculas, números, guión, underline)",
    )

    stock: int | None = Field(
        default=None,
        ge=0,
        le=10_000_000,
        description="Stock actual. null = no se controla stock para este producto",
    )

    min_stock: int = Field(
        default=0,
        ge=0,
        le=10_000_000,
        description="Umbral de alerta de stock bajo (solo relevante si stock != null)",
    )


class ProductRead(BaseModel):
    """Producto visible para el mesero (SIN cost, SIN stock)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category_id: UUID
    price: int
    sku: str | None
    is_active: bool


class ProductUpdate(BaseModel):
    """Actualizacion parcial de un producto (solo admin).

    Permite editar precio/costo/SKU/stock, mover de categoria y reactivar
    (is_active=True) un producto con soft-delete.
    """

    name: str | None = Field(default=None, min_length=1, max_length=150)
    category_id: UUID | None = None
    price: int | None = Field(default=None, ge=0, le=10_000_000)
    cost: int | None = Field(default=None, ge=0, le=10_000_000)
    sku: str | None = Field(default=None, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    stock: int | None = Field(
        default=None,
        ge=0,
        le=10_000_000,
        description="null = no controlar stock",
    )
    min_stock: int | None = Field(default=None, ge=0, le=10_000_000)
    is_active: bool | None = None


class ProductReadAdmin(ProductRead):
    """Producto visible para el admin (incluye cost, stock y alerta)."""

    cost: int
    stock: int | None
    min_stock: int

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_low_stock(self) -> bool | None:
        """True si el stock esta controlado y bajo del minimo."""
        if self.stock is None:
            return None
        return self.stock <= self.min_stock
