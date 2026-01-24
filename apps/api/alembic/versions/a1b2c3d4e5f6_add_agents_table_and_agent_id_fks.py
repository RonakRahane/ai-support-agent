"""Adds the agents table and agent_id foreign keys.

Revision ID: a1b2c3d4e5f6
Revises: 9c1f4b7ad210
Create Date: 2026-07-29
"""

from alembic import op
import sqlalchemy as sa

revision = 'a1b2c3d4e5f6'
down_revision = '9c1f4b7ad210'
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("conversations"):
        return

    op.create_table(
        'agents',
        sa.Column('id', sa.String(length=100), nullable=False),
        sa.Column('user_id', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('system_prompt', sa.Text(), nullable=True),
        sa.Column('model', sa.String(length=100), server_default='gpt-4o', nullable=True),
        sa.Column('avatar', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=True),
        sa.Column('config', sa.dialects.postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_agents_user_id'), 'agents', ['user_id'], unique=False)

    tables = ['conversations', 'documents', 'interaction_metrics', 'usage_logs', 'unanswered_queries']
    for tbl in tables:
        op.add_column(tbl, sa.Column('agent_id', sa.String(length=100), nullable=True))
        op.create_foreign_key(f'fk_{tbl}_agent_id', tbl, 'agents', ['agent_id'], ['id'], ondelete='CASCADE')
        op.create_index(op.f(f'ix_{tbl}_agent_id'), tbl, ['agent_id'], unique=False)


def downgrade():
    tables = ['conversations', 'documents', 'interaction_metrics', 'usage_logs', 'unanswered_queries']
    for tbl in tables:
        op.drop_index(op.f(f'ix_{tbl}_agent_id'), table_name=tbl)
        op.drop_constraint(f'fk_{tbl}_agent_id', tbl, type_='foreignkey')
        op.drop_column(tbl, 'agent_id')

    op.drop_index(op.f('ix_agents_user_id'), table_name='agents')
    op.drop_table('agents')
