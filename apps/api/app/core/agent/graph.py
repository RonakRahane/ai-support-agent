from __future__ import annotations

import asyncio
import logging
import time

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.config import get_settings
from app.core.agent.direct import seed_top_score
from app.core.agent.graph_agent_loop import agent_loop
from app.core.agent.graph_preflight import preflight
from app.core.agent.graph_state import (
    AgentState,
    NODE_AGENT_LOOP,
    NODE_HYDRATE,
    NODE_PERSIST,
    NODE_PREFLIGHT,
    NODE_VERIFY,
    _runtime,
    replaying,
)
from app.core.agent.phases import emit_phase

logger = logging.getLogger(__name__)


async def hydrate(state: AgentState, config: RunnableConfig) -> dict:
    emit_phase(NODE_HYDRATE)
    runtime = _runtime(config)
    work: dict = {**state, "trace_entries": list(state.get("trace_entries") or [])}

    open_side = getattr(runtime, "open_hydration_session", None)
    side = await open_side() if open_side is not None else None

    try:
        hydrate_memory = runtime._hydrate(
            work,
            state["user_id"],
            state["agent_id"],
            state["conversation_id"],
            state.get("visitor_id"),
            **({"side": side} if side is not None else {}),
        )

        # Concurrent only on a private session: one AsyncSession cannot serve two coroutines at once,
        # which is also why the product search runs after the gather.
        if side is not None:
            memory, seed = await asyncio.gather(
                hydrate_memory, runtime.speculative_search(state),
            )
        else:
            memory = await hydrate_memory
            seed = await runtime.speculative_search(state)
    finally:
        if side is not None:
            await side.close()

    product_seed = None
    open_products = getattr(runtime, "speculative_product_search", None)
    if open_products is not None and seed_top_score(seed) < get_settings().AGENT_DIRECT_ANSWER_MIN_SCORE:
        product_seed = await open_products(state)
    open_order = getattr(runtime, "speculative_order_lookup", None)
    order_seed = await open_order(state) if open_order is not None else None

    update: dict = {
        "memory": work.get("memory") or ({} if memory is None else memory.model_dump()),
        "trace_entries": work["trace_entries"],
    }
    if seed is not None:
        update["seed_observation"] = seed
    if product_seed is not None:
        update["product_seed"] = product_seed
    if order_seed is not None:
        update["order_seed"] = order_seed
    return update


async def verify(state: AgentState, config: RunnableConfig) -> dict:
    if state.get("halt") == "blocked":
        # The screen's fixed refusal replaced the answer, so there is nothing to verify.
        return {}
    emit_phase(NODE_VERIFY)
    runtime = _runtime(config)
    work: dict = {**state, "trace_entries": list(state.get("trace_entries") or [])}

    await runtime._verify(work, get_settings())

    if work.get("response_type") == "escalate" and hasattr(runtime, "_finalise_handoff"):
        await runtime._finalise_handoff(work)
    elif work.get("response_type") == "answer" and hasattr(runtime, "_honour_promised_handoff"):
        await runtime._honour_promised_handoff(work)

    # Only these keys leave verify: anything the safety buffer sets must be listed here or it is lost.
    return {
        key: work[key]
        for key in (
            "answer", "citations", "response_type", "confidence",
            "verification_passed", "faithfulness_verdict", "trace_entries",
            "escalation", "verification",
        )
        if key in work
    }


async def persist(state: AgentState, config: RunnableConfig) -> dict:
    emit_phase(NODE_PERSIST)
    runtime = _runtime(config)
    entries = list(state.get("trace_entries") or [])

    defer = (
        (get_settings().AGENT_PERSIST_AFTER_RESPONSE or replaying(runtime))
        and getattr(runtime, "has_real_session", lambda: False)()
    )
    after_response = defer and not replaying(runtime) and state.get("halt") != "blocked"

    if after_response and hasattr(runtime, "classification_if_ready"):
        classified = runtime.classification_if_ready()
    elif hasattr(runtime, "classification"):
        classified = await runtime.classification()
    else:
        classified = {}
    classification_pending = classified is None
    classified = classified or {}
    classification = classified.get("classification") or state.get("classification") or {}
    entries.extend(classified.get("trace_entries") or [])

    work: dict = {**state, "classification": classification, "trace_entries": entries}
    outcome = state.get("halt") or state.get("response_type") or "unknown"

    update: dict = {"classification": classification, "trace_entries": entries}
    if state.get("halt") == "blocked" and hasattr(runtime, "_ticket_for_guardrail_block"):
        await runtime._ticket_for_guardrail_block(work)
    elif state.get("halt") == "escalate" and hasattr(runtime, "_file_handoff"):
        await runtime._file_handoff(work)
    for key in ("answer", "escalation"):
        if key in work and work[key] != state.get(key):
            update[key] = work[key]
    # Wall time ends when the answer is final, not when a deferred write lands.
    finished_at = time.time()
    work["finished_at"] = finished_at
    update["finished_at"] = finished_at
    if defer:
        # Audit writes run after the request transaction commits.
        # A replay always defers: its savepoint is rolled back, which would erase the run row and its credit.
        update["deferred_persist"] = True
        if classification_pending:
            update["classification_pending"] = True
    else:
        await runtime._persist(work, outcome)

    memory_ids = state.get("memory_ids_included") or []
    if memory_ids:
        from app.core.memory.store import record_inclusion

        try:
            await record_inclusion(runtime._db, memory_ids, agent_id=state["agent_id"])
        except Exception:  # noqa: BLE001 — bookkeeping must not fail a delivered answer
            logger.exception("Could not record memory inclusion for agent %s.", state["agent_id"])

    return update


def _route_after_preflight(state: AgentState) -> str:
    return NODE_PERSIST if state.get("halt") else NODE_HYDRATE


def build_agent_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node(NODE_PREFLIGHT, preflight)
    builder.add_node(NODE_HYDRATE, hydrate)
    builder.add_node(NODE_AGENT_LOOP, agent_loop)
    builder.add_node(NODE_VERIFY, verify)
    builder.add_node(NODE_PERSIST, persist)

    builder.add_edge(START, NODE_PREFLIGHT)
    builder.add_conditional_edges(
        NODE_PREFLIGHT,
        _route_after_preflight,
        {NODE_HYDRATE: NODE_HYDRATE, NODE_PERSIST: NODE_PERSIST},
    )
    builder.add_edge(NODE_HYDRATE, NODE_AGENT_LOOP)
    builder.add_edge(NODE_AGENT_LOOP, NODE_VERIFY)
    builder.add_edge(NODE_VERIFY, NODE_PERSIST)
    builder.add_edge(NODE_PERSIST, END)

    return builder


AGENT_GRAPH = build_agent_graph().compile()
