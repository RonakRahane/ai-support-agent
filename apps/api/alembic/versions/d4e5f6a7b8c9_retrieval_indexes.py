"""Adds the retrieval indexes: HNSW for vectors and GIN for full-text.

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-08-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "d4e5f6a7b8c9"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute(
        """
        ALTER TABLE documents
        ADD COLUMN IF NOT EXISTS content_tsv tsvector
        GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_documents_content_tsv
        ON documents USING gin (content_tsv)
        """
    )

    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_documents_embedding_hnsw
        ON documents USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 200)
        """
    )

    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_documents_user_agent
        ON documents (user_id, agent_id)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_user_agent")
    op.execute("DROP INDEX IF EXISTS ix_documents_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS ix_documents_content_tsv")
    op.execute("ALTER TABLE documents DROP COLUMN IF EXISTS content_tsv")
