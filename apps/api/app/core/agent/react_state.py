from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypedDict

from langchain_core.runnables import RunnableConfig

if TYPE_CHECKING:
    from app.core.agent.budget import BudgetEnforcer
    from app.tools.base import ToolContext
    from app.tools.registry import ToolExecutor, ToolRegistry


DEPS_KEY = "react_deps"


# One correction only: a model that ignores it will not comply later, and each call costs 15-40 s.
MAX_PROSE_NUDGES = 1


class ReactState(TypedDict, total=False):
    tool_calls: list[dict]
    observations: list[dict]
    tokens_used: int
    prompt_tokens: int
    completion_tokens: int
    requested_calls: list[dict]
    offered_tools: list[str]
    nudges: int
    finish: dict | None


@dataclass(frozen=True)
class ReactDeps:
    budget: BudgetEnforcer
    registry: ToolRegistry
    executor: ToolExecutor
    tool_context: ToolContext
    query: str
    system_prompt: str
    tool_schemas: list[dict]
    call_llm: Callable[..., Awaitable[dict]]
    temperature: float
    model: str
    execute_all_tool_calls: Callable[[], bool]
    logger: logging.Logger
    direct_answer: bool = False
    seed_settles_search: bool = False
    # Per-model reasoning effort loaded from LLMModel.reasoning_effort.
    # Passed verbatim to request_options(); None = server env default applies.
    reasoning_effort: str | None = None


def initial_state() -> ReactState:
    return {
        "tool_calls": [],
        "observations": [],
        "tokens_used": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "requested_calls": [],
        "nudges": 0,
        "finish": None,
    }


SEED_CALL_ID = "call_seed"


def seeded_state(
    seed: dict | None, budget: BudgetEnforcer, extra_seeds: list[dict] | None = None,
) -> ReactState:
    state = initial_state()
    for index, observation in enumerate([s for s in (seed, *(extra_seeds or [])) if s]):
        call_id = SEED_CALL_ID if index == 0 else f"{SEED_CALL_ID}_{index}"
        tool_name = observation.get("tool_name") or "search_kb"
        arguments = observation.get("arguments") or {}
        success = bool(observation.get("success"))
        data = observation.get("data") or {}
        budget.record_call()
        state["tool_calls"].append({
            "tool_name": tool_name,
            "arguments": arguments,
            "result": data,
            "success": success,
            "error": observation.get("error"),
            "duration_ms": observation.get("duration_ms", 0),
            "is_terminal": False,
            "iteration": budget.call_count,
            "speculative": True,
        })
        state["observations"].extend([
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": call_id,
                    "type": "function",
                    "function": {"name": tool_name, "arguments": json.dumps(arguments)},
                }],
            },
            {
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps(for_the_model(data) if success else {"error": observation.get("error")}),
            },
        ])
    return state


_NOT_FOR_THE_MODEL = frozenset({
    "rag_stages", "conflicting_sources", "query_used", "conflict_severity", "chunk_sources",
})


def for_the_model(data: Any) -> Any:
    if not isinstance(data, dict):
        return data
    return {key: value for key, value in data.items() if key not in _NOT_FOR_THE_MODEL}


def _deps(config: RunnableConfig) -> ReactDeps:
    return config["configurable"][DEPS_KEY]


FINISH_TERMINAL_TOOL = "terminal_tool"
FINISH_UNGROUNDED = "ungrounded"
FINISH_PROVIDER_UNAVAILABLE = "provider_unavailable"
