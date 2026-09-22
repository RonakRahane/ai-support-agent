from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Plan

logger = logging.getLogger(__name__)

UNLIMITED = -1

FREE_PLAN_SLUG = "free"


@dataclass(frozen=True)
class PlanDefinition:
    slug: str
    name: str
    price_usd_month: float
    max_conversations_month: int
    max_documents: int
    max_stores: int
    trace_retention_days: int
    max_crawl_pages: int = 300
    max_agents: int = 1
    max_memory_entries: int = 50
    max_domains: int = 2
    max_note_chars: int = 5_000
    max_storage_mb: int = 50
    self_improvement: bool = True
    powered_by_badge: bool = False
    sort_order: int = 0

    def to_dict(self) -> dict:
        return {
            "slug": self.slug,
            "name": self.name,
            "price_usd_month": self.price_usd_month,
            "limits": {
                "conversations_per_month": self.max_conversations_month,
                "credits_per_month": self.max_conversations_month,
                "documents": self.max_documents,
                "stores": self.max_stores,
                "trace_retention_days": self.trace_retention_days,
                "crawl_pages": self.max_crawl_pages,
                "agents": self.max_agents,
                "memory_entries": self.max_memory_entries,
                "domains": self.max_domains,
                "note_chars": self.max_note_chars,
                "storage_mb": self.max_storage_mb,
            },
            "features": {
                "self_improvement": self.self_improvement,
                "powered_by_badge": self.powered_by_badge,
            },
        }


# Monthly credits (stored in max_conversations_month) at a 70% margin after Polar's fee (~5.75% + $0.50);
# one credit is about $0.004 of provider cost, and a basic answer is 2-5 credits.
DEFAULT_PLANS: tuple[PlanDefinition, ...] = (
    PlanDefinition(
        slug=FREE_PLAN_SLUG,
        name="Free",
        price_usd_month=0.0,
        max_conversations_month=75,
        max_documents=10,
        max_stores=0,
        trace_retention_days=7,
        max_crawl_pages=25,
        max_agents=1,
        max_memory_entries=10,
        max_domains=1,
        max_note_chars=5_000,
        max_storage_mb=50,
        self_improvement=False,
        powered_by_badge=True,
        sort_order=0,
    ),
    PlanDefinition(
        slug="starter",
        name="Starter",
        price_usd_month=9.0,
        max_conversations_month=600,
        max_documents=100,
        max_stores=1,
        trace_retention_days=30,
        max_crawl_pages=150,
        max_agents=1,
        max_memory_entries=50,
        max_domains=2,
        max_note_chars=20_000,
        max_storage_mb=500,
        sort_order=1,
    ),
    PlanDefinition(
        slug="growth",
        name="Growth",
        price_usd_month=29.0,
        max_conversations_month=2_000,
        max_documents=500,
        max_stores=2,
        trace_retention_days=60,
        max_crawl_pages=500,
        max_agents=3,
        max_memory_entries=200,
        max_domains=5,
        max_note_chars=50_000,
        max_storage_mb=2_048,
        sort_order=2,
    ),
    PlanDefinition(
        slug="pro",
        name="Pro",
        price_usd_month=49.0,
        max_conversations_month=3_400,
        max_documents=2_000,
        max_stores=5,
        trace_retention_days=90,
        max_crawl_pages=1_500,
        max_agents=10,
        max_memory_entries=1_000,
        max_domains=20,
        max_note_chars=100_000,
        max_storage_mb=10_240,
        sort_order=3,
    ),
)

INTERNAL_PLAN_SLUG = "internal"
INTERNAL_PLAN = PlanDefinition(
    slug=INTERNAL_PLAN_SLUG,
    name="Internal",
    price_usd_month=0.0,
    max_conversations_month=UNLIMITED,
    max_documents=UNLIMITED,
    max_stores=UNLIMITED,
    trace_retention_days=UNLIMITED,
    max_crawl_pages=UNLIMITED,
    max_agents=UNLIMITED,
    max_memory_entries=UNLIMITED,
    max_domains=UNLIMITED,
    max_note_chars=UNLIMITED,
    max_storage_mb=UNLIMITED,
    self_improvement=True,
    powered_by_badge=False,
    sort_order=99,
)

_PLANS_BY_SLUG = {plan.slug: plan for plan in DEFAULT_PLANS}


def get_default_plan(slug: str) -> PlanDefinition:
    """An unknown slug falls back to Free: falling back downward never grants more than was paid for."""
    if slug == INTERNAL_PLAN_SLUG:
        return INTERNAL_PLAN
    plan = _PLANS_BY_SLUG.get(slug)
    if plan is None:
        logger.warning("Unknown plan slug '%s' — falling back to Free limits.", slug)
        return _PLANS_BY_SLUG[FREE_PLAN_SLUG]
    return plan


