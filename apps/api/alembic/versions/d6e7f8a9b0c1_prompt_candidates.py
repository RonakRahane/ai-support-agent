"""Adds the prompt_candidates table for the gated prompt-improvement loop.

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d6e7f8a9b0c1"
down_revision = "c5d6e7f8a9b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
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

        sa.Column("approved_by", sa.String(100)),
        sa.Column("approved_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("promoted_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("decided_note", sa.Text),

        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),

        sa.CheckConstraint(
            "status IN ('proposed','evaluated','awaiting_human','promoted','rejected')",
            name="chk_prompt_candidates_status",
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

    op.execute(
        """
        CREATE TRIGGER trg_prompt_candidates_updated_at
        BEFORE UPDATE ON prompt_candidates
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_prompt_candidates_updated_at ON prompt_candidates")
    op.drop_index("ix_prompt_candidates_agent_created", table_name="prompt_candidates")
    op.drop_table("prompt_candidates")
