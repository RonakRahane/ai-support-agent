"""Adds the evaluating status and its start time to prompt candidates.

Revision ID: b7e3c9a1d5f4
Revises: d3e4f5a6b7c8
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "b7e3c9a1d5f4"
down_revision = "d3e4f5a6b7c8"
branch_labels = None
depends_on = None

_OLD = (
    "status IN ('proposed','evaluated','awaiting_human','promoted','rejected',"
    "'rolled_back')"
)
_NEW = (
    "status IN ('proposed','evaluating','evaluated','awaiting_human','promoted',"
    "'rejected','rolled_back')"
)


def upgrade() -> None:
    op.add_column(
        "prompt_candidates",
        sa.Column("evaluation_started_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.drop_constraint("chk_prompt_candidates_status", "prompt_candidates", type_="check")
    op.create_check_constraint("chk_prompt_candidates_status", "prompt_candidates", _NEW)
    op.create_check_constraint(
        "chk_prompt_candidates_evaluating_has_start",
        "prompt_candidates",
        "status <> 'evaluating' OR evaluation_started_at IS NOT NULL",
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE prompt_candidates
           SET status = CASE
                   WHEN evaluated_at IS NULL THEN 'proposed'
                   WHEN regression_passed IS TRUE THEN 'awaiting_human'
                   ELSE 'evaluated'
               END
         WHERE status = 'evaluating'
        """
    )
    op.drop_constraint(
        "chk_prompt_candidates_evaluating_has_start", "prompt_candidates", type_="check"
    )
    op.drop_constraint("chk_prompt_candidates_status", "prompt_candidates", type_="check")
    op.create_check_constraint("chk_prompt_candidates_status", "prompt_candidates", _OLD)
    op.drop_column("prompt_candidates", "evaluation_started_at")
