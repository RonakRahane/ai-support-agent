"""Adds page_diagnostics to knowledge sources: which pages were read and which were not.

Revision ID: b6c7d8e9f0a1
Revises: a5b6c7d8e9f0
Create Date: 2026-08-22
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b6c7d8e9f0a1"
down_revision = "a5b6c7d8e9f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_sources",
        sa.Column("page_diagnostics", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    op.execute(
        "COMMENT ON COLUMN knowledge_sources.page_diagnostics IS "
        "'Per-page extraction record for the chunk set that is currently live: "
        "{version, total_pages, pages:[{p,s,t}], counts, table_count} where s is "
        "ok|ocr|blank|unreadable and t is the tables found on that page. Written "
        "in the same transaction as the chunk swap, so it always describes the "
        "chunks that exist. NULL for sources ingested before 04.10.'"
    )


def downgrade() -> None:
    op.drop_column("knowledge_sources", "page_diagnostics")
