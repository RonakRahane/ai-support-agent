"""Add escalation_alerts_enabled and escalation_email to agents.

Revision ID: l6m7n8o9p0q1
Revises: k5l6m7n8o9p0
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "l6m7n8o9p0q1"
down_revision = "k5l6m7n8o9p0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column(
            "escalation_alerts_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "agents",
        sa.Column("escalation_email", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("agents", "escalation_email")
    op.drop_column("agents", "escalation_alerts_enabled")

