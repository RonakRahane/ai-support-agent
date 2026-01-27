"""Adds the nine missing user_id foreign keys, deleting orphaned rows first.

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-08-16
"""

import logging

from alembic import op


revision = "a7b8c9d0e1f2"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")

USER_FK_TABLES = [
    "conversations",
    "documents",
    "interaction_metrics",
    "policies",
    "shopify_connections",
    "tool_calls",
    "unanswered_queries",
    "usage_counters",
    "usage_logs",
]


def _constraint(table: str) -> str:
    return f"fk_{table}_user_id"


def upgrade() -> None:
    connection = op.get_bind()

    op.drop_constraint("messages_conversation_id_fkey", "messages", type_="foreignkey")
    op.create_foreign_key(
        "fk_messages_conversation_id",
        "messages",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )

    for table in USER_FK_TABLES:
        orphans = connection.exec_driver_sql(
            f"SELECT count(*) FROM {table} t "
            f"LEFT JOIN users u ON u.id = t.user_id WHERE u.id IS NULL"
        ).scalar()

        if orphans:
            logger.warning(
                "Deleting %d orphaned row(s) from %s before adding the foreign key.",
                orphans,
                table,
            )
            connection.exec_driver_sql(
                f"DELETE FROM {table} t "
                f"WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = t.user_id)"
            )

        op.create_foreign_key(
            _constraint(table),
            table,
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    for table in USER_FK_TABLES:
        op.drop_constraint(_constraint(table), table, type_="foreignkey")

    op.drop_constraint("fk_messages_conversation_id", "messages", type_="foreignkey")
    op.create_foreign_key(
        "messages_conversation_id_fkey",
        "messages",
        "conversations",
        ["conversation_id"],
        ["id"],
    )
