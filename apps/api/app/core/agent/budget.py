from __future__ import annotations

import time
import logging
from dataclasses import dataclass

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BudgetStatus:
    exceeded: bool
    reason: str
    remaining_calls: int
    elapsed_seconds: float
    max_calls: int
    max_seconds: int


class BudgetEnforcer:
    def __init__(
        self,
        max_calls: int | None = None,
        max_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self._max_calls = max_calls if max_calls is not None else settings.AGENT_MAX_TOOL_CALLS
        self._max_seconds = max_seconds if max_seconds is not None else settings.AGENT_MAX_SECONDS
        self._call_count = 0
        self._start_time = time.time()

    def record_call(self) -> None:
        self._call_count += 1

    @property
    def call_count(self) -> int:
        return self._call_count

    @property
    def elapsed_seconds(self) -> float:
        return time.time() - self._start_time

    @property
    def remaining_seconds(self) -> float:
        """Never negative; caps each model call so a hung provider cannot outlast the budget."""
        return max(0.0, self._max_seconds - self.elapsed_seconds)

    def check(self) -> BudgetStatus:
        elapsed = self.elapsed_seconds
        remaining = self._max_calls - self._call_count

        if self._call_count >= self._max_calls:
            reason = (
                f"Reached maximum tool call limit ({self._max_calls}). "
                f"Escalating to ensure you get the right help."
            )
            logger.warning(
                "Budget exceeded: %d/%d calls in %.1fs",
                self._call_count, self._max_calls, elapsed,
            )
            return BudgetStatus(
                exceeded=True,
                reason=reason,
                remaining_calls=0,
                elapsed_seconds=elapsed,
                max_calls=self._max_calls,
                max_seconds=self._max_seconds,
            )

        if elapsed >= self._max_seconds:
            reason = (
                f"Exceeded time limit ({self._max_seconds}s). "
                f"Escalating to ensure a timely response."
            )
            logger.warning(
                "Budget exceeded: %.1fs/%ds with %d calls",
                elapsed, self._max_seconds, self._call_count,
            )
            return BudgetStatus(
                exceeded=True,
                reason=reason,
                remaining_calls=remaining,
                elapsed_seconds=elapsed,
                max_calls=self._max_calls,
                max_seconds=self._max_seconds,
            )

        return BudgetStatus(
            exceeded=False,
            reason="",
            remaining_calls=remaining,
            elapsed_seconds=elapsed,
            max_calls=self._max_calls,
            max_seconds=self._max_seconds,
        )
