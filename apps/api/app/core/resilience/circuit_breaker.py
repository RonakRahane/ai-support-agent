from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from enum import Enum
from typing import Awaitable, Callable, TypeVar

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerError(RuntimeError):
    def __init__(self, name: str, retry_after_seconds: float) -> None:
        super().__init__(
            f"Circuit '{name}' is open; retry in {retry_after_seconds:.1f}s."
        )
        self.name = name
        self.retry_after_seconds = retry_after_seconds


class ProviderUnavailableError(RuntimeError):
    """A provider refusal (quota, rate limit, bad key); the raiser logs WARNING, handlers log one line."""

    def __init__(self, provider: str, reason: str) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason


class CircuitBreaker:
    def __init__(
        self,
        name: str,
        failure_threshold: int | None = None,
        reset_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        self.name = name
        self._failure_threshold = (
            failure_threshold
            if failure_threshold is not None
            else settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD
        )
        self._reset_seconds = (
            reset_seconds
            if reset_seconds is not None
            else settings.CIRCUIT_BREAKER_RESET_SECONDS
        )
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._opened_at = 0.0
        # Guards state transitions only; never held across the wrapped call, which would serialize traffic.
        self._lock = asyncio.Lock()
        self._probe_in_flight = False

    @property
    def state(self) -> CircuitState:
        return self._state

    @property
    def consecutive_failures(self) -> int:
        return self._consecutive_failures

    def snapshot(self) -> dict:
        return {
            "name": self.name,
            "state": self._state.value,
            "consecutive_failures": self._consecutive_failures,
            "failure_threshold": self._failure_threshold,
            "seconds_until_retry": round(self._seconds_until_retry(), 1),
            # Open, but the cool-down is over: the next call goes through as a trial.
            "retry_due": self._state is CircuitState.OPEN and self._seconds_until_retry() <= 0,
        }

    async def call(self, fn: Callable[[], Awaitable[T]]) -> T:
        """CancelledError frees the probe slot without counting a failure, or the breaker wedges in HALF_OPEN."""
        await self._before_call()

        try:
            result = await fn()
        except asyncio.CancelledError:
            await self._release_probe()
            raise
        except BaseException:
            await self._record_failure()
            raise

        await self._record_success()
        return result

    async def _before_call(self) -> None:
        async with self._lock:
            if self._state is CircuitState.CLOSED:
                return

            if self._state is CircuitState.OPEN:
                remaining = self._seconds_until_retry()
                if remaining > 0:
                    raise CircuitBreakerError(self.name, remaining)
                self._state = CircuitState.HALF_OPEN
                self._probe_in_flight = True
                logger.info("Circuit '%s' half-open — admitting probe call.", self.name)
                return

            if self._probe_in_flight:
                raise CircuitBreakerError(self.name, self._reset_seconds)
            self._probe_in_flight = True

    async def _release_probe(self) -> None:
        async with self._lock:
            self._probe_in_flight = False

    async def _record_success(self) -> None:
        async with self._lock:
            self._probe_in_flight = False
            if self._state is not CircuitState.CLOSED:
                logger.info("Circuit '%s' closed after successful call.", self.name)
            self._state = CircuitState.CLOSED
            self._consecutive_failures = 0

    async def _record_failure(self) -> None:
        async with self._lock:
            self._probe_in_flight = False
            self._consecutive_failures += 1

            if self._state is CircuitState.HALF_OPEN:
                self._trip("probe call failed")
                return

            if self._consecutive_failures >= self._failure_threshold:
                self._trip(f"{self._consecutive_failures} consecutive failures")

    def _trip(self, reason: str) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = time.monotonic()
        logger.error(
            "Circuit '%s' OPEN (%s). Rejecting calls for %.0fs.",
            self.name, reason, self._reset_seconds,
        )

    def _seconds_until_retry(self) -> float:
        if self._state is not CircuitState.OPEN:
            return 0.0
        return max(0.0, self._reset_seconds - (time.monotonic() - self._opened_at))

    def reset(self) -> None:
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._probe_in_flight = False
        self._opened_at = 0.0


MAX_TRACKED_BREAKERS = 512

_breakers: OrderedDict[str, CircuitBreaker] = OrderedDict()


def get_breaker(
    name: str,
    failure_threshold: int | None = None,
    reset_seconds: float | None = None,
) -> CircuitBreaker:
    breaker = _breakers.get(name)

    if breaker is not None:
        _breakers.move_to_end(name)
        return breaker

    breaker = CircuitBreaker(name, failure_threshold, reset_seconds)
    _breakers[name] = breaker

    while len(_breakers) > MAX_TRACKED_BREAKERS:
        evicted_name, evicted = _breakers.popitem(last=False)
        if evicted.state is not CircuitState.CLOSED:
            logger.warning(
                "Evicted circuit '%s' in state %s to bound the registry.",
                evicted_name, evicted.state.value,
            )

    return breaker


_STATE_SEVERITY = {CircuitState.CLOSED: 0, CircuitState.HALF_OPEN: 1, CircuitState.OPEN: 2}


def service_of(name: str) -> str:
    return name.split(":", 1)[0]


def all_breaker_states() -> list[dict]:
    """Per service, never per shop and without counts: this feeds the unauthenticated /health."""
    groups: dict[str, list[CircuitBreaker]] = {}
    for breaker in _breakers.values():
        groups.setdefault(service_of(breaker.name), []).append(breaker)

    summary = []
    for service in sorted(groups):
        members = groups[service]
        if any(":" in b.name for b in members):
            if all(b.state is CircuitState.OPEN for b in members):
                state = CircuitState.OPEN.value
            elif any(b.state is not CircuitState.CLOSED for b in members):
                state = "partial"
            else:
                state = CircuitState.CLOSED.value
        else:
            state = max((b.state for b in members), key=_STATE_SEVERITY.__getitem__).value
        summary.append({"name": service, "state": state})
    return summary


def breaker_detail() -> list[dict]:
    return [b.snapshot() for b in _breakers.values()]


def reset_all_breakers() -> None:
    for breaker in _breakers.values():
        breaker.reset()
