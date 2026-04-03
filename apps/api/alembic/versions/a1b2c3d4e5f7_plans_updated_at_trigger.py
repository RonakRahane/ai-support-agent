"""Adds the updated_at trigger on plans and backfills empty values.

Revision ID: a1b2c3d4e5f7
Revises: f5a6b7c8d9e0
Create Date: 2026-09-23
"""

from __future__ import annotations

from alembic import op

revision = "a1b2c3d4e5f7"
down_revision = "f5a6b7c8d9e0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TRIGGER trg_plans_updated_at
        BEFORE UPDATE ON plans
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )
    op.execute("UPDATE plans SET updated_at = created_at WHERE updated_at IS NULL")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_plans_updated_at ON plans")
