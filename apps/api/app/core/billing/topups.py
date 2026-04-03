"""Grants are keyed on the order id, never the checkout or webhook delivery, so a pack is granted once."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Plan as PlanModel

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TopUpPack:
    slug: str
    name: str
    credits: int

    price_usd: float = 0.0


# Priced by the plans' rule (70% margin after Polar's fee, a credit about $0.004 of cost).
# The slug names predate credits but Polar products refer to them, so they stay.
TOP_UP_PACKS: tuple[TopUpPack, ...] = (
    TopUpPack(slug="topup-250", name="1,000 credits", credits=1_000, price_usd=15.0),
    TopUpPack(slug="topup-1000", name="3,400 credits", credits=3_400, price_usd=49.0),
    TopUpPack(slug="topup-3000", name="9,000 credits", credits=9_000, price_usd=129.0),
)

_PACKS_BY_SLUG = {pack.slug: pack for pack in TOP_UP_PACKS}


async def load_packs(db: AsyncSession) -> list[TopUpPack]:
    try:
        rows = (
            await db.execute(
                select(PlanModel)
                .where(PlanModel.kind == "topup", PlanModel.is_active.is_(True))
                .order_by(PlanModel.sort_order.nulls_last(), PlanModel.credits)
            )
        ).scalars().all()
    except Exception:  # noqa: BLE001 — a missing table is the pre-seed case
        logger.warning("Could not read top-up packs from the plans table; using defaults.", exc_info=True)
        return list(TOP_UP_PACKS)
    packs = [
        TopUpPack(slug=row.slug, name=row.name, credits=int(row.credits), price_usd=float(row.price_usd or 0.0))
        for row in rows
        if row.credits and row.credits > 0 and (row.price_usd or 0) > 0
    ]
    return packs or list(TOP_UP_PACKS)


async def pack_for_slug_in(db: AsyncSession, slug: str) -> TopUpPack | None:
    for pack in await load_packs(db):
        if pack.slug == slug:
            return pack
    return None


def order_id_of(data: dict) -> str | None:
    for candidate in (data.get("id"), (data.get("order") or {}).get("id")):
        if candidate:
            return str(candidate)
    return None


def product_ids_in(data: dict) -> list[str]:
    found: list[str] = []

    def add(value) -> None:
        if value and str(value) not in found:
            found.append(str(value))

    add(data.get("product_id"))
    add((data.get("product") or {}).get("id"))
    for item in data.get("items") or []:
        if isinstance(item, dict):
            add(item.get("product_id"))
            add((item.get("product") or {}).get("id"))
    return found


async def pack_for_order(db: AsyncSession, data: dict) -> TopUpPack | None:
    """Looks the pack up in the plans table by product id, never from payload fields the provider chose."""
    product_ids = product_ids_in(data)
    if not product_ids:
        return None

    rows = (
        await db.execute(
            select(PlanModel).where(PlanModel.polar_product_id.in_(product_ids))
        )
    ).scalars().all()

    # The row's own credits, not today's default: a retired pack still resolves because the credits are owed.
    for row in rows:
        if row.kind == "topup" and row.credits and row.credits > 0:
            return TopUpPack(slug=row.slug, name=row.name, credits=int(row.credits), price_usd=float(row.price_usd or 0.0))
        pack = _PACKS_BY_SLUG.get(row.slug)
        if pack is not None:
            return pack
    return None
