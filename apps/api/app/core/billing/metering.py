from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.credits import CreditLedger
from app.core.billing.credit_entries import (
    CREDITS_PER_MESSAGE,
    ENTRY_CONSUMPTION,
    InsufficientCredits,
    LedgerEntry,
    NothingLeftToWithdraw,
    PostResult,
    period_of,
)
from app.core.billing.plans import UNLIMITED
from app.core.billing.usage import UsageService

logger = logging.getLogger(__name__)


# Allow-list: escalated and clarified runs give no answer, blocked and greeted ones ran no model,
# and a new outcome is never billed by accident. Matches what analytics counts as a message.
BILLABLE_OUTCOMES = frozenset({"answered"})

# A run with no stamped price (credit_cost NULL) is charged this flat price.
CREDIT_PRICES: dict[str, int] = {
    "message": CREDITS_PER_MESSAGE,
}

OPERATION_MESSAGE = "message"

_BILLABLE_SQL = ", ".join(f"'{outcome}'" for outcome in sorted(BILLABLE_OUTCOMES))

# Marks a run left unbilled on purpose, so reconciliation does not count it as a missed charge.
FREE_CHECK = "free_check"

# A run's charge is keyed by this plus the run id, and is posted only for a run read in the same transaction.
RUN_CHARGE_KEY_PREFIX = "run:"

_unbilled: ContextVar[str | None] = ContextVar("unbilled_reason", default=None)


def is_unbilled() -> bool:
    return _unbilled.get() is not None


@contextmanager
def unbilled(reason: str):
    """Runs metered inside this block are recorded as free checks instead of being charged."""
    token = _unbilled.set(reason)
    try:
        yield
    finally:
        _unbilled.reset(token)


# Testing-tab runs are billed from this instant; earlier ones have no ledger entry, so reconciliation skips them.
DASHBOARD_BILLED_SINCE = datetime(2026, 9, 28, 19, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class MeterResult:
    run_id: str
    charged: bool
    credits: int
    cost_usd: float
    reason: str
    already_applied: bool = False
    entry: LedgerEntry | None = None

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "charged": self.charged,
            "credits": self.credits,
            "cost_usd": round(self.cost_usd, 6),
            "reason": self.reason,
            "already_applied": self.already_applied,
        }


def credits_for(operation: str) -> int:
    price = CREDIT_PRICES.get(operation)
    if price is None:
        logger.warning("No credit price for operation '%s' — metering it as free.", operation)
        return 0
    return price


def is_metered(plan) -> bool:
    """An unlimited plan (staff, internal) spends no credits, so its runs have no ledger entries by design."""
    return plan.max_conversations_month != UNLIMITED


async def meter_run(db: AsyncSession, run_id: str) -> MeterResult:
    """Never raises: it runs after the customer has their answer; failures return charged=False."""
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return MeterResult(run_id, False, 0, 0.0, "Billing is disabled.")

    free_reason = _unbilled.get()
    if free_reason:
        try:
            async with db.begin_nested():
                await db.execute(
                    text("UPDATE agent_runs SET runtime_type = :kind WHERE id = :run_id"),
                    {"kind": FREE_CHECK, "run_id": str(run_id)},
                )
        except Exception:
            logger.exception("Could not mark run %s as a free check.", run_id)
        return MeterResult(run_id, False, 0, 0.0, free_reason)

    # Own savepoint: a failed statement here must roll back the charge alone, not the run record written before it.
    try:
        async with db.begin_nested():
            return await _charge_run(db, run_id)
    except InsufficientCredits:
        # Preflight should make this unreachable; a miss is logged, not charged: the merchant never pays for our race.
        logger.error("Run %s completed with no credits left — left unbilled.", run_id)
        return MeterResult(run_id, False, 0, 0.0, "No credits at settlement.")
    except Exception:
        logger.exception("Metering failed for run %s — left unbilled.", run_id)
        return MeterResult(run_id, False, 0, 0.0, "Metering failed.")


