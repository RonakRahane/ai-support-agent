from __future__ import annotations

import logging

from sqlalchemy import select, text

from app.core.memory.lifecycle import sweep_agent
from app.db.models import (
    Agent,
)
from app.workers.jobs import SWEEP_LEDGER_INTEGRITY, SWEEP_MEMORY, SWEEP_TRACE_RETENTION
from app.workers.runner import (
    _guarded,
    _recorded,
    _session_factory,
)

logger = logging.getLogger(__name__)


async def sweep_memory_job(ctx: dict) -> int:
    return await _recorded(ctx, name=SWEEP_MEMORY, work=_sweep_memory)


async def _sweep_memory() -> int:
    archived = 0
    async with _session_factory()() as session:
        agent_ids = (
            await session.execute(select(Agent.id).where(Agent.is_active.isnot(False)))
        ).scalars().all()

        for agent_id in agent_ids:
            report = await sweep_agent(session, agent_id)
            archived += len(report["archived"])

        if archived:
            await session.commit()

    if archived:
        logger.info("Memory sweep archived %d entr(ies) across %d agent(s).",
                    archived, len(agent_ids))
    return archived


RETENTION_BATCH = 5_000


async def _shortest_retention_days(session) -> int:
    try:
        shortest = (
            await session.execute(
                text(
                    "SELECT MIN(trace_retention_days) FROM plans "
                    "WHERE kind = 'plan' AND trace_retention_days IS NOT NULL "
                    "AND trace_retention_days > 0"
                )
            )
        ).scalar()
    except Exception:  # noqa: BLE001 — a sweep must not die on a config read
        logger.warning("Trace retention: could not read the plan windows.", exc_info=True)
        return 7
    return max(1, int(shortest or 7))


async def sweep_trace_retention_job(ctx: dict) -> int:
    """Trims only traces and tool calls: agent_runs is the billing record and messages are the customer's."""
    from app.config import get_settings

    if not get_settings().BILLING_ENABLED:
        logger.info("Trace retention: billing is off, so no plan window applies.")
        return 0

    async def work() -> int:
        from app.core.billing.plans import UNLIMITED
        from app.core.billing.usage import UsageService

        deleted = 0
        async with _session_factory()() as session:
            user_ids = (
                await session.execute(
                    text(
                        "SELECT DISTINCT c.user_id FROM decision_traces d "
                        "JOIN conversations c ON c.id = d.conversation_id "
                        "WHERE d.created_at < now() - make_interval(days => :floor_days)"
                    ),
                    {"floor_days": await _shortest_retention_days(session)},
                )
            ).scalars().all()

            for user_id in user_ids:
                try:
                    plan = await UsageService(session).get_plan(user_id)
                except Exception:  # noqa: BLE001 — one unreadable plan must not stop the sweep
                    logger.warning("Trace retention: could not read the plan for %s.", user_id, exc_info=True)
                    continue
                days = plan.trace_retention_days
                if days == UNLIMITED or days <= 0:
                    continue

                traces = (
                    await session.execute(
                        text(
                            "DELETE FROM decision_traces WHERE id IN ("
                            "  SELECT d.id FROM decision_traces d "
                            "  JOIN conversations c ON c.id = d.conversation_id "
                            "  WHERE c.user_id = :user_id "
                            "    AND d.created_at < now() - make_interval(days => :days) "
                            "  LIMIT :batch)"
                        ),
                        {"user_id": user_id, "days": days, "batch": RETENTION_BATCH},
                    )
                ).rowcount or 0
                calls = (
                    await session.execute(
                        text(
                            "DELETE FROM tool_calls WHERE id IN ("
                            "  SELECT t.id FROM tool_calls t "
                            "  WHERE t.user_id = :user_id "
                            "    AND t.created_at < now() - make_interval(days => :days) "
                            "  LIMIT :batch)"
                        ),
                        {"user_id": user_id, "days": days, "batch": RETENTION_BATCH},
                    )
                ).rowcount or 0
                if traces or calls:
                    await session.commit()
                    deleted += traces + calls
                    logger.info(
                        "Trace retention: %s past %d days — %d trace step(s), %d tool call(s).",
                        user_id, days, traces, calls,
                    )
        return deleted

    return await _guarded(
        ctx, name=SWEEP_TRACE_RETENTION, kind="sweep", ref="all", work=work, detail={},
    )


LEDGER_INTEGRITY_WINDOW_DAYS = 2


async def sweep_ledger_integrity_job(ctx: dict) -> dict:
    """Checks recent accounts' receipts against SUM(amount), as balances trust the newest receipt; repairs nothing."""
    from app.config import get_settings

    if not get_settings().BILLING_ENABLED:
        logger.info("Ledger integrity: billing is off, so there is no ledger to check.")
        return {"checked": 0, "inconsistent": []}

    async def work() -> dict:
        from app.core.billing.credits import CreditLedger

        inconsistent: list[dict] = []
        async with _session_factory()() as session:
            user_ids = (
                await session.execute(
                    text(
                        "SELECT DISTINCT user_id FROM credit_ledger "
                        "WHERE created_at >= now() - make_interval(days => :days)"
                    ),
                    {"days": LEDGER_INTEGRITY_WINDOW_DAYS},
                )
            ).scalars().all()

            ledger = CreditLedger(session)
            for user_id in user_ids:
                try:
                    report = await ledger.verify_integrity(user_id)
                except Exception:  # noqa: BLE001 — one unreadable account must not stop the sweep
                    logger.warning("Ledger integrity: could not check %s.", user_id, exc_info=True)
                    continue
                if not report["consistent"]:
                    inconsistent.append({"user_id": user_id, **report})
                    logger.error(
                        "Ledger integrity: account %s has a newest receipt of %d but its "
                        "entries sum to %d. Every balance shown and charged since is off by "
                        "the difference; find the entry written outside post().",
                        user_id, report["latest_balance_after"], report["derived_balance"],
                    )

        logger.info(
            "Ledger integrity: %d account(s) checked, %d inconsistent.",
            len(user_ids), len(inconsistent),
        )
        return {"checked": len(user_ids), "inconsistent": inconsistent}

    return await _guarded(
        ctx, name=SWEEP_LEDGER_INTEGRITY, kind="sweep", ref="all", work=work, detail={},
    )
