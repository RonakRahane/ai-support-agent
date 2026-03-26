"""Retires the withdrawn models and moves every agent off them.

Revision ID: c1a2b3c4d5e6
Revises: f1a2b3c4d5e6
Create Date: 2026-09-07
"""

from alembic import op
import sqlalchemy as sa

revision = "c1a2b3c4d5e6"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


WITHDRAWN = (
    "nvidia/nemotron-ultra-253b:free",
    "google/gemma-3n-e2b-it:free",
    "deepseek/deepseek-r1-0528:free",
    "moonshotai/kimi-k2:free",
    "qwen/qwen3-coder:free",
)
REPLACEMENT = "google/gemini-2.5-flash"


def upgrade() -> None:
    bind = op.get_bind()
    ids = sa.bindparam("ids", expanding=True)

    present = bind.execute(
        sa.text("SELECT count(*) FROM llm_models WHERE model_id = :m"),
        {"m": REPLACEMENT},
    ).scalar() or 0
    if not present:
        return

    bind.execute(
        sa.text(
            "UPDATE llm_models SET is_enabled = false, is_default = false, "
            "updated_at = now() WHERE model_id IN :ids"
        ).bindparams(ids),
        {"ids": list(WITHDRAWN)},
    )
    bind.execute(
        sa.text("UPDATE llm_models SET is_default = false WHERE is_default = true")
    )
    bind.execute(
        sa.text(
            "UPDATE llm_models SET is_enabled = true, is_default = true, "
            "updated_at = now() WHERE model_id = :m"
        ),
        {"m": REPLACEMENT},
    )
    bind.execute(
        sa.text("UPDATE agents SET model = :m WHERE model IN :ids").bindparams(ids),
        {"m": REPLACEMENT, "ids": list(WITHDRAWN)},
    )


def downgrade() -> None:
    bind = op.get_bind()
    ids = sa.bindparam("ids", expanding=True)
    bind.execute(
        sa.text("UPDATE llm_models SET is_enabled = true WHERE model_id IN :ids")
        .bindparams(ids),
        {"ids": list(WITHDRAWN)},
    )
    bind.execute(sa.text("UPDATE llm_models SET is_default = false WHERE is_default = true"))
    bind.execute(
        sa.text("UPDATE llm_models SET is_default = true WHERE model_id = :m"),
        {"m": "google/gemma-3n-e2b-it:free"},
    )
