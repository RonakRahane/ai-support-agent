from __future__ import annotations

import logging
from datetime import datetime
from fractions import Fraction

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.credits import CreditLedger
from app.core.billing.polar_time import _parse_dt
from app.core.billing.topups import order_id_of, pack_for_order

logger = logging.getLogger(__name__)


async def apply_refund_event(db: AsyncSession, payload: dict, user_id: str | None) -> bool:
    if not user_id:
        logger.error("Polar refund event has no user_id metadata — cannot attribute it.")
        return False

    order_id = _refunded_order_id(payload)
    if not order_id:
        logger.error("Polar refund event for user %s carries no order id.", user_id)
        return False

    share = await refunded_share(db, order_id, current=payload)
    if share is None:
        logger.error(
            "Refund for order %s (user %s): the order's amount is unknown, so the "
            "refunded share cannot be worked out — nothing withdrawn. Reconcile by hand.",
            order_id, user_id,
        )
        return False
    if share <= 0:
        logger.info("Refund event for order %s: nothing refunded yet (pending or failed).", order_id)
        return False

    result = await CreditLedger(db).withdraw_refunded_purchase(
        user_id,
        order_id=order_id,
        share=share,
        reason=(
            f"Refund of order {order_id}" if share >= 1
            else f"Partial refund of order {order_id} ({float(share):.0%})"
        ),
    )
    await db.flush()
    return result is not None


def _refunded_order_id(payload: dict) -> str | None:
    data = payload.get("data") or {}
    order_id = str(data.get("order_id") or "") or order_id_of(data.get("order") or {})
    if not order_id and not str(payload.get("type") or "").startswith("refund."):
        order_id = order_id_of(data)
    return order_id or None


_REFUNDED_STATUSES = frozenset({"succeeded"})


async def refunded_share(db: AsyncSession, order_id: str, *, current: dict | None = None) -> Fraction | None:
    rows = (
        await db.execute(
            text(
                "SELECT event_type, payload FROM billing_events "
                "WHERE event_type IN ('order.paid', 'order.updated', 'order.refunded', "
                "                     'refund.created', 'refund.updated') "
                "  AND (payload->'data'->>'id' = :order_id "
                "       OR payload->'data'->>'order_id' = :order_id)"
            ),
            {"order_id": order_id},
        )
    ).all()
    payloads = [(row.event_type, row.payload or {}) for row in rows]
    if current is not None:
        payloads.append((str(current.get("type") or ""), current))

    net: int | None = None
    refunded_by_order = 0
    fully_refunded = False
    refunds: dict[str, tuple[datetime | None, str, int]] = {}

    for event_type, body in payloads:
        data = body.get("data") or {}
        if event_type.startswith("order."):
            if str(data.get("id") or "") != order_id:
                continue
            for field_name in ("net_amount", "amount"):
                value = data.get(field_name)
                if isinstance(value, (int, float)) and value > 0:
                    net = int(value)
                    break
            refunded = data.get("refunded_amount")
            if isinstance(refunded, (int, float)):
                refunded_by_order = max(refunded_by_order, int(refunded))
            if str(data.get("status") or "").lower() == "refunded":
                fully_refunded = True
            if event_type == "order.refunded" and refunded is None and not data.get("status"):
                fully_refunded = True
        elif event_type.startswith("refund."):
            refund_id = str(data.get("id") or "")
            amount = data.get("amount")
            if not refund_id:
                continue
            if amount is None:
                if str(data.get("status") or "").lower() not in ("pending", "failed", "canceled"):
                    fully_refunded = True
                continue
            if not isinstance(amount, (int, float)):
                continue
            stamp = _parse_dt(data.get("modified_at")) or _parse_dt(data.get("created_at"))
            seen = refunds.get(refund_id)
            if seen is None or (stamp is not None and (seen[0] is None or stamp >= seen[0])):
                refunds[refund_id] = (stamp, str(data.get("status") or "").lower(), int(amount))

    refunded_by_refunds = sum(
        amount for _, status, amount in refunds.values() if status in _REFUNDED_STATUSES
    )
    refunded = max(refunded_by_order, refunded_by_refunds)

    if fully_refunded:
        return Fraction(1)
    if refunded <= 0:
        return Fraction(0)
    if not net:
        return None
    return min(Fraction(1), Fraction(refunded, net))


async def apply_order_event(db: AsyncSession, payload: dict, user_id: str | None) -> bool:
    if not user_id:
        logger.error("Polar order event has no user_id metadata — cannot attribute it.")
        return False

    data = payload.get("data") or {}

    order_id = order_id_of(data)
    if not order_id:
        logger.error("Polar order event for user %s carries no order id.", user_id)
        return False

    pack = await pack_for_order(db, data)
    if pack is None:
        logger.info(
            "Polar order %s for user %s is not a credit pack — no credits granted.",
            order_id, user_id,
        )
        return False

    result = await CreditLedger(db).grant_topup(
        user_id,
        pack.credits,
        reference_id=order_id,
        reference_type="polar_order",
        reason=f"{pack.name} credit pack",
    )
    await db.flush()

    if result.already_applied:
        logger.info(
            "Polar order %s was already credited to user %s — no second pack granted.",
            order_id, user_id,
        )
    else:
        logger.info(
            "Credit pack granted: user=%s order=%s pack=%s credits=%d balance=%d",
            user_id, order_id, pack.slug, pack.credits, result.entry.balance_after,
        )
    return True
