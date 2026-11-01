from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from langgraph.errors import GraphRecursionError

from app.core.agent.safety_record import REJECTED_DRAFT_CHARS
from app.config import get_settings
from app.core.account.timezone import account_timezone
from app.core.agent.budget import BudgetEnforcer
from app.core.agent.handoff import NO_RESULT, PROVIDER_UNAVAILABLE, UNGROUNDED_REPLY
from app.core.agent.instructions import load_agent_instructions
from app.core.agent.llm_call import FAILURE_CONTEXT, FAILURE_CREDENTIALS, FAILURE_MODEL, _call_llm_with_tools
from app.core.agent.prompts import build_system_prompt
from app.core.agent.react import REACT_GRAPH, recursion_limit_for
from app.core.agent.steps import announce
from app.core.agent.react_state import (
    DEPS_KEY,
    FINISH_PROVIDER_UNAVAILABLE,
    FINISH_TERMINAL_TOOL,
    ReactDeps,
    seeded_state,
)
from app.core.agent.tuning import clamp_temperature
from app.tools.base import ToolContext, ToolResult
from app.tools.registry import ToolExecutor, ToolRegistry

if TYPE_CHECKING:
    from app.core.memory.schema import AgentMemory

logger = logging.getLogger(__name__)
UNGROUNDED_FALLBACK_MESSAGE = (
    "I want to make sure you get accurate information. "
    "Let me connect you with our support team."
)



@dataclass
class LoopResult:
    response_type: str
    terminal_result: ToolResult | None
    tool_calls: list[dict]
    observations: list[dict]
    iteration_count: int
    budget_reason: str = ""
    tokens_used: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


async def _call_model_releasing(db: Any, *args, reasoning_effort: str | None = None, **kwargs) -> dict:
    from app.db.base import release_connection_for_model_call

    await release_connection_for_model_call(db)
    return await _call_llm_with_tools(*args, reasoning_effort=reasoning_effort, **kwargs)


async def run_agent_loop(
    query: str,
    user_id: str,
    agent_id: str,
    conversation_id: str,
    messages: list[dict],
    registry: ToolRegistry,
    executor: ToolExecutor,
    db: Any,
    budget: BudgetEnforcer | None = None,
    learned_guidance: str = "",
    memory: AgentMemory | None = None,
    temperature: float | None = None,
    model: str | None = None,
    agent_instructions: str | None = None,
    seed: dict | None = None,
    visitor_id: str | None = None,
    direct_answer: bool = False,
    extra_seeds: list[dict] | None = None,
    seed_settles_search: bool = False,
    business_domains: tuple[str, ...] = (),
    reasoning_effort: str | None = None,
) -> LoopResult:
    budget = budget or BudgetEnforcer()
    tool_context = ToolContext(
        user_id=user_id,
        conversation_id=conversation_id,
        agent_id=agent_id,
        db=db,
        customer_query=query,
        visitor_id=visitor_id,
        business_domains=business_domains,
    )

    if agent_instructions is None:
        agent_instructions = await load_agent_instructions(
            db, user_id=user_id, agent_id=agent_id,
        )
    system_prompt = build_system_prompt(
        registry, messages, memory,
        learned_guidance=learned_guidance,
        agent_instructions=agent_instructions,
        timezone=await account_timezone(db, user_id),
    )

    deps = ReactDeps(
        budget=budget,
        registry=registry,
        executor=executor,
        tool_context=tool_context,
        query=query,
        system_prompt=system_prompt,
        tool_schemas=registry.list_schemas(),
        call_llm=lambda *a, **kw: _call_model_releasing(db, *a, reasoning_effort=reasoning_effort, **kw),
        temperature=(
            get_settings().AGENT_TOOL_CHOICE_TEMPERATURE
            if temperature is None else clamp_temperature(temperature)
        ),
        model=(model or "").strip(),
        execute_all_tool_calls=lambda: get_settings().AGENT_EXECUTE_ALL_TOOL_CALLS,
        direct_answer=bool(direct_answer and seed),
        seed_settles_search=bool(seed_settles_search and seed),
        logger=logger,
        reasoning_effort=reasoning_effort,
    )

    config = {
        "configurable": {DEPS_KEY: deps},
        "recursion_limit": recursion_limit_for(budget.check().max_calls),
    }

    state = seeded_state(seed, budget, extra_seeds)
    announce(state["tool_calls"])
    try:
        final_state = await REACT_GRAPH.ainvoke(state, config)
    except GraphRecursionError:
        logger.exception(
            "ReAct sub-graph hit its superstep ceiling before the budget did."
        )
        return _escalation_result(
            reason="The agent could not formulate a grounded answer.",
            tool_calls=[],
            observations=[],
            iteration_count=budget.call_count,
            tokens_used=0,
            reason_code=NO_RESULT,
        )

    return _result_from_state(final_state, budget)


