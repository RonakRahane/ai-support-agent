"""Adds verification to runs to store the safety buffer's decision.

Revision ID: f3a4b5c6d7e8
Revises: a4b5c6d7e8f9
Create Date: 2026-08-22
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "f3a4b5c6d7e8"
down_revision = "a4b5c6d7e8f9"
branch_labels = None
depends_on = None

CONTRACT = (
    "{approved: bool, failure_reason: text|null, failure_reasons: [text], "
    "checks: [{check, passed, reason, details}], rejection_reasons: [text], "
    "rejected_draft: text|null (never shown to a customer), redacted: bool, "
    "citation_resolution: {...}, cross_tenant_citation_attempts: int, "
    "security_events: [...], stages: {s5_citations, s6_faithfulness, "
    "s7_conflict}} — NULL means the safety buffer did not run."
)


def upgrade() -> None:
    op.add_column(
        "agent_runs",
        sa.Column("verification", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.execute(f"COMMENT ON COLUMN agent_runs.verification IS '{CONTRACT}'")

    op.execute(
        """
        CREATE INDEX ix_agent_runs_verification_blocked
        ON agent_runs ((verification->>'approved'), (verification->>'failure_reason'))
        WHERE verification IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_agent_runs_verification_blocked")
    op.drop_column("agent_runs", "verification")
