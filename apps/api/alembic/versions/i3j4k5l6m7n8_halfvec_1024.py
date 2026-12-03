"""Converts document and QA embeddings from vector(1024) to halfvec(1024).

Revision ID: i3j4k5l6m7n8
Revises: h2i3j4k5l6m7
Create Date: 2026-12-02
"""

from __future__ import annotations

from alembic import op

revision = "i3j4k5l6m7n8"
down_revision = "h2i3j4k5l6m7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_embedding_hnsw")
    op.execute(
        "ALTER TABLE documents "
        "ALTER COLUMN embedding TYPE halfvec(1024) "
        "USING embedding::halfvec(1024)"
    )
    op.execute(
        "ALTER TABLE qa_pairs "
        "ALTER COLUMN question_embedding TYPE halfvec(1024) "
        "USING question_embedding::halfvec(1024)"
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_documents_embedding_hnsw
        ON documents USING hnsw (embedding halfvec_cosine_ops)
        WITH (m = 16, ef_construction = 200)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_embedding_hnsw")
    op.execute(
        "ALTER TABLE documents "
        "ALTER COLUMN embedding TYPE vector(1024) "
        "USING embedding::vector(1024)"
    )
    op.execute(
        "ALTER TABLE qa_pairs "
        "ALTER COLUMN question_embedding TYPE vector(1024) "
        "USING question_embedding::vector(1024)"
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_documents_embedding_hnsw
        ON documents USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 200)
        """
    )

