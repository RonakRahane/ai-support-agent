from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from app.config import get_settings
from app.core.agent.stream_attempt import _StreamAttempt

logger = logging.getLogger(__name__)


class _HedgeBudget:
    WINDOW_SECONDS = 120.0
    MIN_OUTCOMES = 5

    def __init__(self) -> None:
        from collections import deque

        self._calls: deque[float] = deque()
        self._hedges: deque[float] = deque()
        self._outcomes: deque[tuple[float, bool]] = deque()

    def _prune(self, now: float) -> None:
        horizon = now - self.WINDOW_SECONDS
        for times in (self._calls, self._hedges):
            while times and times[0] < horizon:
                times.popleft()
        while self._outcomes and self._outcomes[0][0] < horizon:
            self._outcomes.popleft()

    def record_call(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self._prune(now)
        self._calls.append(now)

    def allow(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        self._prune(now)
        if len(self._outcomes) >= self.MIN_OUTCOMES:
            wins = sum(1 for _, won in self._outcomes if won)
            if wins * 2 >= len(self._outcomes):
                return True
        share = min(1.0, max(0.0, float(get_settings().LLM_HEDGE_MAX_SHARE)))
        if share >= 1.0:
            return True
        return len(self._hedges) < max(self.MIN_OUTCOMES, share * len(self._calls))

    def record_hedge(self, now: float | None = None) -> None:
        self._hedges.append(time.monotonic() if now is None else now)

    def record_outcome(self, won: bool, now: float | None = None) -> None:
        self._outcomes.append((time.monotonic() if now is None else now, won))


_hedge_budget = _HedgeBudget()


def reset_hedge_budget() -> None:
    global _hedge_budget
    _hedge_budget = _HedgeBudget()


def _rotated(request: dict, avoid: str | None = None) -> dict:
    """Rotates a pinned provider order; without one, OpenRouter routes by speed, so the stuck provider is ignored."""
    extra = dict(request.get("extra_body") or {})
    provider = dict(extra.get("provider") or {})
    order = list(provider.get("order") or [])
    if len(order) > 1:
        provider["order"] = order[1:] + order[:1]
    elif avoid:
        provider["ignore"] = [*(provider.get("ignore") or []), avoid]
    if provider:
        extra["provider"] = provider
    return {**request, "extra_body": extra}


async def _stream_hedged(client: Any, request: dict, *, model: str, recorder: Any) -> dict:
    """Attempts are separate tasks, so the finally cancels them: a timeout must leave no paid stream or held slot."""
    attempts: list[_StreamAttempt] = []
    try:
        return await _race(client, request, model=model, recorder=recorder, attempts=attempts)
    finally:
        for attempt in attempts:
            if not attempt.future.done():
                await attempt.cancel()
                attempt.future.cancel()


async def _race(
    client: Any, request: dict, *, model: str, recorder: Any, attempts: list,
) -> dict:
    loop = asyncio.get_running_loop()
    hedge_after = float(get_settings().LLM_HEDGE_AFTER_SECONDS or 0)
    primary = _StreamAttempt(loop, client, request, model=model, recorder=recorder, label="primary")
    attempts.append(primary)
    if hedge_after <= 0:
        return await primary.future
    _hedge_budget.record_call()

    first = asyncio.ensure_future(primary.first_token.wait())
    done, _ = await asyncio.wait({first, primary.future}, timeout=hedge_after, return_when=asyncio.FIRST_COMPLETED)
    if done:
        first.cancel()
        return await primary.future
    if not _hedge_budget.allow():
        first.cancel()
        logger.info(
            "LLM stream: no output after %.1fs, not hedging — recent hedges have mostly lost.",
            hedge_after,
        )
        return await primary.future
    _hedge_budget.record_hedge()

    logger.info("LLM stream: no output after %.1fs from %s — hedging on another provider.", hedge_after, primary.accumulator.provider or "the primary")
    primary.active = False
    hedge = _StreamAttempt(
        loop, client, _rotated(request, avoid=primary.accumulator.provider),
        model=model, recorder=recorder, label="hedge",
    )
    attempts.append(hedge)
    second = asyncio.ensure_future(hedge.first_token.wait())
    done, _ = await asyncio.wait({first, second, primary.future, hedge.future}, return_when=asyncio.FIRST_COMPLETED)
    for waiter in (first, second):
        waiter.cancel()

    def failed(attempt: _StreamAttempt) -> bool:
        return attempt.future.done() and attempt.future.exception() is not None

    primary_ready = (first in done or primary.future in done) and not failed(primary)
    hedge_ready = (second in done or hedge.future in done) and not failed(hedge)
    primary_failed, hedge_failed = failed(primary), failed(hedge)

    if primary_ready:
        winner, loser = primary, hedge
    elif hedge_ready:
        winner, loser = hedge, primary
    elif not primary_failed:
        winner, loser = primary, hedge
    elif not hedge_failed:
        winner, loser = hedge, primary
    else:
        winner, loser = primary, hedge
    await loser.cancel()
    winner.active = True
    _hedge_budget.record_outcome(winner is hedge)
    logger.info("LLM stream: %s attempt won the hedge.", winner.label)
    result = await winner.future
    if not result and not failed(loser):
        return await loser.future
    return result


async def _plain_hedged(one: Any, request: dict, *, purpose: str) -> Any:
    hedge_after = float(get_settings().LLM_HEDGE_AFTER_SECONDS or 0)
    primary = asyncio.ensure_future(one(request, "primary"))
    tasks = [primary]
    try:
        if hedge_after <= 0:
            return await primary
        _hedge_budget.record_call()
        done, _ = await asyncio.wait({primary}, timeout=hedge_after)
        if done or not _hedge_budget.allow():
            return await primary
        _hedge_budget.record_hedge()
        logger.info("LLM call (%s): no response after %.1fs — hedging on another provider.", purpose, hedge_after)
        hedge = asyncio.ensure_future(one(_rotated(request), "hedge"))
        tasks.append(hedge)
        pending: set = {primary, hedge}
        error: BaseException | None = None
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for task in (primary, hedge):
                if task in done and task.exception() is None:
                    _hedge_budget.record_outcome(task is hedge)
                    return task.result()
            for task in done:
                error = error or task.exception()
        raise error
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
