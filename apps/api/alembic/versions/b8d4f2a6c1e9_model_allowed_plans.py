"""Adds the plans allowed to use each model: llm_models.allowed_plans.

Revision ID: b8d4f2a6c1e9
Revises: a7c3e9d1b5f2
Create Date: 2026-10-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "b8d4f2a6c1e9"
down_revision = "a7c3e9d1b5f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NULL is every plan, so existing models stay open to everyone until the admin unticks a plan.
    op.add_column("llm_models", sa.Column("allowed_plans", JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("llm_models", "allowed_plans")
