"""Adds visitor_id to conversations: the widget visitor a conversation belongs to.

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-09-13
"""

from alembic import op
import sqlalchemy as sa

revision = "b9c0d1e2f3a4"
down_revision = "a8b9c0d1e2f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("visitor_id", sa.String(100), nullable=True))
    op.create_index(
        "ix_conversations_agent_visitor",
        "conversations",
        ["agent_id", "visitor_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_conversations_agent_visitor", table_name="conversations")
    op.drop_column("conversations", "visitor_id")
