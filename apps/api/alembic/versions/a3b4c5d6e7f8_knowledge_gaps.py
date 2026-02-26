"""Adds the knowledge_gaps table for questions the knowledge base could not answer.

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "a3b4c5d6e7f8"
down_revision = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None

STATUSES = ("open", "resolved", "dismissed")


def upgrade() -> None:
    op.create_table(
        "knowledge_gaps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),

        sa.Column("question_text", sa.Text, nullable=False),
        sa.Column("cluster_key", sa.String(200), nullable=False),
        sa.Column("cluster_terms", postgresql.JSONB),

        sa.Column("occurrence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("first_seen_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("last_seen_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),

        sa.Column("sample_run_ids", postgresql.JSONB, nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("failure_mode", sa.String(30), nullable=False,
                  server_default="no_results"),

        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("suggested_content", sa.Text),

        sa.Column("resolved_by_document_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("documents.id", ondelete="SET NULL")),
        sa.Column("resolved_by", sa.String(100)),
        sa.Column("resolved_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("verified_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("verification_passed", sa.Boolean),
        sa.Column("verification_note", sa.Text),

        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),

        sa.CheckConstraint("status IN " + str(STATUSES), name="ck_knowledge_gaps_status"),
        sa.CheckConstraint("occurrence_count >= 1", name="ck_knowledge_gaps_count"),
        sa.CheckConstraint(
            "status <> 'resolved' OR resolved_by IS NOT NULL",
            name="ck_knowledge_gaps_resolution_attributed",
        ),
        sa.CheckConstraint(
            "verified_at IS NULL OR resolved_at IS NOT NULL",
            name="ck_knowledge_gaps_verify_after_resolve",
        ),
        sa.UniqueConstraint("agent_id", "cluster_key", name="uq_gap_agent_cluster"),
    )

    op.create_index(
        "ix_knowledge_gaps_open",
        "knowledge_gaps",
        ["agent_id", "occurrence_count"],
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_index("ix_knowledge_gaps_user", "knowledge_gaps", ["user_id"])

    op.execute("""
        COMMENT ON TABLE knowledge_gaps IS
        'Questions the knowledge base could not answer, clustered. The '
        'verified_at/verification_passed pair is what makes this a loop rather '
        'than a report: a gap is only closed once re-asking the original '
        'question actually succeeds.'
    """)

    op.execute("""
        CREATE TRIGGER trg_knowledge_gaps_updated_at
        BEFORE UPDATE ON knowledge_gaps
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_knowledge_gaps_updated_at ON knowledge_gaps")
    op.drop_index("ix_knowledge_gaps_user", table_name="knowledge_gaps")
    op.drop_index("ix_knowledge_gaps_open", table_name="knowledge_gaps")
    op.drop_table("knowledge_gaps")