def _result_from_state(state: dict, budget: BudgetEnforcer) -> LoopResult:
    common = {
        "tool_calls": state.get("tool_calls") or [],
        "observations": state.get("observations") or [],
        "iteration_count": budget.call_count,
        "tokens_used": state.get("tokens_used", 0),
        "prompt_tokens": state.get("prompt_tokens", 0),
        "completion_tokens": state.get("completion_tokens", 0),
    }
    finish = state.get("finish")

    if finish is None:
        status = budget.check()
        return LoopResult(
            response_type="budget_exceeded",
            terminal_result=None,
            budget_reason=status.reason,
            **common,
        )

    kind = finish["kind"]

    if kind == FINISH_TERMINAL_TOOL:
        response_type = _infer_response_type(finish["tool_name"])
        logger.info(
            "Agent loop finished: type=%s iterations=%d tokens=%d",
            response_type, budget.call_count, common["tokens_used"],
        )
        return LoopResult(
            response_type=response_type,
            terminal_result=finish["result"],
            **common,
        )

    if kind == FINISH_PROVIDER_UNAVAILABLE:
        reason = _provider_failure_reason(
            finish.get("failure", ""), finish.get("model", "")
        )
        reason_code = PROVIDER_UNAVAILABLE
    else:
        reason = "The agent could not formulate a grounded answer."
        reason_code = UNGROUNDED_REPLY
    return _escalation_result(
        reason=reason,
        reason_code=reason_code,
        rejected_draft=finish.get("prose", ""),
        prose_corrections=finish.get("nudges", 0),
        **common,
    )


def _provider_failure_reason(failure: str, model: str) -> str:
    if failure == FAILURE_MODEL:
        named = model or "the configured model"
        return (
            f"The model this agent is set to use ({named}) was rejected by the "
            f"provider, so no answer could be generated. Choose a different "
            f"model in the agent's settings."
        )
    if failure == FAILURE_CONTEXT:
        return (
            "This conversation has grown too long for the model to read in one "
            "turn, so no answer could be generated. Starting a new conversation "
            "will resolve it."
        )
    if failure == FAILURE_CREDENTIALS:
        # Deliberately vague: a merchant has no key and must not learn a provider or spending limit exists.
        return (
            "The assistant's language model was unavailable for this answer. "
            "This is a platform-side fault, not a setting on this agent — the "
            "platform team has been alerted, and the customer was told we will "
            "follow up."
        )
    return "The language model provider was unavailable."


def _escalation_result(
    reason: str,
    tool_calls: list[dict],
    observations: list[dict],
    iteration_count: int,
    tokens_used: int,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    rejected_draft: str = "",
    prose_corrections: int = 0,
    reason_code: str = "",
) -> LoopResult:
    return LoopResult(
        response_type="escalate",
        terminal_result=ToolResult(
            success=False,
            error=reason,
            data={
                "response_type": "escalate",
                "reason": reason,
                "message": UNGROUNDED_FALLBACK_MESSAGE,
                **({"reason_code": reason_code} if reason_code else {}),
                **({"rejected_draft": rejected_draft[:REJECTED_DRAFT_CHARS]}
                   if rejected_draft else {}),
                **({"prose_corrections": prose_corrections} if prose_corrections else {}),
            },
            is_terminal=True,
        ),
        tool_calls=tool_calls,
        observations=observations,
        iteration_count=iteration_count,
        tokens_used=tokens_used,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def _infer_response_type(tool_name: str) -> str:
    return {
        "submit_answer": "answer",
        "ask_clarification": "clarify",
        "escalate_to_human": "escalate",
    }.get(tool_name, "escalate")
