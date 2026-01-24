"""Adds the llm_models table for the model registry.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-08-01
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'b2c3d4e5f6a7'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("conversations"):
        return

    llm_models = op.create_table(
        'llm_models',
        sa.Column('id', UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('model_id', sa.String(length=255), nullable=False),
        sa.Column('display_name', sa.String(length=255), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('input_cost_per_1m', sa.Float(), server_default='0.0', nullable=True),
        sa.Column('output_cost_per_1m', sa.Float(), server_default='0.0', nullable=True),
        sa.Column('is_enabled', sa.Boolean(), server_default='true', nullable=True),
        sa.Column('is_default', sa.Boolean(), server_default='false', nullable=True),
        sa.Column('sort_order', sa.Integer(), server_default='0', nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('model_id', name='uq_llm_models_model_id'),
    )
    op.create_index(op.f('ix_llm_models_model_id'), 'llm_models', ['model_id'], unique=True)

    op.bulk_insert(llm_models, [
        {
            'model_id': 'google/gemma-3n-e2b-it:free',
            'display_name': 'Gemma 3N E2B (Free) — Fast',
            'provider': 'openrouter',
            'description': "Google's efficient instruction-tuned model. Free tier.",
            'input_cost_per_1m': 0.0,
            'output_cost_per_1m': 0.0,
            'is_enabled': True,
            'is_default': True,
            'sort_order': 0,
        },
        {
            'model_id': 'anthropic/claude-sonnet-4',
            'display_name': 'Claude Sonnet 4 — Premium',
            'provider': 'openrouter',
            'description': "Anthropic's latest premium reasoning model.",
            'input_cost_per_1m': 3.0,
            'output_cost_per_1m': 15.0,
            'is_enabled': True,
            'is_default': False,
            'sort_order': 1,
        },
        {
            'model_id': 'deepseek/deepseek-r1-0528:free',
            'display_name': 'DeepSeek R1 (Free) — Reasoning',
            'provider': 'openrouter',
            'description': 'DeepSeek reasoning model with strong math and code ability. Free tier.',
            'input_cost_per_1m': 0.0,
            'output_cost_per_1m': 0.0,
            'is_enabled': True,
            'is_default': False,
            'sort_order': 2,
        },
        {
            'model_id': 'google/gemini-2.5-flash',
            'display_name': 'Gemini 2.5 Flash — Balanced',
            'provider': 'openrouter',
            'description': "Google's balanced speed/quality model.",
            'input_cost_per_1m': 0.15,
            'output_cost_per_1m': 0.60,
            'is_enabled': True,
            'is_default': False,
            'sort_order': 3,
        },
        {
            'model_id': 'moonshotai/kimi-k2:free',
            'display_name': 'Kimi K2 (Free) — Multilingual',
            'provider': 'openrouter',
            'description': 'Moonshot multilingual assistant. Free tier.',
            'input_cost_per_1m': 0.0,
            'output_cost_per_1m': 0.0,
            'is_enabled': True,
            'is_default': False,
            'sort_order': 4,
        },
        {
            'model_id': 'nvidia/nemotron-ultra-253b:free',
            'display_name': 'Nemotron Ultra 253B (Free) — Large',
            'provider': 'openrouter',
            'description': "NVIDIA's large-scale reasoning model. Free tier.",
            'input_cost_per_1m': 0.0,
            'output_cost_per_1m': 0.0,
            'is_enabled': True,
            'is_default': False,
            'sort_order': 5,
        },
        {
            'model_id': 'qwen/qwen3-coder:free',
            'display_name': 'Qwen3 Coder (Free) — Code',
            'provider': 'openrouter',
            'description': "Alibaba's code-specialized model. Free tier.",
            'input_cost_per_1m': 0.0,
            'output_cost_per_1m': 0.0,
            'is_enabled': False,
            'is_default': False,
            'sort_order': 6,
        },
    ])


def downgrade():
    op.drop_index(op.f('ix_llm_models_model_id'), table_name='llm_models')
    op.drop_table('llm_models')
