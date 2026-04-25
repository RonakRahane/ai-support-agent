"""Adds the improvement_suggestions table, one row per suggested fix.

Revision ID: 9d8e7f6a5b4c
Revises: e002bc1c9505
Create Date: 2026-09-30
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "9d8e7f6a5b4c"
down_revision = "e002bc1c9505"
branch_labels = None
depends_on = None

KINDS = ("answer", "rule")
STATUSES = ("draft", "testing", "ready", "failed_test", "applied", "rolled_back", "dismissed")
OPEN_STATUSES = ("draft", "testing", "ready", "failed_test")


def _in(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def upgrade() -> None:
    op.create_table(
        "improvement_suggestions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("gap_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("knowledge_gaps.id", ondelete="SET NULL"), nullable=True),
        sa.Column("cluster_key", sa.String(200), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("proposed_answer", sa.Text(), nullable=True),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_memories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("evidence", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("provenance", sa.String(200), nullable=False),
        sa.Column("edited_by", sa.String(100), nullable=True),
        sa.Column("edited_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("test_result", postgresql.JSONB(), nullable=True),
        sa.Column("tested_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("applied_by", sa.String(100), nullable=True),
        sa.Column("applied_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("applied_ref", sa.String(100), nullable=True),
        sa.Column("impact", postgresql.JSONB(), nullable=True),
        sa.Column("impact_measured_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.CheckConstraint(f"kind IN {_in(KINDS)}", name="ck_improvement_suggestions_kind"),
        sa.CheckConstraint(f"status IN {_in(STATUSES)}", name="ck_improvement_suggestions_status"),
        sa.CheckConstraint(
            "kind <> 'answer' OR length(btrim(coalesce(proposed_answer, ''))) > 0",
            name="ck_improvement_suggestions_answer_has_text",
        ),
        sa.CheckConstraint(
            "kind <> 'rule' OR memory_id IS NOT NULL OR status IN ('dismissed', 'rolled_back')",
            name="ck_improvement_suggestions_rule_has_memory",
        ),
        sa.CheckConstraint(
            "status NOT IN ('applied', 'rolled_back') OR (applied_by IS NOT NULL AND applied_at IS NOT NULL)",
            name="ck_improvement_suggestions_applied_by_someone",
        ),
        sa.CheckConstraint("length(btrim(question)) > 0", name="ck_improvement_suggestions_question"),
    )
    op.create_index(
        "ix_improvement_suggestions_agent_status", "improvement_suggestions",
        ["agent_id", "status", sa.text("created_at DESC")],
    )
    op.create_index("ix_improvement_suggestions_user", "improvement_suggestions", ["user_id"])
    op.create_index("ix_improvement_suggestions_gap", "improvement_suggestions", ["gap_id"])
    op.create_index("uq_improvement_suggestions_memory", "improvement_suggestions", ["memory_id"], unique=True)
    op.create_index(
        "uq_improvement_suggestions_open_answer", "improvement_suggestions",
        ["agent_id", "cluster_key"], unique=True,
        postgresql_where=sa.text(f"kind = 'answer' AND status IN {_in(OPEN_STATUSES)}"),
    )
    op.execute(
        """
        CREATE TRIGGER trg_improvement_suggestions_updated_at
        BEFORE UPDATE ON improvement_suggestions
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_improvement_suggestions_updated_at ON improvement_suggestions")
    op.drop_table("improvement_suggestions")
