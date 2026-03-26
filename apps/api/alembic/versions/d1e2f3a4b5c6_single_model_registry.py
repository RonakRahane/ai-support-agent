"""Reduces the model registry to deepseek/deepseek-v4-flash-0731 and moves every agent onto it.

Revision ID: d1e2f3a4b5c6
Revises: c1a2b3c4d5e6
Create Date: 2026-09-07
"""

from alembic import op
import sqlalchemy as sa

revision = "d1e2f3a4b5c6"
down_revision = "c1a2b3c4d5e6"
branch_labels = None
depends_on = None

KEEP = "deepseek/deepseek-v4-flash-0731"


def upgrade() -> None:
    bind = op.get_bind()

    exists = bind.execute(
        sa.text("SELECT count(*) FROM llm_models WHERE model_id = :m"), {"m": KEEP}
    ).scalar() or 0
    if exists:
        bind.execute(
            sa.text(
                "UPDATE llm_models SET is_enabled = true, is_default = true, "
                "sort_order = 0, updated_at = now() WHERE model_id = :m"
            ),
            {"m": KEEP},
        )
    else:
        bind.execute(
            sa.text(
                "INSERT INTO llm_models (id, model_id, display_name, provider, "
                "description, input_cost_per_1m, output_cost_per_1m, is_enabled, "
                "is_default, sort_order, created_at, updated_at) VALUES "
                "(gen_random_uuid(), :m, :name, 'openrouter', :desc, 0.15, 0.60, "
                "true, true, 0, now(), now())"
            ),
            {
                "m": KEEP,
                "name": "DeepSeek V4 Flash",
                "desc": (
                    "The model this deployment is configured for. Answers with "
                    "tool calls, which is how every agent here works."
                ),
            },
        )

    bind.execute(sa.text("UPDATE agents SET model = :m WHERE model IS DISTINCT FROM :m"),
                 {"m": KEEP})
    bind.execute(sa.text("DELETE FROM llm_models WHERE model_id <> :m"), {"m": KEEP})


def downgrade() -> None:
    """No-op: the deleted models and each agent's previous model cannot be restored."""
