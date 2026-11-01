from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.config import get_settings
from app.core.agent import screening
from app.core.security.privacy import snapshot_domains
from app.db.transient import reraise_if_transient
from app.core.agent.budget import BudgetEnforcer
from app.core.agent.direct import (
    citations_in_seed,
    direct_answer_eligible,
    empty_seed_settles_search,
)
from app.core.agent.graph_state import NODE_AGENT_LOOP, AgentState, _runtime, replaying
from app.core.agent.loop import run_agent_loop
from app.core.agent.nodes import refusal_update
from app.core.agent.phases import emit_phase
from app.core.agent.policies import PolicyResult
from app.core.agent.tuning import effective_tuning, load_agent_tuning
from app.core.memory.schema import AgentMemory

logger = logging.getLogger(__name__)

def _screen_started(runtime: Any) -> bool:
    return isinstance(getattr(runtime, "_screen", None), asyncio.Future)


def _screen_entry(state: dict, reading: screening.Reading | None, refused: PolicyResult | None) -> dict:
    keyword_hit = (state.get("keyword_hit") or {}).get("policy_name")
    overruled = bool(keyword_hit and reading is not None and refused is None)
    if reading is None:
        reasoning = "The model gave no reading in time, so only the keyword check applied."
    else:
        reasoning = f"The model read the message as {reading.label}" + (
            f"; refused by {refused.policy_name}." if refused else "; answered."
        )
    if overruled:
        reasoning += f" It overruled the {keyword_hit} keyword match."
    return {
        "action": "screened",
        "reasoning": reasoning,
        "input_data": {"query": state.get("query")},
        "output_data": {
            **(reading.as_dict() if reading else {"label": None}),
            "blocked": refused is not None,
            "policy_applied": refused.policy_name if refused else None,
            "keyword_hit": keyword_hit,
            "overruled_keyword": overruled,
        },
        "policy_applied": refused.policy_name if refused else None,
        "duration_ms": reading.elapsed_ms if reading else 0,
    }


def _refused_by_screen(refused: PolicyResult, entries: list[dict]) -> dict:
    return {
        **refusal_update(refused),
        "halt": "blocked",
        "response_type": "blocked",
        "policy_result": refused.to_dict(),
        "escalation": None,
        "follow_up_question": None,
        "draft_answer": None,
        "trace_entries": entries,
    }


