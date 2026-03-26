"""Adds workspace_name to users, an account name the merchant can change.

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
Create Date: 2026-09-05
"""

from alembic import op
import sqlalchemy as sa

revision = "d9e0f1a2b3c4"
down_revision = "c8d9e0f1a2b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("workspace_name", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "workspace_name")
