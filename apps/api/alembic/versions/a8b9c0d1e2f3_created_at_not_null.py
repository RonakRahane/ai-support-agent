"""Makes created_at and both status columns NOT NULL with defaults, backfilling empty rows.

Revision ID: a8b9c0d1e2f3
Revises: f4a5b6c7d8e9
Create Date: 2026-09-08
"""

from alembic import op
import sqlalchemy as sa

revision = "a8b9c0d1e2f3"
down_revision = "f4a5b6c7d8e9"
branch_labels = None
depends_on = None

FROM_UPDATED = ("agents",)

PIN_ONLY = (
    "billing_customers", "billing_events", "billing_subscriptions", "conversations",
    "decision_traces", "interaction_metrics", "llm_models", "messages", "plans",
    "policies", "shopify_webhook_events", "support_thread_events", "tool_calls",
    "unanswered_queries", "usage_logs",
)


def upgrade() -> None:
    bind = op.get_bind()

    for table in FROM_UPDATED:
        bind.execute(sa.text(
            f"UPDATE {table} SET created_at = COALESCE(updated_at, now()) "
            f"WHERE created_at IS NULL"
        ))

    bind.execute(sa.text("""
        UPDATE documents d SET created_at = COALESCE(
            (SELECT ks.created_at FROM knowledge_sources ks WHERE ks.id = d.parent_doc_id),
            now()
        ) WHERE d.created_at IS NULL
    """))

    bind.execute(sa.text("UPDATE users SET created_at = now() WHERE created_at IS NULL"))

    for table in (*FROM_UPDATED, "documents", "users", *PIN_ONLY):
        bind.execute(sa.text(
            f"UPDATE {table} SET created_at = now() WHERE created_at IS NULL"
        ))
        op.alter_column(
            table, "created_at",
            existing_type=sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        )

    bind.execute(sa.text("UPDATE conversations SET status = 'active' WHERE status IS NULL"))
    op.alter_column(
        "conversations", "status",
        existing_type=sa.String(32), nullable=False, server_default="active",
    )
    bind.execute(sa.text("UPDATE escalations SET status = 'pending' WHERE status IS NULL"))
    op.alter_column(
        "escalations", "status",
        existing_type=sa.String(32), nullable=False, server_default="pending",
    )


def downgrade() -> None:
    for table in (*FROM_UPDATED, "documents", "users", *PIN_ONLY):
        op.alter_column(
            table, "created_at",
            existing_type=sa.TIMESTAMP(timezone=True), nullable=True,
        )
    op.alter_column("conversations", "status", existing_type=sa.String(32), nullable=True)
    op.alter_column("escalations", "status", existing_type=sa.String(32), nullable=True)