async def agent_loop(state: AgentState, config: RunnableConfig) -> dict:
    runtime = _runtime(config)
    settings = get_settings()
    entries = list(state.get("trace_entries") or [])

    # The screen often finishes during hydration, so a refusal costs no model call and no ticket.
    # A keyword hit waits for the reading, bounded by the screen's own timeout.
    screened = _screen_started(runtime)
    keyword_hit = state.get("keyword_hit")
    if screened and keyword_hit:
        reading = await runtime.screen()
    else:
        reading = runtime.screen_if_ready() if screened else None
    refused = screening.refusal(reading, state.get("guardrails"), keyword_hit)
    if refused is not None:
        return _refused_by_screen(refused, entries + [_screen_entry(state, reading, refused)])
    emit_phase(NODE_AGENT_LOOP)

    memory_dict = state.get("memory") or {}
    memory = AgentMemory(**memory_dict) if memory_dict else None

    effective_messages = state.get("messages") or (
        memory.active_messages if memory else []
    )

    learned_guidance, memory_ids = await _load_learned_guidance(
        runtime, state["agent_id"]
    )

    snapshot = state.get("agent_snapshot")
    if snapshot is not None:
        tuning = effective_tuning(
            snapshot.get("temperature"), snapshot.get("escalation_threshold"),
            snapshot.get("model"),
        )
        stored = snapshot.get("system_prompt")
        agent_instructions = stored.strip() if isinstance(stored, str) else ""
    else:
        tuning = await load_agent_tuning(
            runtime._db, user_id=state["user_id"], agent_id=state["agent_id"],
        )
        agent_instructions = None

    seed = state.get("seed_observation")
    tool_names = [schema.get("function", {}).get("name", "") for schema in runtime._registry.list_schemas()]
    direct = direct_answer_eligible(
        state["query"], seed,
        tool_names=tool_names,
        enabled=settings.AGENT_DIRECT_ANSWER,
        min_score=settings.AGENT_DIRECT_ANSWER_MIN_SCORE,
    )
    product_seed = state.get("product_seed")
    first_turn = not any(
        not (m.get("role") == "user" and (m.get("content") or "").strip() == state["query"].strip())
        for m in effective_messages
    )
    seed_settles = empty_seed_settles_search(
        state["query"], seed,
        first_turn=first_turn,
        returning_visitor=bool(memory and memory.recent_summaries),
        tool_names=tool_names,
        enabled=settings.AGENT_EMPTY_SEED_SETTLES,
    )

    # Load the reasoning effort configured for the model this agent will use.
    # None = column is NULL = server env default applies in request_options().
    _effective_model_id = (state.get("answer_model") or tuning.model or "").strip()
    _reasoning_effort: str | None = None
    if _effective_model_id and runtime._db is not None:
        try:
            _reasoning_effort = (
                await runtime._db.execute(
                    select(LLMModel.reasoning_effort).where(LLMModel.model_id == _effective_model_id)
                )
            ).scalar_one_or_none()
        except Exception:
            logger.warning(
                "Could not load reasoning_effort for model %r — using server default.",
                _effective_model_id,
            )

    async def run(direct_answer: bool) -> Any:
        budget = BudgetEnforcer()
        return await run_agent_loop(
            query=state["query"],
            user_id=state["user_id"],
            conversation_id=state["conversation_id"],
            messages=effective_messages,
            registry=runtime._registry,
            executor=runtime._executor,
            db=runtime._db,
            budget=budget,
            memory=memory,
            agent_id=state["agent_id"],
            learned_guidance=learned_guidance,
            temperature=tuning.temperature,
            model=state.get("answer_model") or tuning.model,
            agent_instructions=agent_instructions,
            seed=seed,
            extra_seeds=[s for s in (product_seed, state.get("order_seed")) if s] or None,
            seed_settles_search=seed_settles and not direct_answer,
            visitor_id=state.get("visitor_id"),
            direct_answer=direct_answer,
            business_domains=snapshot_domains(state),
            reasoning_effort=_reasoning_effort,
        )

    loop_result = await run(direct)
    direct_fell_back = False
    abandoned_tokens = abandoned_prompt = abandoned_completion = 0
    if direct and loop_result.response_type == "answer":
        data = (loop_result.terminal_result.data or {}) if loop_result.terminal_result else {}
        if not citations_in_seed(data.get("citations"), seed):
            logger.info("Direct answer cited outside the seed — running the full loop.")
            direct_fell_back = True
            abandoned_tokens = loop_result.tokens_used
            abandoned_prompt = loop_result.prompt_tokens
            abandoned_completion = loop_result.completion_tokens
            loop_result = await run(False)

    work: dict = {
        **state,
        "tool_calls": loop_result.tool_calls,
        "observations": loop_result.observations,
        "iteration_count": loop_result.iteration_count,
        "response_type": loop_result.response_type,
        "tokens_used": state.get("tokens_used", 0) + loop_result.tokens_used + abandoned_tokens,
        "prompt_tokens": state.get("prompt_tokens", 0) + loop_result.prompt_tokens + abandoned_prompt,
        "completion_tokens": (
            state.get("completion_tokens", 0) + loop_result.completion_tokens + abandoned_completion
        ),
    }
    runtime._apply_terminal_result(work, loop_result)

    entries.append({
        "action": "agent_loop",
        "reasoning": (
            f"Completed in {loop_result.iteration_count} iteration(s), "
            f"response_type={loop_result.response_type}"
        ),
        "input_data": {"query_length": len(state["query"])},
        "output_data": {
            "response_type": loop_result.response_type,
            "tool_calls_count": len(loop_result.tool_calls),
            "tools_used": [tc["tool_name"] for tc in loop_result.tool_calls],
            "budget_reason": loop_result.budget_reason,
            "path": "direct_fallback" if direct_fell_back else "direct" if direct else "loop",
        },
        "llm_tokens_used": loop_result.tokens_used,
        "duration_ms": int((time.time() - state.get("start_time", time.time())) * 1000),
    })

    carried = (
        "tool_calls", "observations", "iteration_count", "response_type",
        "tokens_used", "prompt_tokens", "completion_tokens",
        "answer", "citations", "confidence", "draft_answer",
        "escalation", "follow_up_question",
    )
    update = {key: work[key] for key in carried if key in work} | {
        "trace_entries": entries,
        "escalation_threshold": tuning.escalation_threshold,
        "memory_ids_included": memory_ids,
    }
    if screened:
        reading = await runtime.screen()
        refused = screening.refusal(reading, state.get("guardrails"), keyword_hit)
        entries.append(_screen_entry(state, reading, refused))
        if refused is not None:
            update |= _refused_by_screen(refused, entries)
    return update


async def _load_learned_guidance(runtime: Any, agent_id: str) -> tuple[str, list[str]]:
    from app.config import get_settings

    if not get_settings().AGENT_MEMORY_INJECTION_ENABLED:
        return "", []

    try:
        from app.core.cache.layer import cached_json, guidance_key
        from app.core.memory.store import active_for_prompt, render_for_prompt

        async def read() -> dict:
            entries, dropped = await active_for_prompt(runtime._db, agent_id)
            if dropped:
                logger.info(
                    "Agent %s: %d memory entries dropped for context budget.", agent_id, dropped
                )
            return {
                "text": render_for_prompt(entries) if entries else "",
                "ids": [str(e.id) for e in entries],
            }

        # Replays skip the cache: a rule staged in a savepoint must never reach live customers through it.
        if replaying(runtime):
            fresh = await read()
            return str(fresh.get("text") or ""), list(fresh.get("ids") or [])

        cached = await cached_json(guidance_key(agent_id), ttl=60, compute=read)
        return str(cached.get("text") or ""), list(cached.get("ids") or [])
    except Exception as exc:
        reraise_if_transient(exc)
        logger.exception(
            "Could not load learned guidance for agent %s — answering without it.", agent_id
        )
        return "", []
