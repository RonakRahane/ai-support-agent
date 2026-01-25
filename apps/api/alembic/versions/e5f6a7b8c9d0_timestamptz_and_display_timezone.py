"""Converts timestamps to TIMESTAMPTZ and adds an account display timezone.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-08-16
"""

from alembic import op
import sqlalchemy as sa


revision = "e5f6a7b8c9d0"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None


TIMESTAMP_COLUMNS = [
    ("agents", "created_at"),
    ("agents", "updated_at"),
    ("billing_customers", "created_at"),
    ("billing_customers", "updated_at"),
    ("billing_events", "created_at"),
    ("billing_events", "processed_at"),
    ("billing_subscriptions", "created_at"),
    ("billing_subscriptions", "current_period_end"),
    ("billing_subscriptions", "current_period_start"),
    ("billing_subscriptions", "updated_at"),
    ("conversations", "created_at"),
    ("conversations", "last_activity"),
    ("decision_traces", "created_at"),
    ("documents", "created_at"),
    ("escalations", "created_at"),
    ("escalations", "resolved_at"),
    ("interaction_metrics", "created_at"),
    ("llm_models", "created_at"),
    ("llm_models", "updated_at"),
    ("messages", "created_at"),
    ("plans", "created_at"),
    ("policies", "created_at"),
    ("shopify_connections", "installed_at"),
    ("shopify_connections", "last_verified_at"),
    ("shopify_connections", "updated_at"),
    ("shopify_webhook_events", "created_at"),
    ("shopify_webhook_events", "processed_at"),
    ("tool_calls", "created_at"),
    ("unanswered_queries", "created_at"),
    ("usage_counters", "updated_at"),
    ("usage_logs", "created_at"),
    ("users", "created_at"),
]


def upgrade() -> None:
    for table, column in TIMESTAMP_COLUMNS:
        op.execute(
            f'ALTER TABLE {table} '
            f'ALTER COLUMN {column} TYPE timestamptz '
            f'USING {column} AT TIME ZONE \'UTC\''
        )

    op.add_column(
        "users",
        sa.Column(
            "display_timezone",
            sa.String(length=64),
            nullable=False,
            server_default="UTC",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "display_timezone")

    for table, column in TIMESTAMP_COLUMNS:
        op.execute(
            f'ALTER TABLE {table} '
            f'ALTER COLUMN {column} TYPE timestamp '
            f'USING {column} AT TIME ZONE \'UTC\''
        )
