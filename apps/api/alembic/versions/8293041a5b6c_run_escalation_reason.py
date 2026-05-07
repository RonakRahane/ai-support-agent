"""Adds escalation_reason to runs and time indexes on runs and tool calls.

Revision ID: 8293041a5b6c
Revises: 7182930a4b5c
Create Date: 2026-10-12
"""

import sqlalchemy as sa
from alembic import op

revision = "8293041a5b6c"
down_revision = "7182930a4b5c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("escalation_reason", sa.String(length=50), nullable=True))
    # Platform-wide time-window reads would otherwise scan both tables.
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_agent_runs_created", "agent_runs", ["created_at"],
            postgresql_concurrently=True, if_not_exists=True,
        )
        op.create_index(
            "ix_tool_calls_created", "tool_calls", ["created_at"],
            postgresql_concurrently=True, if_not_exists=True,
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index("ix_tool_calls_created", table_name="tool_calls", postgresql_concurrently=True, if_exists=True)
        op.drop_index("ix_agent_runs_created", table_name="agent_runs", postgresql_concurrently=True, if_exists=True)
    op.drop_column("agent_runs", "escalation_reason")