async def _charge_run(db: AsyncSession, run_id: str) -> MeterResult:
    run = (
        await db.execute(
            text(
                "SELECT user_id, status, outcome, total_cost_usd, created_at, credit_cost "
                "FROM agent_runs WHERE id = :run_id"
            ),
            {"run_id": str(run_id)},
        )
    ).first()

    if run is None:
        logger.error("Metering asked for run %s, which does not exist.", run_id)
        return MeterResult(run_id, False, 0, 0.0, "No such run.")

    cost = float(run.total_cost_usd or 0.0)

    if run.outcome not in BILLABLE_OUTCOMES:
        return MeterResult(run_id, False, 0, cost, f"Outcome '{run.outcome}' is not billable.")

    if run.status != "completed":
        return MeterResult(run_id, False, 0, cost, f"Run status '{run.status}' is not billable.")

    # The price stamped when the run started (its model's credits per message), not the agent's model now.
    credits = run.credit_cost if run.credit_cost is not None else credits_for(OPERATION_MESSAGE)
    if credits <= 0:
        return MeterResult(run_id, False, 0, cost, "The model is priced at zero credits.")

    result = await _spend(
        db, run.user_id, credits=credits, key=f"{RUN_CHARGE_KEY_PREFIX}{run_id}", reason="Customer message answered",
        reference_type="agent_run", reference_id=str(run_id), cost_usd=cost, period=period_of(run.created_at),
    )
    if result is None:
        return MeterResult(run_id, False, 0, cost, "The plan is unlimited; not metered.")
    return MeterResult(
        run_id=str(run_id),
        charged=not result.already_applied,
        credits=credits,
        cost_usd=cost,
        reason="Already metered." if result.already_applied else "Metered.",
        already_applied=result.already_applied,
        entry=result.entry,
    )


async def _spend(
    db: AsyncSession, user_id: str, *, credits: int, key: str, reason: str, reference_type: str,
    reference_id: str, cost_usd: float = 0.0, period: str | None = None, floor: bool = False,
) -> PostResult | None:
    """Idempotent on `key`; None on an unlimited plan; InsufficientCredits unless `floor` takes what is left."""
    plan = await UsageService(db).get_plan(user_id)
    if not is_metered(plan):
        return None
    ledger = CreditLedger(db)
    await ledger.ensure_period_allocation(user_id, plan)
    return await ledger.post(
        user_id, entry_type=ENTRY_CONSUMPTION, amount=-credits, idempotency_key=key, reason=reason,
        reference_type=reference_type, reference_id=reference_id, cost_usd=cost_usd, period=period,
        floor_at_balance=floor,
    )


@dataclass(frozen=True)
class KnowledgeWork:
    """A finished ingestion, in the units it is priced by."""

    user_id: str
    source_id: str
    run: str
    pages_crawled: int
    chunks_indexed: int
    content: str
    label: str


async def meter_knowledge(db: AsyncSession, work: KnowledgeWork) -> int:
    """Never raises; runs in the transaction that marks the source ready, so a failed run is never charged.
    The crawl is charged every run, indexing once per content; both take only what is left rather than fail."""
    if not get_settings().BILLING_ENABLED:
        return 0
    from app.core.billing.pricing import (
        OPERATION_CRAWL_PAGE, OPERATION_EMBEDDING_CHUNK, credits_for_units, operation_prices,
    )

    prices = await operation_prices(db)
    pages, chunks = work.pages_crawled, work.chunks_indexed
    charges = [
        (
            credits_for_units(pages, prices[OPERATION_CRAWL_PAGE]),
            f"crawl:{work.source_id}:{work.run}",
            f"Crawled {pages} page{'s' if pages != 1 else ''} of {work.label}",
        ),
        (
            credits_for_units(chunks, prices[OPERATION_EMBEDDING_CHUNK]),
            f"index:{work.source_id}:{work.content}",
            f"Indexed {chunks} chunk{'s' if chunks != 1 else ''} of {work.label}",
        ),
    ]
    taken = 0
    for credits, key, reason in charges:
        if credits <= 0:
            continue
        try:
            async with db.begin_nested():
                result = await _spend(
                    db, work.user_id, credits=credits, key=key, reason=reason[:255],
                    reference_type="knowledge_source", reference_id=work.source_id, floor=True,
                )
        except NothingLeftToWithdraw:
            logger.info("No credits left to charge '%s' for user %s.", key, work.user_id)
            continue
        except Exception:
            logger.exception("Charging '%s' failed — left unbilled.", key)
            continue
        if result is not None and not result.already_applied:
            taken += -result.entry.amount
    return taken
