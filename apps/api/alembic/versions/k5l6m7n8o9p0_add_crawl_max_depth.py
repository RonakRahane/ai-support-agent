"""Add crawl_max_depth to knowledge_sources.

Revision ID: k5l6m7n8o9p0
Revises: j4k5l6m7n8o9
Create Date: 2026-12-03
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "k5l6m7n8o9p0"
down_revision = "j4k5l6m7n8o9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_sources", sa.Column("crawl_max_depth", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("knowledge_sources", "crawl_max_depth")

