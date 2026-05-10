from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

STATEMENT = "statement"
BEGIN = "begin"
COMMIT = "commit"
ROLLBACK = "rollback"
PING = "ping"

# A stale-connection ping outside a transaction is BEGIN, ';' and ROLLBACK.
_COST = {STATEMENT: 1, BEGIN: 1, COMMIT: 1, ROLLBACK: 1, PING: 3}

# Background work a request starts inherits its counter; past this many events a long job stops adding.
_MAX_EVENTS = 5000

REQUEST_LANE = "request"
SIDE_LANE = "side"
BEFORE_FIRST_PHASE = "request"
AFTER_RESPONSE = "after_response"


@dataclass
class RoundTrips:
    started_at: float = field(default_factory=time.perf_counter)
    events: list[tuple[float, str, str]] = field(default_factory=list)
    responded_at_ms: float | None = None
    label: str = ""

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started_at) * 1000

    def note(self, kind: str) -> None:
        if len(self.events) < _MAX_EVENTS:
            self.events.append((self.elapsed_ms(), kind, _lane.get()))

    def mark_response(self) -> None:
        if self.responded_at_ms is None:
            self.responded_at_ms = self.elapsed_ms()

    def by_phase(self, phase_starts: Iterable[tuple[str, float]], *, clock_offset_ms: float = 0.0) -> dict:
        """Puts each event in the last phase started before it; clock_offset_ms shifts phase times onto this clock."""
        starts = sorted(((name, at + clock_offset_ms) for name, at in phase_starts), key=lambda item: item[1])
        statements: dict[str, int] = {}
        trips: dict[str, int] = {}
        critical = {"statements": 0, "round_trips": 0, "side_lane_round_trips": 0}
        for at, kind, lane in self.events:
            after = self.responded_at_ms is not None and at > self.responded_at_ms
            phase = AFTER_RESPONSE if after else _phase_at(starts, at)
            trips[phase] = trips.get(phase, 0) + _COST[kind]
            if kind == STATEMENT:
                statements[phase] = statements.get(phase, 0) + 1
            if after:
                continue
            critical["round_trips"] += _COST[kind]
            critical["statements"] += int(kind == STATEMENT)
            if lane == SIDE_LANE:
                critical["side_lane_round_trips"] += _COST[kind]
        return {"statements": statements, "round_trips": trips, "critical_path": critical}

    def after_response(self) -> dict:
        late = [(kind, lane) for at, kind, lane in self.events
                if self.responded_at_ms is not None and at > self.responded_at_ms]
        return {
            "statements": sum(1 for kind, _ in late if kind == STATEMENT),
            "round_trips": sum(_COST[kind] for kind, _ in late),
        }


def _phase_at(starts: list[tuple[str, float]], at: float) -> str:
    phase = BEFORE_FIRST_PHASE
    for name, started in starts:
        if started > at:
            break
        phase = name
    return phase


_current: contextvars.ContextVar[RoundTrips | None] = contextvars.ContextVar("db_round_trips", default=None)
_lane: contextvars.ContextVar[str] = contextvars.ContextVar("db_round_trip_lane", default=REQUEST_LANE)

def start(started_at: float | None = None) -> RoundTrips:
    """Binds a fresh counter for the rest of the current task and the tasks it starts."""
    counter = RoundTrips(started_at=time.perf_counter() if started_at is None else started_at)
    _current.set(counter)
    return counter


def current() -> RoundTrips | None:
    return _current.get()


def note(kind: str) -> None:
    counter = _current.get()
    if counter is not None:
        counter.note(kind)


@contextmanager
def lane(name: str) -> Iterator[None]:
    """Marks work on a second session that runs beside the request's own, such as hydration."""
    token = _lane.set(name)
    try:
        yield
    finally:
        _lane.reset(token)


_UNSENT_BEGIN = "round_trips_unsent_begin"


def _unsent_begin(conn, *, mark: bool = False) -> bool:
    # Counting must never break a query: an invalidated connection has no info to read.
    try:
        if mark:
            conn.info[_UNSENT_BEGIN] = True
            return True
        return bool(conn.info.pop(_UNSENT_BEGIN, False))
    except Exception:  # noqa: BLE001
        return False


def install(engine) -> None:
    """asyncpg sends BEGIN with a transaction's first statement, and COMMIT or ROLLBACK only if one was sent."""
    from sqlalchemy import event

    def _begin(conn) -> None:
        _unsent_begin(conn, mark=True)

    def _statement(conn, *_args) -> None:
        if _unsent_begin(conn):
            note(BEGIN)
        note(STATEMENT)

    def _end(kind: str):
        def _ended(conn) -> None:
            if not _unsent_begin(conn):
                note(kind)
        return _ended

    event.listen(engine.sync_engine, "begin", _begin)
    event.listen(engine.sync_engine, "before_cursor_execute", _statement)
    event.listen(engine.sync_engine, "commit", _end(COMMIT))
    event.listen(engine.sync_engine, "rollback", _end(ROLLBACK))


def report_when_done(tasks: list[asyncio.Task]) -> None:
    counter = _current.get()
    if counter is None or counter.responded_at_ms is None:
        return

    async def _report() -> None:
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        late = counter.after_response()
        logger.info(
            "chat after response: conversation=%s statements=%d round_trips=%d",
            counter.label or "?", late["statements"], late["round_trips"],
        )

    task = asyncio.get_running_loop().create_task(_report())
    _reporters.add(task)
    task.add_done_callback(_reporters.discard)


_reporters: set[asyncio.Task] = set()


def compact(summary: dict) -> str:
    phases = " ".join(f"{name}:{count}" for name, count in summary["statements"].items() if name != AFTER_RESPONSE)
    critical = summary["critical_path"]
    return (
        f"{phases or '-'} (critical {critical['statements']} statements, "
        f"{critical['round_trips']} round trips, {critical['side_lane_round_trips']} beside it)"
    )
