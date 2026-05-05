"""Re-prices plans and top-up packs in credits.

Revision ID: 7182930a4b5c
Revises: 5f6071829304
Create Date: 2026-10-12
"""

from alembic import op

revision = "7182930a4b5c"
down_revision = "5f6071829304"
branch_labels = None
depends_on = None

# Only rows still at the old defaults change, so a price an admin set by hand is kept.
TIERS = (
    ("free", 0, 30, 0, 75),
    ("starter", 29, 400, 9, 600),
    ("growth", 49, 800, 29, 2000),
    ("pro", 99, 1500, 49, 3400),
)
PACKS = (
    ("topup-250", 250, "250 messages", 1000, "1,000 credits"),
    ("topup-1000", 1000, "1,000 messages", 3400, "3,400 credits"),
    ("topup-3000", 3000, "3,000 messages", 9000, "9,000 credits"),
)


def upgrade() -> None:
    for slug, old_price, old_credits, price, credits in TIERS:
        op.execute(
            f"UPDATE plans SET price_usd_month = {price}, max_conversations_month = {credits} "
            f"WHERE slug = '{slug}' AND kind = 'plan' "
            f"AND price_usd_month = {old_price} AND max_conversations_month = {old_credits}"
        )
    for slug, old_credits, old_name, credits, name in PACKS:
        op.execute(
            f"UPDATE plans SET credits = {credits}, name = '{name}' "
            f"WHERE slug = '{slug}' AND kind = 'topup' AND credits = {old_credits} AND name = '{old_name}'"
        )


def downgrade() -> None:
    for slug, old_price, old_credits, price, credits in TIERS:
        op.execute(
            f"UPDATE plans SET price_usd_month = {old_price}, max_conversations_month = {old_credits} "
            f"WHERE slug = '{slug}' AND kind = 'plan' "
            f"AND price_usd_month = {price} AND max_conversations_month = {credits}"
        )
    for slug, old_credits, old_name, credits, name in PACKS:
        op.execute(
            f"UPDATE plans SET credits = {old_credits}, name = '{old_name}' "
            f"WHERE slug = '{slug}' AND kind = 'topup' AND credits = {credits} AND name = '{name}'"
        )
