"""Syncs plan tiers to $19 / $29 / $59 with updated limits and powered_by_badge.

Revision ID: j4k5l6m7n8o9
Revises: i3j4k5l6m7n8
Create Date: 2026-12-03
"""

from __future__ import annotations

from alembic import op

revision = "j4k5l6m7n8o9"
down_revision = "i3j4k5l6m7n8"
branch_labels = None
depends_on = None

NEW_TIERS = (
    ("starter", 19, 1500, 100, 1, 15, True),
    ("growth", 29, 2500, 200, 3, 25, True),
    ("pro", 59, 5000, 500, 5, 50, False),
)

OLD_TIERS = (
    ("starter", 9, 600, 50, 1, 10, False),
    ("growth", 29, 2000, 150, 2, 30, False),
    ("pro", 49, 3400, 500, 5, 50, False),
)


def upgrade() -> None:
    for slug, price, credits, crawl, agents, storage_mb, badge in NEW_TIERS:
        op.execute(
            f"UPDATE plans SET "
            f"price_usd_month = {price}, "
            f"max_conversations_month = {credits}, "
            f"max_crawl_pages = {crawl}, "
            f"max_agents = {agents}, "
            f"max_storage_mb = {storage_mb}, "
            f"powered_by_badge = {'true' if badge else 'false'} "
            f"WHERE slug = '{slug}' AND kind = 'plan'"
        )


def downgrade() -> None:
    for slug, price, credits, crawl, agents, storage_mb, badge in OLD_TIERS:
        op.execute(
            f"UPDATE plans SET "
            f"price_usd_month = {price}, "
            f"max_conversations_month = {credits}, "
            f"max_crawl_pages = {crawl}, "
            f"max_agents = {agents}, "
            f"max_storage_mb = {storage_mb}, "
            f"powered_by_badge = {'true' if badge else 'false'} "
            f"WHERE slug = '{slug}' AND kind = 'plan'"
        )

