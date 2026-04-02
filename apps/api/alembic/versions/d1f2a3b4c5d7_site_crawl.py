"""Adds crawl scope, page limit and crawl stats to knowledge sources.

Revision ID: d1f2a3b4c5d7
Revises: c0d1e2f3a4b5
Create Date: 2026-09-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d1f2a3b4c5d7"
down_revision = "c0d1e2f3a4b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_sources",
        sa.Column("crawl_scope", sa.String(length=16), nullable=False, server_default="page"),
    )
    op.add_column("knowledge_sources", sa.Column("crawl_max_pages", sa.Integer(), nullable=True))
    op.add_column(
        "knowledge_sources",
        sa.Column("crawl_stats", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("knowledge_sources", "crawl_stats")
    op.drop_column("knowledge_sources", "crawl_max_pages")
    op.drop_column("knowledge_sources", "crawl_scope")
