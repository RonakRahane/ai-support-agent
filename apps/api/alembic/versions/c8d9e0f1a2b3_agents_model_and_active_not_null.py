"""Backfills agents.model and agents.is_active and makes them NOT NULL.

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f1a2
Create Date: 2026-09-05
"""

from alembic import op
import sqlalchemy as sa

revision = "c8d9e0f1a2b3"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None

FALLBACK_MODEL = "gpt-4o"


def upgrade() -> None:
    op.execute("UPDATE agents SET is_active = true WHERE is_active IS NULL")
    op.execute(
        f"""
        UPDATE agents
           SET model = COALESCE(
                 (SELECT model_id FROM llm_models
                   WHERE is_enabled IS TRUE AND is_default IS TRUE
                   ORDER BY model_id LIMIT 1),
                 '{FALLBACK_MODEL}'
               )
         WHERE model IS NULL
        """
    )

    op.alter_column(
        "agents", "is_active",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("true"),
    )
    op.alter_column(
        "agents", "model",
        existing_type=sa.String(length=100),
        nullable=False,
        server_default=sa.text(f"'{FALLBACK_MODEL}'"),
    )


def downgrade() -> None:
    op.alter_column(
        "agents", "model", existing_type=sa.String(length=100),
        nullable=True, server_default=None,
    )
    op.alter_column(
        "agents", "is_active",
        existing_type=sa.Boolean(),
        nullable=True,
        server_default=None,
    )
