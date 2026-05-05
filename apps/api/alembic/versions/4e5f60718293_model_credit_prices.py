"""Adds a tier and credit price to each model, and the model and credit cost to each run.

Revision ID: 4e5f60718293
Revises: 3d4e5f607182
Create Date: 2026-10-12
"""

import sqlalchemy as sa
from alembic import op

revision = "4e5f60718293"
down_revision = "3d4e5f607182"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Defaults so an insert without these columns gets a basic model at the basic price, not a refusal.
    op.add_column(
        "llm_models", sa.Column("tier", sa.String(length=10), nullable=False, server_default="basic"),
    )
    op.add_column(
        "llm_models",
        sa.Column("credits_per_message", sa.Integer(), nullable=False, server_default="2"),
    )
    op.create_check_constraint("chk_llm_models_tier", "llm_models", "tier IN ('basic', 'pro')")
    op.create_check_constraint(
        "chk_llm_models_credits_per_message_non_negative", "llm_models", "credits_per_message >= 0",
    )

    # Stamped at run start so a later model switch or reprice never changes a past answer's cost.
    op.add_column("agent_runs", sa.Column("model", sa.String(length=255), nullable=True))
    op.add_column("agent_runs", sa.Column("credit_cost", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "chk_agent_runs_credit_cost_non_negative", "agent_runs", "credit_cost IS NULL OR credit_cost >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("chk_agent_runs_credit_cost_non_negative", "agent_runs", type_="check")
    op.drop_column("agent_runs", "credit_cost")
    op.drop_column("agent_runs", "model")
    op.drop_constraint("chk_llm_models_credits_per_message_non_negative", "llm_models", type_="check")
    op.drop_constraint("chk_llm_models_tier", "llm_models", type_="check")
    op.drop_column("llm_models", "credits_per_message")
    op.drop_column("llm_models", "tier")
