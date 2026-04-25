"""Adds an origin column so the merchant's own team can write Q&A pairs.

Revision ID: 0a9b8c7d6e5f
Revises: 9d8e7f6a5b4c
Create Date: 2026-09-30
"""

from alembic import op
import sqlalchemy as sa

revision = "0a9b8c7d6e5f"
down_revision = "9d8e7f6a5b4c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "qa_pairs",
        sa.Column("origin", sa.String(20), nullable=False, server_default="document"),
    )
    op.create_check_constraint(
        "chk_qa_pairs_origin", "qa_pairs", "origin IN ('document', 'team')",
    )
    op.alter_column("qa_pairs", "source_id", existing_type=sa.dialects.postgresql.UUID(), nullable=True)
    op.create_check_constraint(
        "chk_qa_pairs_document_has_source", "qa_pairs",
        "origin <> 'document' OR source_id IS NOT NULL",
    )


def downgrade() -> None:
    op.execute("DELETE FROM qa_pairs WHERE origin = 'team'")
    op.drop_constraint("chk_qa_pairs_document_has_source", "qa_pairs", type_="check")
    op.alter_column("qa_pairs", "source_id", existing_type=sa.dialects.postgresql.UUID(), nullable=False)
    op.drop_constraint("chk_qa_pairs_origin", "qa_pairs", type_="check")
    op.drop_column("qa_pairs", "origin")
