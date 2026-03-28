"""Adds the platform_notices table for a message shown to every merchant.

Revision ID: e1f2a3b4c5d7
Revises: d1e2f3a4b5c6
Create Date: 2026-09-08
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e1f2a3b4c5d7"
down_revision = "d1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_notices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("level", sa.String(16), nullable=False, server_default="info"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("starts_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("ends_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.CheckConstraint("level IN ('info', 'warning', 'critical')",
                           name="ck_platform_notice_level"),
        sa.CheckConstraint("char_length(btrim(message)) BETWEEN 1 AND 500",
                           name="ck_platform_notice_message_length"),
        sa.CheckConstraint("ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at",
                           name="ck_platform_notice_window"),
    )
    op.create_index(
        "ix_platform_notices_live",
        "platform_notices",
        ["created_at"],
        unique=False,
        postgresql_where=sa.text("is_active"),
    )


def downgrade() -> None:
    op.drop_index("ix_platform_notices_live", table_name="platform_notices")
    op.drop_table("platform_notices")
