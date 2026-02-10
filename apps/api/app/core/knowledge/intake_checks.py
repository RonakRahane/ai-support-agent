from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.plans import DEFAULT_PLANS, UNLIMITED
from app.core.billing.pricing import (
    OPERATION_EMBEDDING_CHUNK,
    credits_for_units,
    operation_prices,
    page_estimate,
)
from app.core.billing.usage import FEATURE_CONVERSATIONS, QuotaDecision, UsageService
from app.core.knowledge.sources import find_duplicate_source
from app.db.models import Agent


async def _enforce_knowledge_credits(db: AsyncSession, user_id: str, *, pages: int) -> int:
    """How many of `pages` the balance can pay for (an estimate; the charge is on what was indexed), else a 402."""
    if not get_settings().BILLING_ENABLED:
        return pages
    prices = await operation_prices(db)
    per_page = page_estimate(prices)
    minimum = per_page if pages else Decimal(credits_for_units(1, prices[OPERATION_EMBEDDING_CHUNK]))
    if minimum <= 0:
        return pages
    quota = await UsageService(db).check_quota(user_id, FEATURE_CONVERSATIONS, credits=1)
    if quota.limit == UNLIMITED:
        return pages
    balance = quota.remaining
    affordable = int(Decimal(balance) // per_page) if pages else (1 if balance >= minimum else 0)
    if affordable < 1:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Not enough credits to add this: {'crawling and indexing a page' if pages else 'indexing it'} "
                f"takes about {_credits(minimum)} and {balance} remain. Add credits, or wait for next month's."
            ),
        )
    return min(pages, affordable) if pages else pages


def _credits(amount: Decimal) -> str:
    # Fixed-point: normalize() alone writes ten as 1E+1.
    return f"{format(amount.normalize(), 'f')} credit{'' if amount == 1 else 's'}"


async def _crawl_page_ceiling(db: AsyncSession, user_id: str) -> int:
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return max(1, settings.SITE_CRAWL_MAX_PAGES)
    plan = await UsageService(db).get_plan(user_id)
    if plan.max_crawl_pages < 0:
        return max(
            1,
            settings.SITE_CRAWL_MAX_PAGES,
            *(tier.max_crawl_pages for tier in DEFAULT_PLANS),
        )
    return max(1, plan.max_crawl_pages)


async def _refuse_duplicate(
    db: AsyncSession,
    agent: Agent,
    *,
    checksum: str | None = None,
    url: str | None = None,
    crawl_scope: str | None = None,
) -> None:
    existing = await find_duplicate_source(
        db, agent=agent, checksum=checksum, url=url, crawl_scope=crawl_scope,
    )
    if existing is None:
        return

    what = "This page is" if url is not None else "This content is"
    if url is not None and crawl_scope == "site":
        what = "This whole site is"
    if existing.status == "READY":
        advice = (
            "It is searchable now. If you meant to refresh it, use re-index on "
            "that row instead of adding it again."
        )
    elif existing.status == "FAILED":
        advice = (
            "Its last re-index failed, but the previous version is still "
            "searchable. Use retry on that row to refresh it rather than "
            "adding it again."
        )
    else:
        advice = "It is being indexed right now — wait for it to finish rather than adding it again."

    raise HTTPException(
        status_code=409,
        detail=f'{what} already in this agent\'s knowledge base as "{existing.title}". {advice}',
    )


def format_size(size: int) -> str:
    """A byte count as a merchant reads it: KB under a megabyte, then MB, then GB, one decimal at most."""
    if size < 1024 * 1024:
        return f"{max(1, -(-size // 1024)) if size else 0} KB"
    for unit, scale in (("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if size >= scale:
            value = f"{size / scale:.1f}".removesuffix(".0")
            return f"{value} {unit}"
    return f"{size} bytes"


async def _enforce_stock_quotas(db: AsyncSession, user_id: str, *, adding_bytes: int = 0) -> QuotaDecision:
    """A new source needs room under both stock limits; returns the storage decision for a later size check."""
    sources, storage = await UsageService(db).check_stock(user_id)
    if not sources.allowed:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Knowledge source limit reached ({sources.used}/{sources.limit}) on the {sources.plan_slug} plan: "
                "every source on every agent counts, failed ones too. Delete one or upgrade to add more."
            ),
        )
    if storage.limit != UNLIMITED and storage.used >= storage.limit:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Knowledge storage is full ({format_size(storage.used)} of {format_size(storage.limit)}) on the "
                f"{storage.plan_slug} plan: sources on every agent count. Delete sources you no longer need "
                "or upgrade to add more."
            ),
        )
    refuse_if_it_does_not_fit(storage, adding_bytes)
    return storage


def refuse_if_it_does_not_fit(storage: QuotaDecision, size: int, *, what: str = "This") -> None:
    if storage.limit == UNLIMITED or size <= 0:
        return
    room = max(0, storage.limit - storage.used)
    if size <= room:
        return
    raise HTTPException(
        status_code=402,
        detail=(
            f"{what} is {format_size(size)}, and the account has {format_size(room)} of its "
            f"{format_size(storage.limit)} knowledge storage left. Delete sources you no longer need "
            "or upgrade to add it."
        ),
    )


async def storage_room_refusal(
    db: AsyncSession, user_id: str, *, adding: int, replacing: int = 0
) -> str | None:
    """Why storing `adding` bytes in place of `replacing` would overflow the plan, else None.

    Checked once a source is read and before it is embedded, so a refusal spends no credits.
    """
    _, storage = await UsageService(db).check_stock(user_id)
    if storage.limit == UNLIMITED:
        return None
    room = storage.limit - (storage.used - replacing)
    if adding <= room:
        return None
    return (
        f"This needs {format_size(adding)} of knowledge storage, and the account has "
        f"{format_size(max(0, room))} of its {format_size(storage.limit)} left, so it was not indexed "
        "and no credits were charged. Delete sources you no longer need or upgrade, then retry."
    )
