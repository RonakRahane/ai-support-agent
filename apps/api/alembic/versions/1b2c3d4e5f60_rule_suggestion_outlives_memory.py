"""Drops the check that a rule suggestion must point at a memory entry.

Revision ID: 1b2c3d4e5f60
Revises: 0a9b8c7d6e5f
Create Date: 2026-09-30
"""

from alembic import op

revision = "1b2c3d4e5f60"
down_revision = "0a9b8c7d6e5f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_improvement_suggestions_rule_has_memory", "improvement_suggestions", type_="check")


def downgrade() -> None:
    op.execute(
        "ALTER TABLE improvement_suggestions ADD CONSTRAINT ck_improvement_suggestions_rule_has_memory "
        "CHECK (kind <> 'rule' OR memory_id IS NOT NULL OR status IN ('dismissed', 'rolled_back')) NOT VALID"
    )
