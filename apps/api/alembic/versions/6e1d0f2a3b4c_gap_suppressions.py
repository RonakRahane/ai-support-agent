"""Adds gap_suppressions so a deleted knowledge gap is not rebuilt from older failures.

Revision ID: 6e1d0f2a3b4c
Revises: 5d0c9e1f2a3b
Create Date: 2026-10-13
"""

import sqlalchemy as sa
from alembic import op

revision = "6e1d0f2a3b4c"
down_revision = "5d0c9e1f2a3b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Same key as knowledge_gaps: one row per agent and deleted question group.
    op.create_table(
        "gap_suppressions",
        sa.Column("user_id", sa.String(100), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_key", sa.String(200), nullable=False),
        sa.Column("deleted_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("agent_id", "cluster_key", name="pk_gap_suppressions"),
    )
    op.create_index("ix_gap_suppressions_user", "gap_suppressions", ["user_id"])


def downgrade() -> None:
    op.drop_table("gap_suppressions")
