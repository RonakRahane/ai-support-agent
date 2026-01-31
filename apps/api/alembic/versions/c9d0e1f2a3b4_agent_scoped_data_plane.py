"""Makes agent_id NOT NULL on agent-scoped tables, assigning unscoped rows to the owner's first agent.

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-08-16
"""

import logging

from alembic import op


revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")

SCOPED_TABLES = [
    "documents",
    "conversations",
    "unanswered_queries",
    "interaction_metrics",
    "usage_logs",
    "policies",
    "tool_calls",
    "usage_counters",
    "agent_runs",
]

REDUNDANT_INDEXES = {
    "conversations": "ix_conversations_agent_id",
    "documents": "ix_documents_agent_id",
    "interaction_metrics": "ix_interaction_metrics_agent_id",
    "tool_calls": "ix_tool_calls_agent_id",
    "unanswered_queries": "ix_unanswered_queries_agent_id",
    "usage_logs": "ix_usage_logs_agent_id",
}

COMPOSITE_INDEXES = {
    "conversations": ("ix_conversations_agent_created", "agent_id, created_at DESC"),
    "documents": ("ix_documents_agent_created", "agent_id, created_at DESC"),
    "interaction_metrics": ("ix_metrics_agent_created", "agent_id, created_at DESC"),
    "tool_calls": ("ix_tool_calls_agent_created", "agent_id, created_at DESC"),
    "unanswered_queries": ("ix_unanswered_agent_created", "agent_id, created_at DESC"),
    "usage_logs": ("ix_usage_logs_agent_created", "agent_id, created_at DESC"),
}


def upgrade() -> None:
    connection = op.get_bind()

    for table in SCOPED_TABLES:
        orphans = connection.exec_driver_sql(
            f"""
            SELECT count(*) FROM {table} x
            WHERE x.agent_id IS NULL
              AND NOT EXISTS (SELECT 1 FROM agents a WHERE a.user_id = x.user_id)
            """
        ).scalar()
        if orphans:
            raise RuntimeError(
                f"{table}: {orphans} row(s) have no agent and their owner has none "
                "either, so there is nothing to assign them to. Create an agent for "
                "those users, or delete the rows, then re-run."
            )

        assigned = connection.exec_driver_sql(
            f"""
            UPDATE {table} x
            SET agent_id = (
                SELECT a.id FROM agents a
                WHERE a.user_id = x.user_id
                ORDER BY a.created_at, a.id
                LIMIT 1
            )
            WHERE x.agent_id IS NULL
            """
        ).rowcount
        if assigned:
            logger.warning(
                "Assigned %d unscoped row(s) in %s to their owner's earliest agent.",
                assigned, table,
            )

        op.execute(f"ALTER TABLE {table} ALTER COLUMN agent_id SET NOT NULL")

    for table, (name, columns) in COMPOSITE_INDEXES.items():
        op.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})")

    for table, name in REDUNDANT_INDEXES.items():
        op.execute(f"DROP INDEX IF EXISTS {name}")


def downgrade() -> None:
    for table, name in REDUNDANT_INDEXES.items():
        op.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table} (agent_id)")

    for table, (name, _) in COMPOSITE_INDEXES.items():
        op.execute(f"DROP INDEX IF EXISTS {name}")

    for table in SCOPED_TABLES:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN agent_id DROP NOT NULL")
