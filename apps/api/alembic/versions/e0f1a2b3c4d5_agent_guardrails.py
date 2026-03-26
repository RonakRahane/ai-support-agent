"""Adds guardrails to agents: what the agent will not say.

Revision ID: e0f1a2b3c4d5
Revises: d9e0f1a2b3c4
Create Date: 2026-09-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e0f1a2b3c4d5"
down_revision = "d9e0f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("guardrails", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "guardrails")
