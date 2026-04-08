from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.order_events import _refunded_order_id, apply_order_event, apply_refund_event
from app.core.billing.polar import extract_user_id
from app.core.billing.subscription_events import apply_subscription_event
from app.core.time import utc_now
from app.db.models import BillingEvent

logger = logging.getLogger(__name__)


SUBSCRIPTION_EVENTS = frozenset(
    {
        "subscription.created",
        "subscription.updated",
        "subscription.active",
        "subscription.canceled",
        "subscription.revoked",
        "subscription.uncanceled",
    }
)

# Only order.paid grants credits: order.created fires before payment, order.updated on refunds and edits.
ORDER_EVENTS = frozenset({"order.paid"})

# Each refund event withdraws only the increase in the refunded share, so repeats withdraw once.
# refund.updated moves a refund from pending to succeeded.
REFUND_EVENTS = frozenset({"order.refunded", "refund.created", "refund.updated"})


APPLIED = "applied"
IGNORED = "ignored"
DEFERRED = "deferred"

RECONCILE_BATCH = 50


@dataclass(frozen=True)
class EventOutcome:
    status: str
    detail: str

    @property
    def deferred(self) -> bool:
        return self.status == DEFERRED


@dataclass(frozen=True)
class EventClaim:
    row_id: uuid.UUID
    first_delivery: bool
    already_processed: bool

    @property
    def should_apply(self) -> bool:
        return self.first_delivery or not self.already_processed


async def claim_event(
    db: AsyncSession,
    *,
    event_id: str,
    event_type: str,
    user_id: str | None,
    payload: dict,
) -> EventClaim:
    """One INSERT ON CONFLICT DO NOTHING claims the event, so concurrent deliveries cannot both proceed."""
    inserted = (
        await db.execute(
            pg_insert(BillingEvent)
            .values(
                id=uuid.uuid4(),
                event_id=event_id,
                event_type=event_type,
                user_id=user_id,
                payload=payload,
                created_at=utc_now(),
            )
            .on_conflict_do_nothing(index_elements=["event_id"])
            .returning(BillingEvent.id)
        )
    ).scalar_one_or_none()

    if inserted is not None:
        return EventClaim(row_id=inserted, first_delivery=True, already_processed=False)

    # FOR UPDATE waits for an in-flight winner, so two redeliveries of a held event cannot both act as the retry.
    existing = (
        await db.execute(
            select(BillingEvent.id, BillingEvent.processed_at)
            .where(BillingEvent.event_id == event_id)
            .with_for_update()
        )
    ).first()

    if existing is None:  # pragma: no cover - the conflicting insert was rolled back
        raise RuntimeError(
            f"billing_events row for '{event_id}' conflicted on insert but could "
            "not be read back."
        )

    return EventClaim(
        row_id=existing[0],
        first_delivery=False,
        already_processed=existing[1] is not None,
    )


async def mark_processed(db: AsyncSession, row_id: uuid.UUID) -> None:
    await db.execute(
        text(
            "UPDATE billing_events SET processed_at = now() "
            "WHERE id = :id AND processed_at IS NULL"
        ),
        {"id": row_id},
    )


async def account_exists(db: AsyncSession, user_id: str) -> bool:
    result = await db.execute(text("SELECT 1 FROM users WHERE id = :u"), {"u": user_id})
    return result.scalar() is not None


async def attribute_event(db: AsyncSession, event_type: str, payload: dict) -> str | None:
    user_id = extract_user_id(payload)
    if user_id or event_type not in REFUND_EVENTS:
        return user_id

    order_id = _refunded_order_id(payload)
    if not order_id:
        return None
    owner = (
        await db.execute(
            text("SELECT user_id FROM credit_ledger WHERE idempotency_key = :key"),
            {"key": f"topup:{order_id}"},
        )
    ).scalar()
    return str(owner) if owner else None


async def apply_event(
    db: AsyncSession,
    *,
    event_type: str,
    payload: dict,
    user_id: str | None,
) -> EventOutcome:
    if (
        event_type not in SUBSCRIPTION_EVENTS
        and event_type not in ORDER_EVENTS
        and event_type not in REFUND_EVENTS
    ):
        return EventOutcome(IGNORED, f"'{event_type}' is not acted on; stored for audit")

    if not user_id:
        logger.error(
            "Polar event '%s' has no user_id metadata — cannot attribute it.", event_type
        )
        return EventOutcome(IGNORED, "no user_id in metadata — cannot be attributed")

    if not await account_exists(db, user_id):
        logger.warning(
            "Polar event '%s' arrived before local account %s exists — parking it.",
            event_type, user_id,
        )
        return EventOutcome(DEFERRED, f"no local account '{user_id}' yet")

    if event_type in REFUND_EVENTS:
        handled = await apply_refund_event(db, payload, user_id)
    elif event_type in SUBSCRIPTION_EVENTS:
        handled = await apply_subscription_event(db, event_type, payload, user_id)
    else:
        handled = await apply_order_event(db, payload, user_id)

    if handled:
        return EventOutcome(APPLIED, f"'{event_type}' applied for {user_id}")
    return EventOutcome(IGNORED, f"'{event_type}' had nothing to apply for {user_id}")


async def reconcile_pending(
    db: AsyncSession, *, user_id: str, limit: int = RECONCILE_BATCH
) -> list[tuple[str, EventOutcome]]:
    rows = (
        await db.execute(
            select(
                BillingEvent.id,
                BillingEvent.event_id,
                BillingEvent.event_type,
                BillingEvent.payload,
            )
            .where(
                BillingEvent.user_id == user_id,
                BillingEvent.processed_at.is_(None),
            )
            .order_by(BillingEvent.created_at, BillingEvent.event_id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    ).all()

    settled: list[tuple[str, EventOutcome]] = []

    for row_id, event_id, event_type, payload in rows:
        outcome = await apply_event(
            db,
            event_type=event_type,
            payload=payload or {},
            user_id=user_id,
        )
        if outcome.deferred:
            continue

        await mark_processed(db, row_id)
        settled.append((event_id, outcome))
        logger.info(
            "Parked Polar event %s (%s) settled for user %s: %s",
            event_id, event_type, user_id, outcome.detail,
        )

    return settled


async def pending_count(db: AsyncSession, user_id: str) -> int:
    result = await db.execute(
        text(
            "SELECT count(*) FROM billing_events "
            "WHERE user_id = :u AND processed_at IS NULL"
        ),
        {"u": user_id},
    )
    return int(result.scalar() or 0)
