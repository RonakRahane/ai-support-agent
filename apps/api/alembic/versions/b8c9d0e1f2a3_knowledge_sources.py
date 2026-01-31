"""Adds the knowledge_sources table as the parent row of document chunks.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-08-16
"""

import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")

LEGACY_TYPE_MAP = {"manual": "text"}


def upgrade() -> None:
    op.create_table(
        "knowledge_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.String(length=100), nullable=False),
        sa.Column("agent_id", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("original_uri", sa.String(length=2000), nullable=True),
        sa.Column("checksum", sa.String(length=64), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="UPLOADED"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "status IN ('UPLOADED','VALIDATING','EXTRACTING','EXTRACTED',"
            "'CHUNKING','EMBEDDING','INDEXING','READY','FAILED')",
            name="chk_knowledge_sources_status",
        ),
        sa.CheckConstraint(
            "source_type IN ('pdf','text','url','qa')",
            name="chk_knowledge_sources_type",
        ),
        sa.CheckConstraint(
            "status <> 'FAILED' OR failure_reason IS NOT NULL",
            name="chk_knowledge_sources_failure_has_reason",
        ),
        sa.CheckConstraint("chunk_count >= 0", name="chk_knowledge_sources_chunk_count"),
    )
    op.create_index(
        "ix_knowledge_sources_agent_created", "knowledge_sources", ["agent_id", "created_at"]
    )
    op.create_index(
        "ix_knowledge_sources_user_status", "knowledge_sources", ["user_id", "status"]
    )

    _backfill()

    op.create_foreign_key(
        "fk_documents_parent_doc_id",
        "documents",
        "knowledge_sources",
        ["parent_doc_id"],
        ["id"],
        ondelete="CASCADE",
    )


def _backfill() -> None:
    connection = op.get_bind()

    for legacy, replacement in LEGACY_TYPE_MAP.items():
        moved = connection.exec_driver_sql(
            f"UPDATE documents SET source_type = '{replacement}' "
            f"WHERE source_type = '{legacy}'"
        ).rowcount
        if moved:
            logger.warning(
                "Rewrote %d chunk(s) with legacy source_type '%s' to '%s'.",
                moved, legacy, replacement,
            )

    adopted = connection.exec_driver_sql(
        "UPDATE documents SET parent_doc_id = gen_random_uuid() "
        "WHERE parent_doc_id IS NULL"
    ).rowcount
    if adopted:
        logger.warning(
            "Adopted %d parentless chunk(s); they were invisible to their owner.", adopted
        )

    connection.exec_driver_sql(
        """
        INSERT INTO knowledge_sources (
            id, user_id, agent_id, title, source_type,
            original_uri, chunk_count, status,
            created_at, updated_at, indexed_at
        )
        SELECT
            d.parent_doc_id,
            d.user_id,
            COALESCE(
                max(d.agent_id),
                (SELECT a.id FROM agents a
                  WHERE a.user_id = d.user_id
                  ORDER BY a.created_at
                  LIMIT 1)
            ),
            COALESCE(max(d.title), 'Untitled source'),
            max(d.source_type),
            max(d.source_url),
            count(*),
            'READY',
            min(d.created_at),
            min(d.created_at),
            min(d.created_at)
        FROM documents d
        WHERE d.parent_doc_id IS NOT NULL
        GROUP BY d.parent_doc_id, d.user_id
        """
    )

    stranded = connection.exec_driver_sql(
        """
        SELECT count(DISTINCT d.parent_doc_id)
        FROM documents d
        LEFT JOIN knowledge_sources s ON s.id = d.parent_doc_id
        WHERE d.parent_doc_id IS NOT NULL AND s.id IS NULL
        """
    ).scalar()
    if stranded:
        raise RuntimeError(
            f"{stranded} document group(s) could not be given a knowledge_source — "
            "their owner has no agent. Create one, or delete the chunks, then re-run."
        )


def downgrade() -> None:
    op.drop_constraint("fk_documents_parent_doc_id", "documents", type_="foreignkey")
    op.drop_index("ix_knowledge_sources_user_status", table_name="knowledge_sources")
    op.drop_index("ix_knowledge_sources_agent_created", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
