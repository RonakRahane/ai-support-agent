"""Adds an index matching the inbox queue order.

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
Create Date: 2026-08-23
"""

from __future__ import annotations

from alembic import op

revision = "e6f7a8b9c0d1"
down_revision = "d5e6f7a8b9c0"
branch_labels = None
depends_on = None

INDEX = "ix_escalations_open_queue_order"

PRIORITY_CASE = (
    "(CASE priority "
    "WHEN 'critical' THEN 0 "
    "WHEN 'high' THEN 1 "
    "WHEN 'medium' THEN 2 "
    "WHEN 'low' THEN 3 "
    "ELSE 4 END)"
)


def upgrade() -> None:
    op.execute(
        f"CREATE INDEX {INDEX} ON escalations ({PRIORITY_CASE}, created_at) "
        "WHERE status = 'open'"
    )


def downgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {INDEX}")
