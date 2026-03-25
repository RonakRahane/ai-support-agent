"""Adds conflicting_sources to knowledge gaps, naming the documents behind a conflict.

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-08-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "c4d5e6f7a8b9"
down_revision = "b3c4d5e6f7a8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_gaps",
        sa.Column(
            "conflicting_sources",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.execute(
        "COMMENT ON COLUMN knowledge_gaps.conflicting_sources IS "
        "'[{source_id, title}] for a conflict gap; empty otherwise. Denormalised "
        "so a deleted document is still named. See step 07.9.'"
    )


def downgrade() -> None:
    op.drop_column("knowledge_gaps", "conflicting_sources")
