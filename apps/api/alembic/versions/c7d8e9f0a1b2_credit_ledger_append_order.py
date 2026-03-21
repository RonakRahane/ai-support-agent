"""Adds a seq column to credit_ledger so append order survives concurrent writes.

Revision ID: c7d8e9f0a1b2
Revises: b6c7d8e9f0a1
"""

from alembic import op

revision = "c7d8e9f0a1b2"
down_revision = "b6c7d8e9f0a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE credit_ledger ADD COLUMN seq BIGSERIAL")
    op.execute("ALTER TABLE credit_ledger ALTER COLUMN created_at SET DEFAULT clock_timestamp()")

    op.execute("CREATE INDEX ix_credit_ledger_user_seq ON credit_ledger (user_id, seq DESC)")

    op.execute(
        "COMMENT ON COLUMN credit_ledger.seq IS "
        "'Append order. Assigned at INSERT while the writer holds the per-account "
        "advisory lock, so it is the order the entries actually happened in — "
        "created_at is the wall clock and is not a safe sort key under contention.'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_credit_ledger_user_seq")
    op.execute("ALTER TABLE credit_ledger ALTER COLUMN created_at SET DEFAULT now()")
    op.execute("ALTER TABLE credit_ledger DROP COLUMN IF EXISTS seq")
