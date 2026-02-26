"""Adds the append-only credit_ledger table for every credit movement.

Revision ID: c5d6e7f8a9b0
Revises: b4c5d6e7f8a9
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c5d6e7f8a9b0"
down_revision = "b4c5d6e7f8a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "credit_ledger",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entry_type", sa.String(20), nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),
        sa.Column("balance_after", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(255), nullable=False),
        sa.Column("reference_type", sa.String(40)),
        sa.Column("reference_id", sa.String(100)),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("cost_usd", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column("idempotency_key", sa.String(200), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),

        sa.UniqueConstraint("idempotency_key", name="uq_credit_ledger_idempotency_key"),
        sa.CheckConstraint("balance_after >= 0",
                           name="chk_credit_ledger_balance_non_negative"),
        sa.CheckConstraint(
            "entry_type IN ('allocation','topup','refund','adjustment','consumption','expiry')",
            name="chk_credit_ledger_entry_type",
        ),
        sa.CheckConstraint(
            "(entry_type IN ('allocation','topup','refund') AND amount > 0) "
            "OR (entry_type IN ('consumption','expiry') AND amount < 0) "
            "OR (entry_type = 'adjustment' AND amount <> 0)",
            name="chk_credit_ledger_amount_sign",
        ),
        sa.CheckConstraint("cost_usd >= 0", name="chk_credit_ledger_cost_non_negative"),
        sa.CheckConstraint(r"period ~ '^\d{4}-\d{2}$'",
                           name="chk_credit_ledger_period_format"),
    )

    op.create_index("ix_credit_ledger_user_created", "credit_ledger",
                    ["user_id", sa.text("created_at DESC")])
    op.create_index("ix_credit_ledger_user_period_type", "credit_ledger",
                    ["user_id", "period", "entry_type"])
    op.create_index("ix_credit_ledger_reference", "credit_ledger",
                    ["reference_type", "reference_id"])

    op.execute("""
        CREATE OR REPLACE FUNCTION refuse_credit_ledger_update() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION
                'credit_ledger is append-only; correct a mistake with a new '
                'adjustment entry rather than editing history';
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER trg_credit_ledger_append_only
        BEFORE UPDATE ON credit_ledger
        FOR EACH ROW EXECUTE FUNCTION refuse_credit_ledger_update()
    """)

    op.execute("""
        COMMENT ON TABLE credit_ledger IS
        'Append-only. The balance is SUM(amount), never a stored number; '
        'balance_after is an immutable receipt, and a disagreement between the '
        'two is a finding rather than a value to trust.'
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_credit_ledger_append_only ON credit_ledger")
    op.execute("DROP FUNCTION IF EXISTS refuse_credit_ledger_update()")
    op.drop_index("ix_credit_ledger_reference", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_user_period_type", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_user_created", table_name="credit_ledger")
    op.drop_table("credit_ledger")
