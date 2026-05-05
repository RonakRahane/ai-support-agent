"""Adds Polar's last-modified time and product id to billing subscriptions.

Revision ID: 3d4e5f607182
Revises: 2c3d4e5f6071
Create Date: 2026-10-05
"""

import sqlalchemy as sa
from alembic import op

revision = "3d4e5f607182"
down_revision = "2c3d4e5f6071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "billing_subscriptions",
        sa.Column("polar_modified_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.add_column(
        "billing_subscriptions",
        sa.Column("polar_product_id", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("billing_subscriptions", "polar_product_id")
    op.drop_column("billing_subscriptions", "polar_modified_at")
