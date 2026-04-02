"""Adds every plan limit and top-up packs to the plans table.

Revision ID: e2f3a4b5c6d8
Revises: d1f2a3b4c5d7
Create Date: 2026-09-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "e2f3a4b5c6d8"
down_revision = "d1f2a3b4c5d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("plans", sa.Column("kind", sa.String(length=10), nullable=False, server_default="plan"))
    op.add_column("plans", sa.Column("price_usd", sa.Float(), nullable=True))
    op.add_column("plans", sa.Column("credits", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("max_crawl_pages", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("max_agents", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("max_memory_entries", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("max_domains", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("self_improvement", sa.Boolean(), nullable=True))
    op.add_column("plans", sa.Column("powered_by_badge", sa.Boolean(), nullable=True))
    op.add_column("plans", sa.Column("sort_order", sa.Integer(), nullable=True))
    op.add_column("plans", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint("ck_plans_kind", "plans", "kind IN ('plan', 'topup')")

    op.execute(
        """
        UPDATE plans SET max_conversations_month = 30, max_documents = 10, max_stores = 0,
                         trace_retention_days = 7
         WHERE slug = 'free' AND max_conversations_month = 50 AND max_documents = 25
        """
    )
    op.execute(
        """
        UPDATE plans SET max_conversations_month = 400, max_documents = 100, max_stores = 1,
                         trace_retention_days = 30
         WHERE slug = 'starter' AND max_conversations_month = 1000 AND max_documents = 250
        """
    )
    op.execute(
        """
        UPDATE plans SET max_conversations_month = 1500, max_documents = 2000, max_stores = 5,
                         trace_retention_days = 90, price_usd_month = 99
         WHERE slug = 'pro' AND max_conversations_month = 10000 AND max_documents = 2000
        """
    )
    op.execute("UPDATE plans SET sort_order = CASE slug WHEN 'free' THEN 0 WHEN 'starter' THEN 1 WHEN 'growth' THEN 2 WHEN 'pro' THEN 3 END WHERE kind = 'plan' AND sort_order IS NULL")
    op.execute(
        """
        INSERT INTO plans (id, slug, name, kind, price_usd_month, max_conversations_month, max_documents,
                           max_stores, trace_retention_days, sort_order, is_active, created_at)
        SELECT gen_random_uuid(), 'growth', 'Growth', 'plan', 49, 800, 500, 2, 60, 2, true, now()
         WHERE NOT EXISTS (SELECT 1 FROM plans WHERE slug = 'growth')
        """
    )
    for slug, name, credits, price, order in (
        ("topup-250", "250 messages", 250, 15.0, 10),
        ("topup-1000", "1,000 messages", 1000, 49.0, 11),
        ("topup-3000", "3,000 messages", 3000, 129.0, 12),
    ):
        op.execute(
            f"""
            UPDATE plans SET kind = 'topup', credits = COALESCE(credits, {credits}),
                             price_usd = COALESCE(price_usd, {price}), sort_order = COALESCE(sort_order, {order})
             WHERE slug = '{slug}'
            """
        )
        op.execute(
            f"""
            INSERT INTO plans (id, slug, name, kind, price_usd_month, price_usd, credits,
                               max_conversations_month, max_documents, max_stores, trace_retention_days,
                               sort_order, is_active, created_at)
            SELECT gen_random_uuid(), '{slug}', '{name}', 'topup', 0, {price}, {credits}, 0, 0, 0, 0,
                   {order}, true, now()
             WHERE NOT EXISTS (SELECT 1 FROM plans WHERE slug = '{slug}')
            """
        )
    op.execute("UPDATE plans SET kind = 'topup', credits = 5000, is_active = false WHERE slug = 'topup-5000'")


def downgrade() -> None:
    op.drop_constraint("ck_plans_kind", "plans", type_="check")
    for column in (
        "updated_at", "sort_order", "powered_by_badge", "self_improvement", "max_domains",
        "max_memory_entries", "max_agents", "max_crawl_pages", "credits", "price_usd", "kind",
    ):
        op.drop_column("plans", column)
