from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.core.agent.phases import (
    PHASE_HYDRATE,
    PHASE_PERSIST,
    PHASE_VERIFY,
    PhaseEvent,
    PhaseRecorder,
    current_recorder,
    tool_phase,
)
from app.core.agent.public_sources import (
    KIND_KB,
    SEARCH_TOOLS,
    names,
    order_numbers,
    product_names,
    public_citations,
    ran_ok,
)
from app.core.observability.rag_stages import STAGE_HYBRID_SEARCH

if TYPE_CHECKING:
    from app.core.chat.service import ChatOutcome

logger = logging.getLogger(__name__)

DONE, CHECK, ERROR = "done", "check", "error"

SEARCH = tool_phase("search_kb")
_STORE_DOWN = "Couldn't reach the store"

# done: ran and found something; none: ran and found nothing; failed: did not run through.
# A phase with no entry never becomes a step, so a new tool cannot invent words for the visitor.
STEP_TEXT: dict[str, dict[str, str]] = {
    SEARCH: {"done": "Searched the help docs · {matches}", "failed": "Couldn't search the help docs"},
    tool_phase("shopify_get_order"): {
        "done": "Checked {orders}", "none": "Looked for your order · no match", "failed": _STORE_DOWN,
    },
    tool_phase("shopify_search_products"): {
        "done": "Checked price and stock for {products}", "none": "Looked for that product · no match",
        "failed": _STORE_DOWN,
    },
    tool_phase("shopify_get_customer"): {
        "done": "Looked up your account", "none": "Looked up your account · no match", "failed": _STORE_DOWN,
    },
    tool_phase("get_customer_profile"): {
        "done": "Looked up your details", "failed": "Couldn't look up your details",
    },
    tool_phase("get_past_conversations"): {
        "done": "Read your earlier conversations", "none": "Looked for earlier conversations · none yet",
        "failed": "Couldn't load your earlier conversations",
    },
    PHASE_VERIFY: {
        "verified": "Verified against {sources}", "done": "Checked the answer",
        "failed": "Couldn't verify the answer",
    },
}
RECOVERED = "{failed}; answered from the help docs"
# Public id of each step, so a live step and the final list update one row; never a tool name.
STEP_IDS: dict[str, str] = {
    SEARCH: "docs",
    tool_phase("shopify_get_order"): "order",
    tool_phase("shopify_search_products"): "products",
    tool_phase("shopify_get_customer"): "account",
    tool_phase("get_customer_profile"): "details",
    tool_phase("get_past_conversations"): "history",
    PHASE_VERIFY: "check",
}


@dataclass
class RunStep:
    phase: str  # never leaves the server
    label: str
    kind: str
    count: int = 1
    at_ms: int | None = None
    ms: int | None = None

    def public(self) -> dict:
        step: dict = {"id": STEP_IDS[self.phase], "label": self.label, "kind": self.kind}
        if self.count > 1:
            step["count"] = self.count
        if self.at_ms is not None:
            step["at_ms"] = self.at_ms
        if self.ms is not None:
            step["ms"] = self.ms
        return step


def _plural(n: int, one: str, many: str) -> str:
    return f"no {many}" if n == 0 else f"1 {one}" if n == 1 else f"{n} {many}"


def _key(tool_name: str) -> str:
    return SEARCH if tool_name in SEARCH_TOOLS else tool_phase(tool_name)


def _matches(calls: list[dict]) -> int:
    return len({
        str(chunk.get("chunk_id"))
        for call in calls if ran_ok(call) and isinstance(call.get("result"), dict)
        for chunk in call["result"].get("chunks") or [] if isinstance(chunk, dict) and chunk.get("chunk_id")
    })


def _tool_label(key: str, calls: list[dict], *, answered_from_docs: bool) -> tuple[str, str] | None:
    words = STEP_TEXT[key]
    ran = [call for call in calls if ran_ok(call)]
    if not ran:
        failed = words["failed"]
        recovered = failed == _STORE_DOWN and answered_from_docs
        return (RECOVERED.format(failed=failed) if recovered else failed), ERROR
    if key == SEARCH:
        return words["done"].format(matches=_plural(_matches(ran), "match", "matches")), DONE
    results = [call.get("result") if isinstance(call.get("result"), dict) else {} for call in ran]
    # The tool asked for an email and order number first: nothing was checked yet.
    if all(result.get("identity_verification_required") for result in results):
        return None
    if not any(result.get("found", True) for result in results):
        return words.get("none", words["done"]), DONE
    numbers, products = order_numbers(ran), product_names(ran)
    orders = f"{'orders' if len(numbers) > 1 else 'order'} {names(numbers)}" if numbers else "your order"
    return words["done"].format(orders=orders, products=names(products) or "the products"), DONE


