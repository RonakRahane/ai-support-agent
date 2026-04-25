from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.improvement import suggestion_conflicts
from app.core.improvement import suggestions as queue
from app.core.improvement.learn import (
    CHECKING,
    LEARNED,
    NEEDS_LOOK,
    WAITING,
    _set_auto,
    auto_state,
    taught_by,
)
from app.db.models import ImprovementSuggestion

logger = logging.getLogger(__name__)


MAX_CONFLICTS_NAMED = 2


@dataclass
class Checks:
    """What the route does after its commit: queue the test run, or verify the gap an apply resolved."""

    run: str | None = None
    max_credits: int = 0
    max_replays: int = 0
    gap_to_verify: Any = None


async def start_checks(db: AsyncSession, row: ImprovementSuggestion, *, user_id: str) -> Checks:
    """Starts the replay test, or applies at once when tests are switched off. Does not commit."""
    from app.core.improvement import replay_start
    from app.core.improvement.apply import apply_suggestion

    from app.core.improvement.replay import is_stale

    if row.status == "testing" and not is_stale(row):
        # Another start already claimed this answer's test; its result decides.
        return Checks()
    approver = taught_by(row) or user_id
    if not get_settings().IMPROVEMENT_REPLAY_ENABLED:
        applied = await apply_suggestion(db, row, applied_by=approver)
        _set_auto(row, LEARNED, note="Live without a test, because tests are switched off.")
        await db.flush()
        return Checks(gap_to_verify=applied.gap_to_verify)

    _set_auto(row, CHECKING)
    await db.flush()
    try:
        started = await replay_start.start(db, row, user_id=user_id)
    except replay_start.CannotStart as exc:
        _set_auto(row, WAITING, reason=exc.reason)
        await db.flush()
        return Checks()
    return Checks(run=started.run, max_credits=started.max_credits, max_replays=started.max_replays)


async def mark_checking(db: AsyncSession, row: ImprovementSuggestion) -> None:
    _set_auto(row, CHECKING)
    await db.flush()


async def start_checks_soon(*, user_id: str, agent_id: str, suggestion_id: str) -> None:
    """After the response: starts the checks on a fresh session, then queues the test or verifies the gap."""
    from app.core.improvement import replay_runner
    from app.workers.jobs import enqueue_suggestion_test

    try:
        async with replay_runner.job_session() as db:
            row = await queue.owned(db, user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id)
            if row is None:
                return
            # Locked so two starts for the same answer run one after the other, the second seeing the first's test.
            await db.refresh(row, with_for_update=True)
            if auto_state(row) != CHECKING:
                return
            checks = await start_checks(db, row, user_id=user_id)
            gap = checks.gap_to_verify
            verify = (str(gap.id), gap.agent_id, gap.resolved_at) if gap is not None else None
            await db.commit()
    except Exception:  # noqa: BLE001 — the answer stays recorded; a person can start the check again
        logger.exception("Could not start the checks for suggestion %s.", suggestion_id)
        return
    if checks.run:
        job = {
            "user_id": user_id, "agent_id": agent_id, "suggestion_id": suggestion_id,
            "requested_by": user_id, "run": checks.run,
        }
        if await enqueue_suggestion_test(**job) is None:
            await replay_runner.run_in_background(**job)
    elif verify is not None:
        await verify_gap_soon(user_id=user_id, gap_id=verify[0], agent_id=verify[1], resolved_at=verify[2])


async def conflict_problem(db: AsyncSession, *, suggestion_id: str, user_id: str, agent_id: str) -> str | None:
    """For an answer being learned: names the knowledge it contradicts, so the replay is not spent on it."""
    row = (
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.id == suggestion_id,
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
            )
        )
    ).scalar_one_or_none()
    if row is None or row.kind != queue.KIND_ANSWER or auto_state(row) != CHECKING:
        return None
    await suggestion_conflicts.check_conflicts(db, row)
    conflicts = (row.evidence or {}).get("conflicts") or []
    if not conflicts:
        return None
    titles = [str(c.get("title") or "a source") for c in conflicts[:MAX_CONFLICTS_NAMED]]
    return (
        "It disagrees with what your knowledge base says in " + " and ".join(f'"{t}"' for t in titles)
        + ". Make them agree, then learn it again."
    )


async def finish_check(session_scope, *, user_id: str, agent_id: str, suggestion_id: str) -> str | None:
    """After the test verdict: a pass goes live under the teacher's name; anything else waits with its reason."""
    from app.core.improvement.apply import NotApplicable, apply_suggestion

    gap = None
    verify = None
    async with session_scope() as db:
        row = (
            await db.execute(
                select(ImprovementSuggestion)
                .where(
                    ImprovementSuggestion.id == suggestion_id,
                    ImprovementSuggestion.user_id == user_id,
                    ImprovementSuggestion.agent_id == agent_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if row is None or auto_state(row) != CHECKING:
            return None
        approver = taught_by(row)
        if row.status == "ready" and approver:
            try:
                applied = await apply_suggestion(db, row, applied_by=approver)
                gap = applied.gap_to_verify
                _set_auto(row, LEARNED)
            except (NotApplicable, ValueError) as exc:
                _set_auto(row, NEEDS_LOOK, reason=str(exc))
        else:
            reason = (row.test_result or {}).get("reason") or "The check did not pass."
            _set_auto(row, NEEDS_LOOK, reason=reason)
        state = auto_state(row)
        verify = (str(gap.id), gap.agent_id, gap.resolved_at) if gap is not None else None
        await db.commit()

    if verify is not None:
        await verify_gap_soon(user_id=user_id, gap_id=verify[0], agent_id=verify[1], resolved_at=verify[2])
    logger.info("Learning suggestion %s finished as %s.", suggestion_id, state)
    return state


async def verify_gap_soon(*, user_id: str, gap_id: str, agent_id: str, resolved_at: Any) -> None:
    from app.workers import enqueue_gap_verification

    queued = await enqueue_gap_verification(
        user_id=user_id, agent_id=agent_id, gap_id=gap_id, resolved_at=resolved_at,
    )
    if queued is None:
        from app.api.routes.gaps import _verify_gap_later

        await _verify_gap_later(user_id=user_id, agent_id=agent_id, gap_id=gap_id)
