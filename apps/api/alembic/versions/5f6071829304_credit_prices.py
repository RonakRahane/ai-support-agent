"""Adds the credit_prices table with prices per crawled page and per indexed chunk.

Revision ID: 5f6071829304
Revises: 4e5f60718293
Create Date: 2026-10-12
"""

import sqlalchemy as sa
from alembic import op

revision = "5f6071829304"
down_revision = "4e5f60718293"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fractional on purpose: a chunk costs part of a credit, and a source's total is rounded up once.
    op.create_table(
        "credit_prices",
        sa.Column("operation", sa.String(length=40), primary_key=True),
        sa.Column("credits", sa.Numeric(10, 4), nullable=False),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("credits >= 0", name="chk_credit_prices_non_negative"),
    )
    op.execute(
        "CREATE TRIGGER trg_credit_prices_updated_at BEFORE UPDATE ON credit_prices "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "INSERT INTO credit_prices (operation, credits) VALUES ('crawl_page', 1), ('embedding_chunk', 0.02)"
    )


def downgrade() -> None:
    op.drop_table("credit_prices")
