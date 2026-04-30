from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from app.config import get_settings
from app.core.improvement.checks import checks_charged
from app.core.improvement.replay import Plan, candidate_from, is_stale, stale_after_s
from app.core.improvement.replay_plan import build_plan
from app.core.improvement.suggestions import (
    KIND_ANSWER,
    KIND_RULE,
    effective_status,
    memory_of,
)
from app.core.time import utc_now
from app.db.models import AgentMemory, ImprovementSuggestion

TESTABLE_STATUSES = ("draft", "ready", "failed_test")


@dataclass(frozen=True)
class Refusal:
    status_code: int
    reason: str


class CannotStart(Exception):
    def __init__(self, refusal: Refusal) -> None:
        super().__init__(refusal.reason)
        self.status_code = refusal.status_code
        self.reason = refusal.reason


_TESTS = "improvement:tests"


def _allowance_key(agent_id: str) -> str:
    from app.core.cache.allowance import daily_key

    return daily_key(_TESTS, agent_id)


async def started_today(agent_id: str) -> int:
    from app.core.cache.allowance import used_today

    return await used_today(_TESTS, agent_id, what="Test")


async def take_test_allowance(agent_id: str) -> bool:
    from app.core.cache.allowance import take_daily

    return await take_daily(_TESTS, agent_id, get_settings().IMPROVEMENT_TESTS_PER_AGENT_PER_DAY, what="Test")


async def return_test_allowance(agent_id: str) -> None:
    from app.core.cache.allowance import give_back

    await give_back(_TESTS, agent_id, what="Test")


async def _other_test_running(db: AsyncSession, row: ImprovementSuggestion, *, now: datetime) -> bool:
    cutoff = now - timedelta(seconds=stale_after_s())
    return (
        await db.execute(
            select(ImprovementSuggestion.id).where(
                ImprovementSuggestion.user_id == row.user_id,
                ImprovementSuggestion.agent_id == row.agent_id,
                ImprovementSuggestion.id != row.id,
                ImprovementSuggestion.status == "testing",
                ImprovementSuggestion.updated_at > cutoff,
            ).limit(1)
        )
    ).scalar_one_or_none() is not None


async def refusal_for(
    db: AsyncSession, row: ImprovementSuggestion, *, memory: AgentMemory | None, plan: Plan,
    user_id: str, now: datetime | None = None,
) -> Refusal | None:
    from app.core.billing.limits import self_improvement_allowed

    now = now or utc_now()
    if not await self_improvement_allowed(db, user_id):
        return Refusal(402, (
            "Testing a fix on your own past questions is part of the paid plans. "
            "Upgrade to prove and apply suggested fixes."
        ))

    status = effective_status(row, memory)
    if status == "testing" and not is_stale(row, now=now):
        return Refusal(409, "This fix is already being tested; the result appears here when it finishes.")
    if status not in TESTABLE_STATUSES and status != "testing":
        return Refusal(409, f"Only an open suggestion can be tested, and this one is {status.replace('_', ' ')}.")
    if row.kind == KIND_ANSWER and not (row.proposed_answer or "").strip():
        return Refusal(409, "There is no answer to test yet.")
    if row.kind == KIND_RULE and (memory is None or memory.status != "proposed"):
        return Refusal(409, "This rule no longer has a proposed memory entry to test.")
    if not plan.targets:
        return Refusal(409, "There is no past question from this group to replay yet.")
    if await _other_test_running(db, row, now=now):
        return Refusal(409, (
            "Another fix for this agent is being tested. One test runs at a time — "
            "try again when it finishes."
        ))

    from app.core.billing.plans import UNLIMITED
    from app.core.billing.usage import FEATURE_CONVERSATIONS, UsageService

    quota = await UsageService(db).check_quota(user_id, FEATURE_CONVERSATIONS)
    if checks_charged() and quota.limit != UNLIMITED and quota.remaining < plan.max_credits:
        return Refusal(402, (
            f"This test can spend up to {plan.max_credits} credits and the account has "
            f"{quota.remaining} left. Add credits, or wait for the next period."
        ))

    cap = get_settings().IMPROVEMENT_TESTS_PER_AGENT_PER_DAY
    if await started_today(row.agent_id) >= cap:
        return Refusal(429, f"This agent has run its {cap} tests for today. More can run after midnight UTC.")
    return None


async def plan_summary(db: AsyncSession, row: ImprovementSuggestion, *, user_id: str) -> dict:
    plan = await build_plan(db, candidate_from(row))
    refusal = await refusal_for(db, row, memory=await memory_of(db, row), plan=plan, user_id=user_id)
    return {**plan.describe(), "allowed": refusal is None, "reason": refusal.reason if refusal else None}


async def begin_test(
    db: AsyncSession, row: ImprovementSuggestion, *, requested_by: str, max_credits: int, now: datetime,
    max_replays: int = 0,
) -> str | None:
    """Per-agent advisory lock plus one conditional UPDATE: one test per agent, one start per suggestion."""
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"improvement-test:{row.agent_id}"},
    )
    if await _other_test_running(db, row, now=now):
        return None

    cutoff = now - timedelta(seconds=stale_after_s())
    run = uuid.uuid4().hex
    queued = {
        "state": "queued", "run": run, "started_at": now.isoformat(),
        "max_credits": int(max_credits), "max_replays": int(max_replays), "charged": checks_charged(),
        "requested_by": requested_by,
    }
    result = await db.execute(
        update(ImprovementSuggestion)
        .where(
            ImprovementSuggestion.id == row.id,
            ImprovementSuggestion.user_id == row.user_id,
            ImprovementSuggestion.agent_id == row.agent_id,
            or_(
                ImprovementSuggestion.status.in_(TESTABLE_STATUSES),
                and_(ImprovementSuggestion.status == "testing", ImprovementSuggestion.updated_at <= cutoff),
            ),
        )
        .values(status="testing", test_result=queued)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        return None
    set_committed_value(row, "status", "testing")
    set_committed_value(row, "test_result", queued)
    return run


@dataclass(frozen=True)
class Started:
    run: str
    max_credits: int
    max_replays: int = 0


async def start(db: AsyncSession, row: ImprovementSuggestion, *, user_id: str) -> Started:
    """Does not commit or enqueue: the route commits first, then enqueues, so the job sees 'testing'."""
    plan = await build_plan(db, candidate_from(row))
    refusal = await refusal_for(db, row, memory=await memory_of(db, row), plan=plan, user_id=user_id)
    if refusal is not None:
        raise CannotStart(refusal)
    if not await take_test_allowance(row.agent_id):
        cap = get_settings().IMPROVEMENT_TESTS_PER_AGENT_PER_DAY
        raise CannotStart(Refusal(429, f"This agent has run its {cap} tests for today. More can run after midnight UTC."))
    run = await begin_test(
        db, row, requested_by=user_id, max_credits=plan.max_credits, max_replays=plan.replays, now=utc_now(),
    )
    if run is None:
        await return_test_allowance(row.agent_id)
        raise CannotStart(Refusal(409, (
            "This suggestion changed a moment ago, or another test for this agent started. Reload it."
        )))
    return Started(run=run, max_credits=plan.max_credits, max_replays=plan.replays)
