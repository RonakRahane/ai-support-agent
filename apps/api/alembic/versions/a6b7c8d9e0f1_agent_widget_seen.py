"""Adds columns recording when and from which origin an agent's widget was seen.

Revision ID: a6b7c8d9e0f1
Revises: f7a8b9c0d1e2
"""

from alembic import op
import sqlalchemy as sa

revision = "a6b7c8d9e0f1"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("widget_first_seen_at", sa.TIMESTAMP(timezone=True), nullable=True))
    op.add_column("agents", sa.Column("widget_last_seen_at", sa.TIMESTAMP(timezone=True), nullable=True))
    op.add_column("agents", sa.Column("widget_last_origin", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "widget_last_origin")
    op.drop_column("agents", "widget_last_seen_at")
    op.drop_column("agents", "widget_first_seen_at")
