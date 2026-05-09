"""Adds a knowledge storage limit: plans.max_storage_mb and each source's size_bytes.

Revision ID: a7c3e9d1b5f2
Revises: 9c8d7e6f5a4b
Create Date: 2026-10-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a7c3e9d1b5f2"
down_revision = "9c8d7e6f5a4b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NULL takes the code default (billing/plans.resolve_limit), so existing plan rows need no backfill.
    op.add_column("plans", sa.Column("max_storage_mb", sa.Integer(), nullable=True))
    op.add_column(
        "knowledge_sources",
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
    )
    # Existing sources start at the size of their indexed text; an upload's file size is recorded
    # the next time it is indexed.
    op.execute(
        """
        UPDATE knowledge_sources AS s
        SET size_bytes = sized.total
        FROM (
            SELECT parent_doc_id, COALESCE(SUM(octet_length(content)), 0) AS total
            FROM documents
            WHERE parent_doc_id IS NOT NULL
            GROUP BY parent_doc_id
        ) AS sized
        WHERE sized.parent_doc_id = s.id
        """
    )


def downgrade() -> None:
    op.drop_column("knowledge_sources", "size_bytes")
    op.drop_column("plans", "max_storage_mb")
