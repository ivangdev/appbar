"""add product stock and min stock

Revision ID: 35e543c91680
Revises: af641611f644
Create Date: 2026-11-27 14:28:03.500109

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "35e543c91680"
down_revision: Union[str, Sequence[str], None] = "af641611f644"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agrega stock (nullable) y min_stock a products."""
    op.add_column(
        "products",
        sa.Column("stock", sa.Integer(), nullable=True),
    )
    op.add_column(
        "products",
        sa.Column("min_stock", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_check_constraint(
        "ck_products_stock",
        "products",
        "stock IS NULL OR stock >= 0",
    )
    op.create_check_constraint(
        "ck_products_min_stock",
        "products",
        "min_stock >= 0",
    )


def downgrade() -> None:
    """Quita stock y min_stock de products."""
    op.drop_constraint("ck_products_min_stock", "products", type_="check")
    op.drop_constraint("ck_products_stock", "products", type_="check")
    op.drop_column("products", "min_stock")
    op.drop_column("products", "stock")
