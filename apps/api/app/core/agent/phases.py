from __future__ import annotations

import asyncio
import contextvars
import time
from dataclasses import dataclass

PHASE_RECEIVED = "received"
PHASE_PREFLIGHT = "preflight"
PHASE_HYDRATE = "hydrate"
PHASE_AGENT_LOOP = "agent_loop"
PHASE_VERIFY = "verify"
PHASE_PERSIST = "persist"

TOOL_PREFIX = "tool:"


def tool_phase(tool_name: str) -> str:
    return f"{TOOL_PREFIX}{tool_name}"


# None or a missing key: recorded but never shown, so a new step cannot invent customer-facing text.
PHASE_TEXT: dict[str, str | None] = {
    PHASE_RECEIVED: "Looking into your question…",
    PHASE_PREFLIGHT: "Looking into your question…",
    PHASE_HYDRATE: None,
    PHASE_AGENT_LOOP: "Finding the right details for you…",
    PHASE_VERIFY: "Almost ready with your answer…",
    PHASE_PERSIST: None,
    tool_phase("search_kb"): "Checking store policies and guides…",
    tool_phase("search_kb_keyword"): "Checking store policies and guides…",
    tool_phase("get_past_conversations"): "Reviewing recent conversation details…",
    tool_phase("get_customer_profile"): "Finding your account details…",
    tool_phase("shopify_get_order"): "Looking up your order details…",
    tool_phase("shopify_search_products"): "Checking products and stock in our store…",
    tool_phase("shopify_get_customer"): "Finding your account details…",
    tool_phase("submit_answer"): None,
    tool_phase("ask_clarification"): None,
    tool_phase("escalate_to_human"): None,
    "s1_hybrid_search": None,
    "s2_relevance_gate": "Checking sources…",
    "s3_rerank": None,
    "s4_compression": "Reading the relevant parts…",
    "s5_citations": None,
    "s6_faithfulness": None,
    "s7_conflict": "Making sure the sources agree…",
}


@dataclass(frozen=True)
class PhaseEvent:
    phase: str
    at_ms: int
    text: str | None = None


@dataclass(frozen=True)
class DraftEvent:
    """The whole draft so far, not a delta; it is unverified and the final answer replaces it."""

    text: str
    at_ms: int


@dataclass(frozen=True)
class StepEvent:
    step: dict
    at_ms: int


class PhaseRecorder:
    def __init__(
        self,
        *,
        stream: bool = False,
        clock=time.perf_counter,
        measured_from: str = "runtime_entry",
    ) -> None:
        self.measured_from = measured_from
        self._clock = clock
        self._t0 = clock()
        self._timeline: list[PhaseEvent] = []
        self._last_status: str | None = None
        self._queue: asyncio.Queue | None = asyncio.Queue() if stream else None
        self._closed = False
        self.first_visible_ms: int | None = None
        self.first_token_ms: int | None = None
        self.first_draft_ms: int | None = None
        self._holding = False
        self._held: str | None = None
        self._held_steps: dict[str, dict] = {}
        self._dropped = False
        self._loop: asyncio.AbstractEventLoop | None = None
        if stream:
            try:
                self._loop = asyncio.get_running_loop()
            except RuntimeError:
                self._loop = None

    @property
    def started_at(self) -> float:
        return self._t0

    def elapsed_ms(self) -> int:
        return int((self._clock() - self._t0) * 1000)

    def emit(self, phase: str) -> None:
        if self._timeline and self._timeline[-1].phase == phase:
            return

        text = PHASE_TEXT.get(phase)
        event = PhaseEvent(phase=phase, at_ms=self.elapsed_ms(), text=text)
        self._timeline.append(event)

        if text is None:
            return
        if self.first_visible_ms is None:
            self.first_visible_ms = event.at_ms
        if self._queue is not None and not self._closed and text != self._last_status:
            self._last_status = text
            self._queue.put_nowait(event)

    def mark_token(self) -> int:
        self.first_token_ms = self.elapsed_ms()
        return self.first_token_ms

    @property
    def streams_drafts(self) -> bool:
        return self._queue is not None and not self._closed

    def hold_drafts(self) -> None:
        """Holds drafts (newest only) until release_drafts(), while the message is still being screened."""
        self._holding = True

    def release_drafts(self, *, show: bool) -> None:
        """show=False drops the held draft, steps and every later one, because the message was refused."""
        held, self._held = self._held, None
        steps, self._held_steps = list(self._held_steps.values()), {}
        self._holding = False
        if not show:
            self._dropped = True
            return
        for step in steps:
            self.step(step)
        if held:
            self.draft(held)

    def draft(self, text: str) -> None:
        if self._queue is None or self._closed or not text or self._dropped:
            return
        if self._holding:
            self._held = text
            return
        event = DraftEvent(text=text, at_ms=self.elapsed_ms())
        if self.first_draft_ms is None:
            self.first_draft_ms = event.at_ms
            if self.first_visible_ms is None:
                self.first_visible_ms = event.at_ms
        self._queue.put_nowait(event)

    def step(self, step: dict) -> None:
        if self._queue is None or self._closed or self._dropped:
            return
        if self._holding:
            self._held_steps[str(step.get("id"))] = step
            return
        self._queue.put_nowait(StepEvent(step=step, at_ms=self.elapsed_ms()))

    def draft_threadsafe(self, text: str) -> None:
        if self._loop is None or self._queue is None or self._closed:
            return
        self._loop.call_soon_threadsafe(self.draft, text)

    @property
    def timeline(self) -> list[PhaseEvent]:
        return list(self._timeline)

    def phases_run(self) -> list[str]:
        return [event.phase for event in self._timeline]

    def strings_shown(self) -> list[str]:
        return [e.text for e in self._timeline if e.text is not None]

    def to_dict(self) -> dict:
        return {
            "measured_from": self.measured_from,
            "first_visible_ms": self.first_visible_ms,
            "first_draft_ms": self.first_draft_ms,
            "first_token_ms": self.first_token_ms,
            "phases": [
                {"phase": e.phase, "at_ms": e.at_ms, "text": e.text}
                for e in self._timeline
            ],
        }

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._queue is not None:
            self._queue.put_nowait(_SENTINEL)

    async def events(self):
        if self._queue is None:
            return
        while True:
            event = await self._queue.get()
            if event is _SENTINEL:
                return
            yield event


_SENTINEL = object()

_recorder: contextvars.ContextVar[PhaseRecorder | None] = contextvars.ContextVar(
    "agent_phase_recorder", default=None
)


def current_recorder() -> PhaseRecorder | None:
    return _recorder.get()


def emit_phase(phase: str) -> None:
    """Call this beside the work it announces: that adjacency keeps progress text truthful."""
    recorder = _recorder.get()
    if recorder is not None:
        recorder.emit(phase)


async def with_recorder(recorder: PhaseRecorder, coro):
    """Binds inside the task's own context, so the recorder cannot leak into whatever runs next."""
    token = _recorder.set(recorder)
    try:
        return await coro
    finally:
        _recorder.reset(token)
