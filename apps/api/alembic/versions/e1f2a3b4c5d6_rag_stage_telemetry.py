"""Adds rag_stages to runs for per-stage retrieval telemetry.

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-08-16
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "e1f2a3b4c5d6"
down_revision = "d0e1f2a3b4c5"
branch_labels = None
depends_on = None

CONTRACT = (
    "{s1_hybrid_search, s2_relevance_gate, s3_rerank, s4_compression, "
    "s5_citations, s6_faithfulness, s7_conflict, search_count} — each stage "
    "{fired: bool, ...stage-specific numbers}. NULL = no KB search this run."
)


def upgrade() -> None:
    op.add_column(
        "agent_runs",
        sa.Column("rag_stages", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.execute(f"COMMENT ON COLUMN agent_runs.rag_stages IS '{CONTRACT}'")

    op.execute(
        """
        CREATE INDEX ix_agent_runs_rag_stages
        ON agent_runs USING gin (rag_stages)
        WHERE rag_stages IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_agent_runs_rag_stages")
    op.drop_column("agent_runs", "rag_stages")
