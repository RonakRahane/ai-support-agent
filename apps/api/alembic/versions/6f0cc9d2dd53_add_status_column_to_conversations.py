"""Adds status and summary columns to conversations.

Revision ID: 6f0cc9d2dd53
Revises: 0e8a6a1e975c
Create Date: 2026-07-06 16:20:48.373801
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '6f0cc9d2dd53'
down_revision: Union[str, Sequence[str], None] = '0e8a6a1e975c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("conversations"):
        return

    op.add_column('conversations', sa.Column('status', sa.String(length=50), nullable=True))
    op.add_column('conversations', sa.Column('summary', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('conversations', 'summary')
    op.drop_column('conversations', 'status')
