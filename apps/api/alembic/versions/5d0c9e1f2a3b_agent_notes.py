"""Adds agent notes, their version history, the 'note' source type and a per-plan notes length limit.

Revision ID: 5d0c9e1f2a3b
Revises: 8293041a5b6c
Create Date: 2026-10-13
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "5d0c9e1f2a3b"
down_revision = "8293041a5b6c"
branch_labels = None
depends_on = None


_OLD_TYPES = "('pdf', 'text', 'url', 'qa', 'shopify')"
_NEW_TYPES = "('pdf', 'text', 'url', 'qa', 'shopify', 'note')"


def _swap(table: str, constraint: str, types: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {constraint}")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {constraint} CHECK (source_type IN {types})")


def upgrade() -> None:
    op.create_table(
        "agent_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_md", sa.Text, nullable=False, server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="0"),
        sa.Column("updated_by", sa.String(100), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("version >= 0", name="chk_agent_notes_version"),
    )
    op.create_index("ix_agent_notes_agent", "agent_notes", ["agent_id"], unique=True)
    op.create_index("ix_agent_notes_user", "agent_notes", ["user_id"])
    op.execute(
        "CREATE TRIGGER trg_agent_notes_updated_at BEFORE UPDATE ON agent_notes "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )

    op.create_table(
        "agent_note_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("note_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_notes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("content_md", sa.Text, nullable=False),
        sa.Column("changed_by", sa.String(100), nullable=False),
        sa.Column("changed_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_agent_note_versions_note", "agent_note_versions", ["note_id", "version"], unique=True,
    )
    op.create_index("ix_agent_note_versions_user", "agent_note_versions", ["user_id"])
    op.create_index("ix_agent_note_versions_agent", "agent_note_versions", ["agent_id"])

    _swap("knowledge_sources", "chk_knowledge_sources_type", _NEW_TYPES)
    _swap("documents", "chk_documents_source_type", _NEW_TYPES)

    op.add_column("plans", sa.Column("max_note_chars", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("plans", "max_note_chars")

    op.execute("DELETE FROM documents WHERE source_type = 'note'")
    op.execute("DELETE FROM knowledge_sources WHERE source_type = 'note'")
    _swap("knowledge_sources", "chk_knowledge_sources_type", _OLD_TYPES)
    _swap("documents", "chk_documents_source_type", _OLD_TYPES)

    op.drop_index("ix_agent_note_versions_agent", table_name="agent_note_versions")
    op.drop_index("ix_agent_note_versions_user", table_name="agent_note_versions")
    op.drop_index("ix_agent_note_versions_note", table_name="agent_note_versions")
    op.drop_table("agent_note_versions")
    op.execute("DROP TRIGGER IF EXISTS trg_agent_notes_updated_at ON agent_notes")
    op.drop_index("ix_agent_notes_user", table_name="agent_notes")
    op.drop_index("ix_agent_notes_agent", table_name="agent_notes")
    op.drop_table("agent_notes")
