"""Backfills a visitor_id on every conversation that has none.

Revision ID: f5a6b7c8d9e0
Revises: e2f3a4b5c6d8
Create Date: 2026-09-23
"""

from __future__ import annotations

from alembic import op

revision = "f5a6b7c8d9e0"
down_revision = "e2f3a4b5c6d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE conversations
           SET visitor_id = 'dashboard:' || user_id
         WHERE visitor_id IS NULL
           AND source = 'dashboard'
        """
    )

    op.execute(
        """
        UPDATE conversations
           SET visitor_id = 'legacy:' || id::text
         WHERE visitor_id IS NULL
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE conversations
           SET visitor_id = NULL
         WHERE visitor_id LIKE 'legacy:%'
            OR visitor_id = 'dashboard:' || user_id
        """
    )
