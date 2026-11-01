"""Add reasoning_effort to llm_models for per-model thinking level control.

Revision ID: h2i3j4k5l6m7
Revises: b8d4f2a6c1e9
Create Date: 2026-10-30

"""
from alembic import op
import sqlalchemy as sa

revision = "h2i3j4k5l6m7"
down_revision = "b8d4f2a6c1e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NULL = fall back to the server's LLM_REASONING_EFFORT env default.
    # A non-empty string (e.g. "none", "low", "medium", "high", "xhigh", "max",
    # or any provider-specific token) is sent verbatim to OpenRouter.
    op.add_column(
        "llm_models",
        sa.Column("reasoning_effort", sa.String(50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("llm_models", "reasoning_effort")
