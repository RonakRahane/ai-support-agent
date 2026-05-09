"""Drops the prompt_candidates table; the prompt-candidate feature was removed.

Revision ID: 9c8d7e6f5a4b
Revises: 6e1d0f2a3b4c
Create Date: 2026-10-21
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "9c8d7e6f5a4b"
down_revision = "6e1d0f2a3b4c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("prompt_candidates")


def downgrade() -> None:
    # Recreates the table empty, in its last shape; the dropped rows cannot come back.
    op.create_table(
        "prompt_candidates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prompt_text", sa.Text, nullable=False),
        sa.Column("baseline_prompt", sa.Text, nullable=False),
        sa.Column("rationale", sa.Text, nullable=False),
        sa.Column("fingerprint", sa.String(16), nullable=False),
        sa.Column("derived_from", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(20), nullable=False, server_default="proposed"),
        sa.Column("evaluation", postgresql.JSONB),
        sa.Column("measured_delta", postgresql.JSONB),
        sa.Column("eval_label", sa.String(100)),
        sa.Column("evaluated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("regression_passed", sa.Boolean),
        sa.Column("evaluation_started_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("approved_by", sa.String(100)),
        sa.Column("approved_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("promoted_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("decided_note", sa.Text),
        sa.Column("rolled_back_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("rolled_back_by", sa.String(100)),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "status IN ('proposed','evaluating','evaluated','awaiting_human','promoted',"
            "'rejected','rolled_back')",
            name="chk_prompt_candidates_status",
        ),
        sa.CheckConstraint(
            "status <> 'evaluating' OR evaluation_started_at IS NOT NULL",
            name="chk_prompt_candidates_evaluating_has_start",
        ),
        sa.CheckConstraint(
            "status <> 'rolled_back' OR (promoted_at IS NOT NULL "
            "AND rolled_back_at IS NOT NULL AND rolled_back_by IS NOT NULL)",
            name="chk_prompt_candidates_rollback_has_promotion",
        ),
        sa.CheckConstraint(
            "status <> 'promoted' OR (approved_by IS NOT NULL "
            "AND evaluated_at IS NOT NULL AND regression_passed IS TRUE)",
            name="chk_prompt_candidates_promoted_needs_human",
        ),
        sa.CheckConstraint(
            "status <> 'evaluated' OR evaluated_at IS NOT NULL",
            name="chk_prompt_candidates_evaluated_has_timestamp",
        ),
    )
    op.create_index(
        "ix_prompt_candidates_agent_created",
        "prompt_candidates",
        ["agent_id", sa.text("created_at DESC")],
    )
    op.create_index("ix_prompt_candidates_user_id", "prompt_candidates", ["user_id"])
    op.execute(
        """
        CREATE TRIGGER trg_prompt_candidates_updated_at
        BEFORE UPDATE ON prompt_candidates
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )
