"""Adds per-agent temperature and escalation threshold columns."""

from alembic import op
import sqlalchemy as sa

revision = "a2b3c4d5e6f7"
down_revision = "f0a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("temperature", sa.Float(), nullable=True))
    op.add_column(
        "agents", sa.Column("escalation_threshold", sa.Float(), nullable=True)
    )
    op.create_check_constraint(
        "chk_agents_temperature_range",
        "agents",
        "temperature IS NULL OR (temperature >= 0 AND temperature <= 1)",
    )
    op.create_check_constraint(
        "chk_agents_escalation_threshold_range",
        "agents",
        "escalation_threshold IS NULL "
        "OR (escalation_threshold >= 0.20 AND escalation_threshold <= 0.90)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "chk_agents_escalation_threshold_range", "agents", type_="check"
    )
    op.drop_constraint("chk_agents_temperature_range", "agents", type_="check")
    op.drop_column("agents", "escalation_threshold")
    op.drop_column("agents", "temperature")
