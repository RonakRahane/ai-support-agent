"""Adds a source column to conversations and runs for the door a chat came through.

Revision ID: b7c8d9e0f1a2
Revises: a6b7c8d9e0f1
"""

from alembic import op
import sqlalchemy as sa

revision = "b7c8d9e0f1a2"
down_revision = "a6b7c8d9e0f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("source", sa.String(20), nullable=True))
    op.add_column("agent_runs", sa.Column("source", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("agent_runs", "source")
    op.drop_column("conversations", "source")
