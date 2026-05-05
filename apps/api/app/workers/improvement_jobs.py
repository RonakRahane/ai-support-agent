from __future__ import annotations

import logging
import time
from datetime import timedelta

from sqlalchemy import func, or_, select

from app.core.improvement import (
    learn_from_resolved_ticket,
    refresh_gaps,
    verify_resolved_gap,
)
from app.core.time import utc_now
from app.db.models import (
    AgentMemory,
    AgentRun,
    KnowledgeGap,
)
from app.workers.jobs import (
    DRAFT_FROM_REPLY,
    LEARN_FROM_TICKET,
    SWEEP_GAPS,
    SWEEP_RECENT_GAPS,
    TEST_SUGGESTION,
    VERIFY_GAP,
    enqueue_gap_sweep,
)
from app.workers.runner import (
    _guarded,
    _session_factory,
)

logger = logging.getLogger(__name__)


async def _self_improvement_allowed(session, user_id: str) -> bool:
    from app.core.billing.limits import self_improvement_allowed

    return await self_improvement_allowed(session, user_id)


async def learn_from_ticket_once(
    session, *, user_id: str, agent_id: str, conversation_id: str,
    ticket_id: str, notes: str = "",
) -> int:
    if not await _self_improvement_allowed(session, user_id):
        logger.info("Ticket %s: plan without the self-improvement loop; nothing learned.", ticket_id)
        return 0
    existing = (
        await session.execute(
            select(func.count(AgentMemory.id)).where(
                AgentMemory.agent_id == agent_id,
                AgentMemory.source_run_id == str(ticket_id),
            )
        )
    ).scalar() or 0
    if existing:
        logger.info(
            "Ticket %s already produced %d memory entry(s); not extracting again.",
            ticket_id, existing,
        )
        return 0

    return await learn_from_resolved_ticket(
        session,
        user_id=user_id,
        agent_id=agent_id,
        conversation_id=conversation_id,
        ticket_id=ticket_id,
        resolution_notes=notes,
    )


async def learn_from_ticket_job(
    ctx: dict, *, user_id: str, agent_id: str, conversation_id: str,
    ticket_id: str, notes: str = "",
) -> int:
    if not agent_id:
        return 0

    async def work() -> int:
        async with _session_factory()() as session:
            proposed = await learn_from_ticket_once(
                session, user_id=user_id, agent_id=agent_id,
                conversation_id=conversation_id, ticket_id=ticket_id, notes=notes,
            )
            await session.commit()
            return proposed

    return await _guarded(
        ctx,
        name=LEARN_FROM_TICKET,
        kind="ticket",
        ref=str(ticket_id),
        work=work,
        detail={"ticket_id": str(ticket_id), "agent_id": agent_id, "user_id": user_id},
    )


async def draft_from_reply_once(session, *, user_id: str, message_id: str):
    from app.config import get_settings
    from app.core.improvement.suggestion_drafts import draft_from_reply

    if not get_settings().IMPROVEMENT_DRAFTS_ENABLED:
        return None
    if not await _self_improvement_allowed(session, user_id):
        logger.info("Reply %s: plan without the self-improvement loop; not drafted.", message_id)
        return None

    return await draft_from_reply(session, user_id=user_id, message_id=message_id)


async def draft_from_reply_job(ctx: dict, *, user_id: str, message_id: str) -> str | None:
    async def work() -> str | None:
        async with _session_factory()() as session:
            row = await draft_from_reply_once(session, user_id=user_id, message_id=message_id)
            await session.commit()
            return str(row.id) if row is not None else None

    return await _guarded(
        ctx,
        name=DRAFT_FROM_REPLY,
        kind="reply",
        ref=str(message_id),
        work=work,
        detail={"message_id": str(message_id), "user_id": user_id},
    )


async def test_suggestion_job(
    ctx: dict, *, user_id: str, agent_id: str, suggestion_id: str, requested_by: str, run: str,
) -> str:
    """Each replay spends a credit, so the run is claimed once; a failure is stored as failed_test, never retried."""
    from app.core.improvement.replay_runner import run_test

    async def work() -> str:
        return await run_test(
            user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id,
            requested_by=requested_by, run=run,
        )

    return await _guarded(
        ctx,
        name=TEST_SUGGESTION,
        kind="suggestion_test",
        ref=str(suggestion_id),
        work=work,
        detail={"suggestion_id": str(suggestion_id), "agent_id": agent_id, "user_id": user_id},
    )


async def verify_gap_job(ctx: dict, *, user_id: str, agent_id: str, gap_id: str) -> bool | None:
    async def work() -> bool | None:
        async with _session_factory()() as session:
            from app.db.transaction_settings import apply_request_settings

            await apply_request_settings(session)
            gap = (
                await session.execute(
                    select(KnowledgeGap).where(
                        KnowledgeGap.id == gap_id,
                        KnowledgeGap.user_id == user_id,
                        KnowledgeGap.agent_id == agent_id,
                    )
                )
            ).scalar_one_or_none()

            if gap is None:
                logger.info("Gap %s no longer exists; verification skipped.", gap_id)
                return None

            if (
                gap.verified_at is not None
                and gap.resolved_at is not None
                and gap.verified_at >= gap.resolved_at
            ):
                logger.info(
                    "Gap %s already carries a verdict newer than its resolution; "
                    "not re-verifying.", gap_id,
                )
                return gap.verification_passed

            answered = await verify_resolved_gap(
                session, user_id=user_id, agent_id=agent_id, gap_id=gap_id
            )
            await session.commit()
            return answered

    return await _guarded(
        ctx,
        name=VERIFY_GAP,
        kind="gap",
        ref=str(gap_id),
        work=work,
        detail={"gap_id": str(gap_id), "agent_id": agent_id, "user_id": user_id},
    )


async def sweep_gaps_job(ctx: dict, *, user_id: str, agent_id: str) -> int:
    """Runs on every plan (no model call, and Free accounts see their gaps); repeating it is harmless."""
    async def work() -> int:
        async with _session_factory()() as session:
            touched = await refresh_gaps(session, user_id=user_id, agent_id=agent_id)
            if touched:
                await session.commit()
            return touched

    return await _guarded(
        ctx,
        name=SWEEP_GAPS,
        kind="sweep",
        ref=str(agent_id),
        work=work,
        detail={"agent_id": agent_id, "user_id": user_id},
    )


RECENT_GAP_WINDOW_MINUTES = 65


async def sweep_recent_gaps_job(ctx: dict) -> int:
    async def work() -> int:
        since = utc_now() - timedelta(minutes=RECENT_GAP_WINDOW_MINUTES)
        async with _session_factory()() as session:
            pairs = (
                await session.execute(
                    select(AgentRun.user_id, AgentRun.agent_id)
                    .where(
                        AgentRun.created_at >= since,
                        or_(AgentRun.source.is_(None), AgentRun.source != "dashboard"),
                    )
                    .distinct()
                )
            ).all()
        scheduled = 0
        for user_id, agent_id in pairs:
            if agent_id and await enqueue_gap_sweep(user_id=user_id, agent_id=agent_id):
                scheduled += 1
        if scheduled:
            logger.info("Scheduled a gap sweep for %d agent(s) with new traffic.", scheduled)
        return scheduled

    return await _guarded(
        ctx,
        name=SWEEP_RECENT_GAPS,
        kind="sweep",
        ref=f"recent:{int(time.time() // 3600)}",
        work=work,
        detail={"scope": "agents-with-recent-traffic"},
    )
