"""Adds an embedding resume cursor and embedding cost to knowledge sources.

Revision ID: e2f3a4b5c6d7
Revises: d6e7f8a9b0c1
Create Date: 2026-08-22
"""

from alembic import op
import sqlalchemy as sa


revision = "e2f3a4b5c6d7"
down_revision = "d6e7f8a9b0c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_sources",
        sa.Column("embed_cursor", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "knowledge_sources",
        sa.Column("embed_plan", sa.String(64), nullable=True),
    )
    op.add_column(
        "knowledge_sources",
        sa.Column("embedded_tokens", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "knowledge_sources",
        sa.Column("embedding_cost_usd", sa.Float(), nullable=False, server_default="0"),
    )

    op.execute(
        "COMMENT ON COLUMN knowledge_sources.embed_cursor IS "
        "'Chunks embedded so far in the run identified by embed_plan. Zero when "
        "nothing is in flight.'"
    )
    op.execute(
        "COMMENT ON COLUMN knowledge_sources.embed_plan IS "
        "'Fingerprint of the chunk set embed_cursor counts, and after a "
        "successful run the fingerprint the live chunks were built from. A "
        "cursor whose plan does not match the current chunking is discarded.'"
    )
    op.execute(
        "COMMENT ON COLUMN knowledge_sources.embedding_cost_usd IS "
        "'Estimated cumulative USD spent embedding this source, counting only "
        "text sent to the provider. Estimated because the embedding client "
        "returns vectors, not billed units.'"
    )

    op.create_check_constraint(
        "chk_knowledge_sources_embed_cursor", "knowledge_sources", "embed_cursor >= 0"
    )
    op.create_check_constraint(
        "chk_knowledge_sources_embedding_cost",
        "knowledge_sources",
        "embedded_tokens >= 0 AND embedding_cost_usd >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "chk_knowledge_sources_embedding_cost", "knowledge_sources", type_="check"
    )
    op.drop_constraint(
        "chk_knowledge_sources_embed_cursor", "knowledge_sources", type_="check"
    )
    op.drop_column("knowledge_sources", "embedding_cost_usd")
    op.drop_column("knowledge_sources", "embedded_tokens")
    op.drop_column("knowledge_sources", "embed_plan")
    op.drop_column("knowledge_sources", "embed_cursor")
