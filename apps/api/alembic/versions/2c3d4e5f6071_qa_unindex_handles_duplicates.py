"""Fixes the Q&A unindex trigger so deleting a pair indexed twice works.

Revision ID: 2c3d4e5f6071
Revises: 1b2c3d4e5f60
Create Date: 2026-10-02
"""

from alembic import op

revision = "2c3d4e5f6071"
down_revision = "1b2c3d4e5f60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION qa_pair_unindex() RETURNS trigger AS $$
        DECLARE
            parents uuid[];
        BEGIN
            WITH removed AS (
                DELETE FROM documents
                 WHERE source_type = 'qa'
                   AND metadata->>'qa_pair_id' = OLD.id::text
                RETURNING parent_doc_id
            )
            SELECT array_agg(DISTINCT parent_doc_id) FILTER (WHERE parent_doc_id IS NOT NULL)
              INTO parents
              FROM removed;

            IF parents IS NOT NULL THEN
                UPDATE knowledge_sources
                   SET chunk_count = (
                           SELECT count(*) FROM documents WHERE parent_doc_id = knowledge_sources.id
                       )
                 WHERE id = ANY(parents);
            END IF;

            RETURN OLD;
        END;
        $$ LANGUAGE plpgsql
        """
    )


def downgrade() -> None:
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
