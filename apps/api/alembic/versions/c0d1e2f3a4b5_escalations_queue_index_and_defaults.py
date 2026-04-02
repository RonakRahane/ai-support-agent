"""Rebuilds the inbox queue index, tightens two escalations columns and recreates the platform notices trigger.

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
Create Date: 2026-09-13
"""

from alembic import op
import sqlalchemy as sa

revision = "c0d1e2f3a4b5"
down_revision = "b9c0d1e2f3a4"
branch_labels = None
depends_on = None

INDEX = "ix_escalations_open_queue_order"

QUEUE_RANK = (
    "(CASE escalations.priority "
    "WHEN 'critical' THEN 0 "
    "WHEN 'high' THEN 1 "
    "WHEN 'medium' THEN 2 "
    "WHEN 'low' THEN 3 "
    "ELSE 4 END)"
)

OPEN_STATES = "('ESCALATED', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_FOR_CUSTOMER')"

LEGACY_RANK = (
    "(CASE priority "
    "WHEN 'critical' THEN 0 "
    "WHEN 'high' THEN 1 "
    "WHEN 'medium' THEN 2 "
    "WHEN 'low' THEN 3 "
    "ELSE 4 END)"
)


def upgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {INDEX}")
    op.execute(
        f"CREATE INDEX {INDEX} ON escalations ({QUEUE_RANK}, created_at) "
        f"WHERE state IN {OPEN_STATES}"
    )

    op.execute("ALTER TABLE escalations ALTER COLUMN status DROP DEFAULT")

    op.execute(
        """
        UPDATE escalations e
        SET created_at = COALESCE(
            (SELECT MIN(created_at) FROM support_thread_events t WHERE t.escalation_id = e.id),
            now()
        )
        WHERE e.created_at IS NULL
        """
    )
    op.alter_column(
        "escalations", "created_at",
        existing_type=sa.TIMESTAMP(timezone=True), nullable=False,
    )

    op.execute("DROP TRIGGER IF EXISTS trg_platform_notices_updated_at ON platform_notices")
    op.execute(
        """
        CREATE TRIGGER trg_platform_notices_updated_at
        BEFORE UPDATE ON platform_notices
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_platform_notices_updated_at ON platform_notices")
    op.alter_column(
        "escalations", "created_at",
        existing_type=sa.TIMESTAMP(timezone=True), nullable=True,
    )
    op.execute("ALTER TABLE escalations ALTER COLUMN status SET DEFAULT 'pending'")
    op.execute(f"DROP INDEX IF EXISTS {INDEX}")
    op.execute(
        f"CREATE INDEX {INDEX} ON escalations ({LEGACY_RANK}, created_at) "
        "WHERE status = 'open'"
    )
