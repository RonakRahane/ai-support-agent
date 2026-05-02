"""The fix is staged in a savepoint that always rolls back."""

from __future__ import annotations

import logging
import uuid
from types import SimpleNamespace
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement.checks import check_billing
from app.core.improvement.replay import ANSWERED, ERROR, Candidate, Case, Plan, Staged
from app.core.improvement.replay_verdict import case_result, error_result, outcome_of
from app.core.improvement.suggestions import KIND_ANSWER
from app.db.models import Conversation

logger = logging.getLogger(__name__)


async def _stage(db: AsyncSession, candidate: Candidate, *, vector: list[float] | None, requested_by: str) -> Staged:
    if candidate.kind == KIND_ANSWER:
        from app.core.improvement.apply import superseded_pairs
        from app.core.knowledge.qa import unindex_pair
        from app.core.knowledge.qa_team import create_team_pair

        view = SimpleNamespace(id=candidate.suggestion_id, user_id=candidate.user_id,
                               agent_id=candidate.agent_id, cluster_key=candidate.cluster_key)
        for older in await superseded_pairs(db, view):
            await unindex_pair(db, older)

        pair, chunk = await create_team_pair(
            db, user_id=candidate.user_id, agent_id=candidate.agent_id,
            question=candidate.question, answer=candidate.answer, evidence=candidate.evidence,
            approved_by=requested_by, vector=vector, embed_question=False,
        )
        return Staged(chunk_id=str(chunk.id), pair_id=str(pair.id))

    from app.core.memory import store

    entry = await store.activate(db, candidate.memory_id, agent_id=candidate.agent_id, activated_by=requested_by)
    if entry is None:
        raise LookupError("The rule's memory entry no longer exists.")
    return Staged(memory_id=str(entry.id))


async def _run_record(db: AsyncSession, *, user_id: str, trace_id: str | None) -> tuple[str | None, int]:
    """The replay's run and the credits its charge took (0 when it was not charged)."""
    if not trace_id:
        return None, 0
    row = (
        await db.execute(
            text(
                """
                SELECT r.id::text AS id,
                       COALESCE((SELECT -l.amount FROM credit_ledger l
                                 WHERE l.user_id = r.user_id
                                   AND l.idempotency_key = 'run:' || r.id::text), 0) AS credits
                FROM agent_runs r
                WHERE r.trace_id = :trace_id AND r.user_id = :user_id
                """
            ),
            {"trace_id": trace_id, "user_id": user_id},
        )
    ).first()
    return (row.id, int(row.credits)) if row is not None else (None, 0)


async def replay_case(
    session_scope, case: Case, candidate: Candidate, *, agent: Any, vector: list[float] | None,
    requested_by: str,
) -> dict:
    """Inner savepoint (staged fix, agent writes) always rolls back; the outer keeps only a recorded run."""
    from app.core.agent.runtime import AgentRuntime

    try:
        async with session_scope() as db:
            keep = await db.begin_nested()
            try:
                conversation = Conversation(
                    id=uuid.uuid4(), user_id=candidate.user_id, agent_id=candidate.agent_id,
                    status="active", source="dashboard",
                )
                db.add(conversation)
                await db.flush()

                runtime = AgentRuntime(db, replay=True)
                undo = await db.begin_nested()
                try:
                    staged = await _stage(db, candidate, vector=vector, requested_by=requested_by)
                    # Around the run too: a free check must not be refused by the credit preflight.
                    with check_billing():
                        state = await runtime.run(
                            query=case.question,
                            conversation_id=str(conversation.id),
                            user_id=candidate.user_id,
                            messages=list(case.history),
                            agent_id=candidate.agent_id,
                            # Not customer traffic: left out of analytics, but billed like a Testing-tab answer.
                            source="dashboard",
                            agent=agent,
                        )
                finally:
                    await undo.rollback()

                # After the rollback, so the record survives it; persist_now is what meters the run.
                with check_billing():
                    await runtime.persist_now(state)
                run_id, credits = await _run_record(db, user_id=candidate.user_id, trace_id=state.get("trace_id"))
                if run_id is None:
                    await keep.rollback()
                else:
                    await keep.commit()
            except Exception:
                if keep.is_active:
                    await keep.rollback()
                raise
            await db.commit()
    except Exception as exc:  # noqa: BLE001 — one question's failure is that question's result
        logger.exception(
            "Replay of a %s question for suggestion %s failed.", case.role, candidate.suggestion_id,
        )
        return error_result(case, f"The replay could not run ({type(exc).__name__}).")
    return case_result(case, state, kind=candidate.kind, staged=staged, run_id=run_id, credits=credits)


async def control_case(session_scope, case: Case, candidate: Candidate, *, agent: Any) -> str:
    """Re-runs a failed guard without the fix to see if it is to blame; keeps no run and charges nothing."""
    from app.core.agent.runtime import AgentRuntime

    try:
        async with session_scope() as db:
            keep = await db.begin_nested()
            try:
                conversation = Conversation(
                    id=uuid.uuid4(), user_id=candidate.user_id, agent_id=candidate.agent_id,
                    status="active", source="dashboard",
                )
                db.add(conversation)
                await db.flush()
                runtime = AgentRuntime(db, replay=True)
                undo = await db.begin_nested()
                try:
                    state = await runtime.run(
                        query=case.question,
                        conversation_id=str(conversation.id),
                        user_id=candidate.user_id,
                        messages=list(case.history),
                        agent_id=candidate.agent_id,
                        source="dashboard",
                        agent=agent,
                    )
                finally:
                    await undo.rollback()
            finally:
                if keep.is_active:
                    await keep.rollback()
            await db.commit()
    except Exception:  # noqa: BLE001 — an unknown control keeps the guard's failure standing
        logger.exception("Control replay of a guard for suggestion %s failed.", candidate.suggestion_id)
        return ERROR
    return outcome_of(state)[0]


async def _control_failed_guards(scope, plan: Plan, guards: list[dict], candidate: Candidate, *, agent: Any) -> None:
    for case, guard in zip(plan.guards, guards):
        if guard.get("before") != ANSWERED or guard.get("after") in (ANSWERED, ERROR):
            continue
        control = await control_case(scope, case, candidate, agent=agent)
        guard["without_fix"] = control
        if control == ERROR:
            guard["control_error"] = True
        elif control != ANSWERED:
            guard["unrelated"] = True
            guard["note"] = "Not answered without this fix either, so it was left out of the verdict."
