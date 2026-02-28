"""Adds the qa_pairs review queue and the trigger that unindexes a deleted pair.

Revision ID: a4b5c6d7e8f9
Revises: e2f3a4b5c6d7
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.config import get_settings

revision = "a4b5c6d7e8f9"
down_revision = "e2f3a4b5c6d7"
branch_labels = None
depends_on = None

STATUSES = ("draft", "approved", "rejected", "stale")


def upgrade() -> None:
    op.create_table(
        "qa_pairs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
                  nullable=False),

        sa.Column("question", sa.Text, nullable=False),
        sa.Column("answer", sa.Text, nullable=False),
        sa.Column("citations", postgresql.JSONB, nullable=False, server_default="[]"),

        sa.Column("page", sa.Integer),
        sa.Column("heading_path", sa.String(500)),

        sa.Column("confidence", sa.Float, nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),

        sa.Column("question_embedding", Vector(get_settings().EMBEDDING_DIMENSION)),

        sa.Column("review_note", sa.Text),
        sa.Column("stale_reason", sa.Text),
        sa.Column("stale_from", sa.String(20)),

        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.Column("approved_at", postgresql.TIMESTAMP(timezone=True)),
        sa.Column("approved_by", sa.String(100)),

        sa.CheckConstraint("status IN " + str(STATUSES), name="chk_qa_pairs_status"),
        sa.CheckConstraint(
            "status <> 'approved' OR approved_by IS NOT NULL",
            name="chk_qa_pairs_approval_requires_human",
        ),
        sa.CheckConstraint(
            "status <> 'approved' OR approved_at IS NOT NULL",
            name="chk_qa_pairs_approval_has_timestamp",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(citations) = 'array' AND jsonb_array_length(citations) > 0",
            name="chk_qa_pairs_citations_present",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="chk_qa_pairs_confidence",
        ),
        sa.CheckConstraint(
            "char_length(btrim(question)) > 0 AND char_length(btrim(answer)) > 0",
            name="chk_qa_pairs_not_empty",
        ),
    )

    op.create_index("ix_qa_pairs_agent_status", "qa_pairs", ["agent_id", "status"])
    op.create_index("ix_qa_pairs_source", "qa_pairs", ["source_id"])
    op.create_index("ix_qa_pairs_user", "qa_pairs", ["user_id"])

    op.execute(
        """
        CREATE INDEX ix_documents_qa_pair
            ON documents ((metadata->>'qa_pair_id'))
         WHERE source_type = 'qa'
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION qa_pair_unindex() RETURNS trigger AS $$
        DECLARE
            qa_source uuid;
        BEGIN
            DELETE FROM documents
             WHERE source_type = 'qa'
               AND metadata->>'qa_pair_id' = OLD.id::text
            RETURNING parent_doc_id INTO qa_source;

            IF qa_source IS NOT NULL THEN
                UPDATE knowledge_sources
                   SET chunk_count = (
                           SELECT count(*) FROM documents WHERE parent_doc_id = qa_source
                       )
                 WHERE id = qa_source;
            END IF;

            RETURN OLD;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_qa_pairs_unindex
        BEFORE DELETE ON qa_pairs
        FOR EACH ROW EXECUTE FUNCTION qa_pair_unindex()
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_qa_pairs_updated_at
        BEFORE UPDATE ON qa_pairs
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )

    op.execute(
        """
        COMMENT ON TABLE qa_pairs IS
        'Generated Q&A awaiting human review. Nothing here is searchable until '
        'status = ''approved'', which the schema will not allow without an '
        'approved_by. An approved pair is indexed as a documents row with '
        'source_type = ''qa'' carrying metadata->>''qa_pair_id''.'
    """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_qa_pairs_updated_at ON qa_pairs")
    op.execute("DROP TRIGGER IF EXISTS trg_qa_pairs_unindex ON qa_pairs")
    op.execute(
        """
        DELETE FROM documents
         WHERE source_type = 'qa'
           AND metadata->>'qa_pair_id' IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE knowledge_sources s
           SET chunk_count = (SELECT count(*) FROM documents d WHERE d.parent_doc_id = s.id)
         WHERE s.source_type = 'qa'
        """
    )
    op.execute("DROP FUNCTION IF EXISTS qa_pair_unindex()")
    op.execute("DROP INDEX IF EXISTS ix_documents_qa_pair")
    op.drop_index("ix_qa_pairs_user", table_name="qa_pairs")
    op.drop_index("ix_qa_pairs_source", table_name="qa_pairs")
    op.drop_index("ix_qa_pairs_agent_status", table_name="qa_pairs")
    op.drop_table("qa_pairs")
