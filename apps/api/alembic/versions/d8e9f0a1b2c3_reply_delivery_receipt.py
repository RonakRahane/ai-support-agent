"""Adds a delivered_at receipt to human replies.

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-08-23
"""

import sqlalchemy as sa
from alembic import op

revision = "d8e9f0a1b2c3"
down_revision = "c7d8e9f0a1b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "COMMENT ON COLUMN messages.delivered_at IS "
        "'When this message was handed to a customer''s open widget channel. "
        "A delivery receipt, NOT a read receipt: it says the bytes reached a "
        "listening browser, not that anyone read them. NULL on an ''agent'' "
        "message means it is still queued for the customer''s return.'"
    )
    op.create_index(
        "ix_messages_undelivered_agent",
        "messages",
        ["conversation_id", "created_at"],
        postgresql_where=sa.text("role = 'agent' AND delivered_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_messages_undelivered_agent", table_name="messages")
    op.drop_column("messages", "delivered_at")
