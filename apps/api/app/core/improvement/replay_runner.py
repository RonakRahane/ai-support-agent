from __future__ import annotations

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.improvement.replay import Candidate, candidate_from, job_timeout_s
from app.core.improvement.replay_cases import _control_failed_guards, replay_case
from app.core.improvement.replay_plan import build_plan
from app.core.improvement.replay_verdict import judge
from app.core.improvement.suggestions import KIND_ANSWER, KIND_RULE
from app.core.time import utc_now
from app.db.models import Agent, AgentMemory, ImprovementSuggestion

logger = logging.getLogger(__name__)


SUPERSEDED = "superseded"
TESTED = "tested"
DISCARDED = "discarded"

RULE_NOTE = (
    "A rule is never cited, so a past question counts as fixed when it is answered, "
    "passes verification and the rule was in the agent's instructions for it."
)


@asynccontextmanager
async def job_session():
    from app.db.base import get_session_factory
    from app.db.transaction_settings import apply_request_settings

    async with get_session_factory()() as session:
        await apply_request_settings(session)
        yield session


@dataclass
class _Claim:
    candidate: Candidate
    agent: Any
    max_credits: int
    started_at: str | None
    # Replays promised at start; a queued record without it falls back to max_credits.
    max_replays: int = 0


async def _claim(db: AsyncSession, *, user_id: str, agent_id: str, suggestion_id: str, run: str) -> _Claim | None:
    """Claims the run once; a retried job finds it taken and replays, and bills, nothing."""
    try:
        uuid.UUID(str(suggestion_id))
    except ValueError:
        return None
    row = (
        await db.execute(
            select(ImprovementSuggestion)
            .where(
                ImprovementSuggestion.id == suggestion_id,
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
            )
            .with_for_update()
            # Read the row as the lock sees it, not as this session last loaded it.
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if row is None or row.status != "testing":
        return None
    queued = dict(row.test_result or {})
    if queued.get("run") != run or queued.get("state") != "queued":
        return None
    agent = (
        await db.execute(select(Agent).where(Agent.id == agent_id, Agent.user_id == user_id))
    ).scalar_one_or_none()
    if agent is None:
        return None
    row.test_result = {**queued, "state": "running", "claimed_at": utc_now().isoformat()}
    await db.flush()
    return _Claim(
        candidate=candidate_from(row), agent=agent,
        max_credits=int(queued.get("max_credits") or 0), started_at=queued.get("started_at"),
        max_replays=int(queued.get("max_replays") or queued.get("max_credits") or 0),
    )


async def _job_refusal(db: AsyncSession, candidate: Candidate) -> str | None:
    from app.core.billing.limits import self_improvement_allowed

    if not get_settings().IMPROVEMENT_REPLAY_ENABLED:
        return "Replay tests were turned off before this test ran."
    if not await self_improvement_allowed(db, candidate.user_id):
        return "The plan no longer includes testing fixes."
    if candidate.kind == KIND_ANSWER and not candidate.answer.strip():
        return "There is no answer to test."
    if candidate.kind == KIND_RULE:
        status = (
            await db.execute(
                select(AgentMemory.status).where(
                    AgentMemory.id == candidate.memory_id,
                    AgentMemory.user_id == candidate.user_id,
                    AgentMemory.agent_id == candidate.agent_id,
                )
            )
        ).scalar_one_or_none() if candidate.memory_id else None
        if status != "proposed":
            return f"The rule's memory entry changed before the test ran (it is {status or 'gone'})."
    return None


async def _candidate_vector(candidate: Candidate) -> list[float]:
    from app.core.knowledge.qa import embed_texts, render_pair

    text_ = render_pair(SimpleNamespace(question=candidate.question.strip(), answer=candidate.answer.strip()))
    return (await embed_texts([text_]))[0]


async def _record(db: AsyncSession, candidate: Candidate, *, run: str, result: dict) -> bool:
    row = (
        await db.execute(
            select(ImprovementSuggestion)
            .where(
                ImprovementSuggestion.id == candidate.suggestion_id,
                ImprovementSuggestion.user_id == candidate.user_id,
                ImprovementSuggestion.agent_id == candidate.agent_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if row is None or row.status != "testing" or (row.test_result or {}).get("run") != run:
        return False
    row.status = "ready" if result["passed"] else "failed_test"
    row.test_result = result
    row.tested_at = utc_now()
    await db.flush()
    return True


async def run_test(
    *, user_id: str, agent_id: str, suggestion_id: str, requested_by: str, run: str,
    session_scope=None,
) -> str:
    scope = session_scope or job_session

    async with scope() as db:
        claim = await _claim(db, user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id, run=run)
        await db.commit()
    if claim is None:
        logger.info(
            "Suggestion %s no longer holds test run %s (edited, dismissed, re-run or already "
            "claimed); not replaying.", suggestion_id, run,
        )
        return SUPERSEDED

    candidate = claim.candidate
    targets: list[dict] = []
    guards: list[dict] = []
    problem: str | None = None
    try:
        async with scope() as db:
            problem = await _job_refusal(db, candidate)
            if problem is None and candidate.kind == KIND_ANSWER:
                from app.core.improvement.learn_checks import conflict_problem

                problem = await conflict_problem(
                    db, suggestion_id=suggestion_id, user_id=user_id, agent_id=agent_id,
                )
                await db.commit()
            plan = None if problem else (await build_plan(db, candidate)).capped(claim.max_replays)
        if plan is not None and not plan.targets:
            problem = "There was no past question from this group to replay."
        vector = None
        if problem is None and candidate.kind == KIND_ANSWER:
            try:
                vector = await _candidate_vector(candidate)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Could not embed the answer under test for suggestion %s.", suggestion_id)
                problem = f"The answer could not be prepared for search ({type(exc).__name__}). Run the test again."
        if problem is None:
            for case in plan.targets:
                targets.append(await replay_case(scope, case, candidate, agent=claim.agent,
                                                 vector=vector, requested_by=requested_by))
            for case in plan.guards:
                guards.append(await replay_case(scope, case, candidate, agent=claim.agent,
                                                vector=vector, requested_by=requested_by))
            await _control_failed_guards(scope, plan, guards, candidate, agent=claim.agent)
    except Exception as exc:  # noqa: BLE001 — recorded on the suggestion, not retried into a second bill
        logger.exception("Test of suggestion %s stopped before it finished.", suggestion_id)
        problem = f"The test stopped before it finished ({type(exc).__name__}). Run it again."

    if problem is not None:
        passed, reason = False, problem
    else:
        passed, reason = judge(candidate.kind, targets, guards)
    result: dict[str, Any] = {
        "passed": passed,
        "reason": reason,
        "targets": targets,
        "guards": guards,
        # A charged case with no "credits" field was charged one.
        "credits_charged": sum(
            int(case.get("credits", 1 if case.get("charged") else 0)) for case in (*targets, *guards)
        ),
        "max_credits": claim.max_credits,
        "max_replays": claim.max_replays,
        "started_at": claim.started_at,
        "finished_at": utc_now().isoformat(),
        "run": run,
        "requested_by": requested_by,
    }
    if candidate.kind == KIND_RULE:
        result["note"] = RULE_NOTE

    async with scope() as db:
        written = await _record(db, candidate, run=run, result=result)
        await db.commit()
    if not written:
        logger.info(
            "Suggestion %s changed while it was tested; the result (passed=%s, %d credit(s)) "
            "was not written.", suggestion_id, passed, result["credits_charged"],
        )
        return DISCARDED
    logger.info("Suggestion %s tested: passed=%s — %s", suggestion_id, passed, reason)
    from app.core.improvement.learn_checks import finish_check

    try:
        await finish_check(scope, user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id)
    except Exception:  # noqa: BLE001 — the verdict is recorded; a failed go-live leaves it for a person
        logger.exception("Could not finish learning suggestion %s after its test.", suggestion_id)
    return TESTED


async def run_in_background(
    *, user_id: str, agent_id: str, suggestion_id: str, requested_by: str, run: str,
) -> None:
    try:
        await asyncio.wait_for(
            run_test(user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id,
                     requested_by=requested_by, run=run),
            timeout=job_timeout_s(),
        )
    except Exception:
        logger.exception(
            "Background test of suggestion %s died outside the run; it stays `testing` "
            "until it goes stale.", suggestion_id,
        )