def _first_at(first: dict[str, int], phases: list[str]) -> int | None:
    times = [first[phase] for phase in phases if phase in first]
    return min(times) if times else None


def _first_seen(timeline: list[PhaseEvent]) -> dict[str, int]:
    first: dict[str, int] = {}
    for event in timeline:
        first.setdefault(event.phase, event.at_ms)
    return first


def _groups(calls: list) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for call in calls or []:
        if isinstance(call, dict) and not call.get("refused") and _key(str(call.get("tool_name") or "")) in STEP_TEXT:
            groups.setdefault(_key(str(call["tool_name"])), []).append(call)
    return groups


def _tool_step(key: str, calls: list[dict], first: dict[str, int], *, answered_from_docs: bool) -> RunStep | None:
    described = _tool_label(key, calls, answered_from_docs=answered_from_docs)
    if described is None:
        return None
    phases = [tool_phase(name) for name in SEARCH_TOOLS] + [STAGE_HYBRID_SEARCH] if key == SEARCH else [key]
    # A seeded call ran during hydration, before the model was asked.
    if any(call.get("speculative") for call in calls):
        phases.append(PHASE_HYDRATE)
    took = sum(int(call.get("duration_ms") or 0) for call in calls)
    return RunStep(key, *described, count=len(calls), at_ms=_first_at(first, phases), ms=took or None)


def _verify_step(first: dict[str, int], outcome: ChatOutcome, sources: int, end_ms: int) -> RunStep | None:
    if PHASE_VERIFY not in first:
        return None
    words = STEP_TEXT[PHASE_VERIFY]
    if outcome.response_type == "answer":
        verified = outcome.faithfulness_verdict == "FAITHFUL" and sources
        label = words["verified"].format(sources=_plural(sources, "source", "sources")) if verified else words["done"]
        kind = CHECK
    elif outcome.response_type == "escalate" and outcome.faithfulness_verdict == "UNFAITHFUL":
        label, kind = words["failed"], ERROR
    else:
        return None
    at = first[PHASE_VERIFY]
    end = first.get(PHASE_PERSIST, end_ms)
    return RunStep(PHASE_VERIFY, label, kind, at_ms=at, ms=end - at if end >= at else None)


def build_steps(timeline: list[PhaseEvent], outcome: ChatOutcome, *, end_ms: int) -> list[RunStep]:
    first = _first_seen(timeline)
    sources = public_citations(outcome)
    kb_cited = outcome.response_type == "answer" and any(source["kind"] == KIND_KB for source in sources)
    steps = [
        step for key, calls in _groups(outcome.tool_calls).items()
        if (step := _tool_step(key, calls, first, answered_from_docs=kb_cited)) is not None
    ]

    check = _verify_step(first, outcome, len(sources) if outcome.response_type == "answer" else 0, end_ms)
    if check is not None:
        steps.append(check)
    steps.sort(key=lambda step: (step.at_ms is None, step.at_ms or 0))
    return steps


def announce(calls: list, tool_name: str | None = None) -> None:
    """Sends a finished call's step live; a live failure says only what failed, as the answer is not known yet."""
    recorder = current_recorder()
    if recorder is None or not recorder.streams_drafts:
        return
    try:
        groups = _groups(calls)
        first = _first_seen(recorder.timeline)
        for key in [_key(tool_name)] if tool_name else list(groups):
            step = _tool_step(key, groups[key], first, answered_from_docs=False) if key in groups else None
            if step is not None:
                recorder.step({**step.public(), "live": True})
    except Exception:  # noqa: BLE001 — a live step must never cost the answer
        logger.exception("Could not send a step while the run went on.")


def run_steps(recorder: PhaseRecorder, outcome: ChatOutcome) -> list[dict]:
    try:
        return [step.public() for step in build_steps(recorder.timeline, outcome, end_ms=recorder.elapsed_ms())]
    except Exception:  # noqa: BLE001 — the steps must never cost the answer
        logger.exception("Could not build the steps for this reply.")
        return []