async def get_plan(db: AsyncSession, slug: str) -> PlanDefinition:
    if slug == INTERNAL_PLAN_SLUG:
        return get_default_plan(slug)

    try:
        result = await db.execute(
            select(Plan).where(Plan.slug == slug, Plan.is_active.is_(True))
        )
        return plan_from_row(slug, result.scalar_one_or_none())
    except Exception:
        logger.warning(
            "Could not resolve plan '%s' from the database; using built-in defaults.",
            slug, exc_info=True,
        )
        return get_default_plan(slug)


def plan_from_row(slug: str, row: Any | None) -> PlanDefinition:
    """An active catalogue row over the code default; no row is the default. `row` needs only the attributes."""
    default = get_default_plan(slug)
    if slug == INTERNAL_PLAN_SLUG or row is None:
        return default
    try:
        return PlanDefinition(
            slug=row.slug,
            name=row.name or default.name,
            price_usd_month=(
                row.price_usd_month
                if row.price_usd_month is not None
                else default.price_usd_month
            ),
            max_conversations_month=resolve_limit(
                row.max_conversations_month, default.max_conversations_month
            ),
            max_documents=resolve_limit(row.max_documents, default.max_documents),
            max_stores=resolve_limit(row.max_stores, default.max_stores),
            trace_retention_days=resolve_limit(
                row.trace_retention_days, default.trace_retention_days
            ),
            max_crawl_pages=resolve_limit(row.max_crawl_pages, default.max_crawl_pages),
            max_agents=resolve_limit(row.max_agents, default.max_agents),
            max_memory_entries=resolve_limit(row.max_memory_entries, default.max_memory_entries),
            max_domains=resolve_limit(row.max_domains, default.max_domains),
            max_note_chars=resolve_limit(row.max_note_chars, default.max_note_chars),
            max_storage_mb=resolve_limit(row.max_storage_mb, default.max_storage_mb),
            self_improvement=(
                default.self_improvement if row.self_improvement is None else bool(row.self_improvement)
            ),
            powered_by_badge=(
                default.powered_by_badge if row.powered_by_badge is None else bool(row.powered_by_badge)
            ),
            sort_order=row.sort_order if row.sort_order is not None else default.sort_order,
        )
    except Exception:
        logger.warning("Plan row '%s' is unreadable; using built-in defaults.", slug, exc_info=True)
        return default


def resolve_limit(value: int | None, fallback: int) -> int:
    """NULL means not configured and takes the code default, never unlimited; unlimited must be -1."""
    if value is None:
        return fallback
    return value


def is_within_limit(used: int, limit: int) -> bool:
    if limit == UNLIMITED:
        return True
    return used < limit


def plan_catalogue(*, on_sale_only: bool = True):
    """Subscription plans (never packs) as (slug, name), in price order."""
    statement = select(Plan.slug, Plan.name).where(Plan.kind == "plan")
    if on_sale_only:
        statement = statement.where(Plan.is_active.is_(True))
    return statement.order_by(Plan.sort_order.nulls_last(), Plan.price_usd_month)


async def plan_names_on_sale(db: AsyncSession) -> dict[str, str]:
    """Slug to name, in price order; the built-in tiers when the catalogue is empty or cannot be read."""
    try:
        rows = (await db.execute(plan_catalogue())).all()
    except Exception:  # noqa: BLE001 — the pre-seed case
        logger.warning("Could not read the plan catalogue; using the built-in tiers.", exc_info=True)
        rows = []
    return {slug: name for slug, name in rows} or {plan.slug: plan.name for plan in DEFAULT_PLANS}


async def plan_slugs_on_sale(db: AsyncSession) -> list[str]:
    return list(await plan_names_on_sale(db))


async def seed_default_plans(db: AsyncSession) -> int:
    """Safe on every boot: each insert has its own savepoint because workers seed concurrently."""
    from sqlalchemy.exc import IntegrityError

    inserted = 0
    for definition in DEFAULT_PLANS:
        result = await db.execute(select(Plan).where(Plan.slug == definition.slug))
        if result.scalar_one_or_none() is not None:
            continue

        row = (
            Plan(
                slug=definition.slug,
                name=definition.name,
                kind="plan",
                price_usd_month=definition.price_usd_month,
                max_conversations_month=definition.max_conversations_month,
                max_documents=definition.max_documents,
                max_stores=definition.max_stores,
                trace_retention_days=definition.trace_retention_days,
                max_crawl_pages=definition.max_crawl_pages,
                max_agents=definition.max_agents,
                max_memory_entries=definition.max_memory_entries,
                max_domains=definition.max_domains,
                max_note_chars=definition.max_note_chars,
                max_storage_mb=definition.max_storage_mb,
                self_improvement=definition.self_improvement,
                powered_by_badge=definition.powered_by_badge,
                sort_order=definition.sort_order,
                is_active=True,
            )
        )
        try:
            async with db.begin_nested():
                db.add(row)
                await db.flush()
        except IntegrityError:
            continue
        inserted += 1

    if inserted:
        logger.info("Seeded %d default plan(s).", inserted)
    return inserted
