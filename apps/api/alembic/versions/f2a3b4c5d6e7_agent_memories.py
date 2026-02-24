"""Adds the agent_memories and agent_memory_versions tables.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None

SECTIONS = ("vocabulary", "playbook", "correction", "preference", "escalation_cue")
STATUSES = ("proposed", "active", "archived")


def upgrade() -> None:
    op.create_table(
        "agent_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("details_md", sa.Text, nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="proposed"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("source_thread_id", sa.String(100), nullable=False),
        sa.Column("source_run_id", sa.String(100), nullable=False),
        sa.Column("token_estimate", sa.Integer, nullable=False, server_default="0"),
        sa.Column("used_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_used_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("activated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("activated_by", sa.String(100)),
        sa.CheckConstraint(
            "section IN " + str(SECTIONS), name="ck_agent_memories_section",
        ),
        sa.CheckConstraint(
            "status IN " + str(STATUSES), name="ck_agent_memories_status",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="ck_agent_memories_confidence",
        ),
        sa.CheckConstraint(
            "status <> 'active' OR activated_by IS NOT NULL",
            name="ck_agent_memories_activation_requires_human",
        ),
        sa.CheckConstraint("token_estimate >= 0", name="ck_agent_memories_tokens"),
        sa.CheckConstraint("used_count >= 0", name="ck_agent_memories_used_count"),
    )

    op.create_index(
        "ix_agent_memories_agent_active",
        "agent_memories",
        ["agent_id", "section"],
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index("ix_agent_memories_user", "agent_memories", ["user_id"])
    op.create_index("ix_agent_memories_status", "agent_memories", ["agent_id", "status"])

    op.create_table(
        "agent_memory_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("details_md", sa.Text, nullable=False),
        sa.Column("changed_by", sa.String(100), nullable=False),
        sa.Column("change_reason", sa.Text),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("memory_id", "version", name="uq_memory_version"),
    )
    op.create_index("ix_memory_versions_memory", "agent_memory_versions", ["memory_id"])

    op.execute("""
        COMMENT ON TABLE agent_memories IS
        'How to use the knowledge base and the database — never a source of facts. '
        'Memory entries carry no chunk_id, are never eligible citations, and the '
        'verification gate rejects any answer whose only support is a memory entry.'
    """)

    op.execute("""
        CREATE TRIGGER trg_agent_memories_updated_at
        BEFORE UPDATE ON agent_memories
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_agent_memories_updated_at ON agent_memories")
    op.drop_index("ix_memory_versions_memory", table_name="agent_memory_versions")
    op.drop_table("agent_memory_versions")
    op.drop_index("ix_agent_memories_status", table_name="agent_memories")
    op.drop_index("ix_agent_memories_user", table_name="agent_memories")
    op.drop_index("ix_agent_memories_agent_active", table_name="agent_memories")
    op.drop_table("agent_memories")
