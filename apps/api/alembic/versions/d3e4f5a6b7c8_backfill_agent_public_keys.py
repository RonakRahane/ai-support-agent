"""Backfills a widget key for every agent created without one.

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-09-27
"""

from __future__ import annotations

import secrets

import sqlalchemy as sa
from alembic import op

revision = "d3e4f5a6b7c8"
down_revision = "c2d3e4f5a6b7"
branch_labels = None
depends_on = None


def _new_key() -> str:
    return f"wk_{secrets.token_urlsafe(32)}"


def upgrade() -> None:
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id FROM agents WHERE public_key IS NULL")).fetchall()
    for row in rows:
        connection.execute(
            sa.text("UPDATE agents SET public_key = :key WHERE id = :id AND public_key IS NULL"),
            {"key": _new_key(), "id": row[0]},
        )


def downgrade() -> None:
    pass
