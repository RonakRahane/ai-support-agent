"""Adds a rotatable public widget key to agents.

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-08-23
"""

from __future__ import annotations

import secrets

import sqlalchemy as sa
from alembic import op

revision = "b3c4d5e6f7a8"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def _new_key() -> str:
    return f"wk_{secrets.token_urlsafe(32)}"


def upgrade() -> None:
    op.add_column("agents", sa.Column("public_key", sa.String(length=64), nullable=True))
    op.add_column(
        "agents",
        sa.Column("public_key_rotated_at", sa.DateTime(timezone=True), nullable=True),
    )

    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id FROM agents WHERE public_key IS NULL")).fetchall()
    for row in rows:
        connection.execute(
            sa.text("UPDATE agents SET public_key = :key WHERE id = :id"),
            {"key": _new_key(), "id": row[0]},
        )

    op.create_index("ix_agents_public_key", "agents", ["public_key"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_agents_public_key", table_name="agents")
    op.drop_column("agents", "public_key_rotated_at")
    op.drop_column("agents", "public_key")
