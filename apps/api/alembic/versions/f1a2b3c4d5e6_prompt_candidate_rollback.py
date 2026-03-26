"""Adds the rolled_back status and its columns to prompt candidates.

Revision ID: f1a2b3c4d5e6
Revises: e0f1a2b3c4d5
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "e0f1a2b3c4d5"
branch_labels = None
depends_on = None

_OLD = "status IN ('proposed','evaluated','awaiting_human','promoted','rejected')"
_NEW = (
    "status IN ('proposed','evaluated','awaiting_human','promoted','rejected',"
    "'rolled_back')"
)


def upgrade() -> None:
    op.add_column(
        "prompt_candidates",
        sa.Column("rolled_back_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.add_column(
        "prompt_candidates",
        sa.Column("rolled_back_by", sa.String(length=100), nullable=True),
    )

    op.drop_constraint("chk_prompt_candidates_status", "prompt_candidates", type_="check")
    op.create_check_constraint("chk_prompt_candidates_status", "prompt_candidates", _NEW)

    op.create_check_constraint(
        "chk_prompt_candidates_rollback_has_promotion",
        "prompt_candidates",
        "status <> 'rolled_back' OR (promoted_at IS NOT NULL "
        "AND rolled_back_at IS NOT NULL AND rolled_back_by IS NOT NULL)",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE prompt_candidates SET status = 'rejected' WHERE status = 'rolled_back'"
    )
    op.drop_constraint(
        "chk_prompt_candidates_rollback_has_promotion", "prompt_candidates", type_="check"
    )
    op.drop_constraint("chk_prompt_candidates_status", "prompt_candidates", type_="check")
    op.create_check_constraint("chk_prompt_candidates_status", "prompt_candidates", _OLD)
    op.drop_column("prompt_candidates", "rolled_back_by")
    op.drop_column("prompt_candidates", "rolled_back_at")
