from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.core.agent.prompts import PROSE_NUDGE_INSTRUCTION, build_tool_call_messages
from app.core.agent.react_state import (
    FINISH_PROVIDER_UNAVAILABLE,
    FINISH_UNGROUNDED,
    MAX_PROSE_NUDGES,
    ReactState,
    _deps,
)
from app.llm.completion import _strip_thinking_tags

# Floor on one model call's timeout, so a nearly spent budget does not cancel it before the provider can answer.
MIN_LLM_TIMEOUT_SECONDS = 3.0


NUDGE_MIN_SECONDS = 8.0


SEARCH_TOOLS = ("search_kb", "search_kb_keyword")


def _search_came_back_empty(record: dict) -> bool:
    if record.get("tool_name") not in SEARCH_TOOLS:
        return False
    if not record.get("success"):
        return True
    data = record.get("result") or {}
    if not isinstance(data, dict):
        return False
    return bool(data.get("below_threshold")) or not data.get("chunks")


def consecutive_empty_searches(tool_calls: list[dict]) -> int:
    """Skips the speculative seed search, which is empty by design on a follow-up; only the model's own count."""
    count = 0
    for record in reversed(tool_calls or []):
        if record.get("speculative"):
            continue
        if not _search_came_back_empty(record):
            break
        count += 1
    return count


async def agent_node(state: ReactState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    budget = deps.budget

    status = budget.check()

    final_turn = status.remaining_calls <= 1

    direct = bool(deps.direct_answer) and not any(
        not call.get("speculative") for call in (state.get("tool_calls") or [])
    )
    if direct:
        deps.logger.info("Agent loop: direct answer — terminal tools only on the first call.")

    from app.config import get_settings

    empty_limit = max(1, int(get_settings().AGENT_EMPTY_SEARCH_LIMIT))
    only_seeds_so_far = all(call.get("speculative") for call in (state.get("tool_calls") or []))
    searches_dry = not final_turn and (
        consecutive_empty_searches(state.get("tool_calls") or []) >= empty_limit
        or (deps.seed_settles_search and only_seeds_so_far)
    )
    if searches_dry:
        deps.logger.info(
            "Agent loop: %d consecutive empty search(es) — terminal tools only.",
            empty_limit,
        )

    llm_messages = build_tool_call_messages(
        system_prompt=deps.system_prompt,
        query=deps.query,
        observations=state.get("observations") or None,
        final_turn=final_turn and not direct,
        searches_dry=searches_dry and not direct,
        direct=direct,
    )
    final_turn = final_turn or searches_dry or direct
    available_schemas = (
        deps.registry.list_terminal_schemas() if final_turn else deps.tool_schemas
    )
    if final_turn:
        deps.logger.info(
            "Agent loop final turn (%d/%d calls used) — terminal tools only.",
            budget.call_count, status.max_calls,
        )

    llm_response = await deps.call_llm(
        llm_messages,
        available_schemas,
        timeout_seconds=max(MIN_LLM_TIMEOUT_SECONDS, budget.remaining_seconds),
        temperature=deps.temperature,
        model=deps.model,
        **(
            {"tool_choice": "required"}
            if final_turn or get_settings().AGENT_REQUIRE_TOOL_CALL
            else {}
        ),
    )

    update: dict = {
        "tokens_used": state.get("tokens_used", 0) + llm_response.get("tokens_used", 0),
        "prompt_tokens": (
            state.get("prompt_tokens", 0) + llm_response.get("prompt_tokens", 0)
        ),
        "completion_tokens": (
            state.get("completion_tokens", 0) + llm_response.get("completion_tokens", 0)
        ),
    }

    if llm_response.get("finish_reason") == "error":
        deps.logger.error("LLM unavailable during agent loop — escalating.")
        return {
            **update,
            "finish": {
                "kind": FINISH_PROVIDER_UNAVAILABLE,
                "failure": llm_response.get("failure", ""),
                "model": llm_response.get("model", ""),
            },
        }

    requested_calls = extract_tool_calls(llm_response, logger=deps.logger)
    # Only a forced narrowing is enforced; on a direct turn a model that searches anyway gets the normal loop.
    update["offered_tools"] = [
        (schema.get("function") or {}).get("name", "") for schema in available_schemas
    ] if final_turn and not direct else []

    if not requested_calls:
        raw_text = extract_text(llm_response)
        nudges = state.get("nudges", 0)
        if (
            nudges < MAX_PROSE_NUDGES
            and not final_turn
            and not budget.check().exceeded
            and budget.remaining_seconds >= NUDGE_MIN_SECONDS
        ):
            deps.logger.warning(
                "LLM returned text without a tool call at iteration %d — asking "
                "once for a tool call instead: %r",
                budget.call_count, raw_text[:200] if raw_text else "",
            )
            observations = list(state.get("observations") or [])
            observations.append({"role": "assistant", "content": raw_text or ""})
            observations.append({"role": "user", "content": PROSE_NUDGE_INSTRUCTION})
            return {
                **update,
                "observations": observations,
                "nudges": nudges + 1,
                "requested_calls": [],
            }

        # Prose after the correction always escalates: an earlier search does not show this text came from it.
        prior_success = any(tc.get("success") for tc in state.get("tool_calls") or [])
        deps.logger.warning(
            "LLM returned text without a tool call at iteration %d "
            "(prior successful tool call: %s, corrections: %d) — escalating: %r",
            budget.call_count, prior_success, nudges, raw_text[:200] if raw_text else "",
        )
        return {
            **update,
            "finish": {
                "kind": FINISH_UNGROUNDED,
                "prose": (raw_text or "").strip(),
                "after_successful_tool_call": prior_success,
                "nudges": nudges,
            },
        }

    return {**update, "requested_calls": requested_calls}


def parse_tool_arguments(raw_args: Any) -> dict:
    """Malformed JSON becomes a salvaged query or an empty dict; schema validation then tells the model what to fix."""
    if isinstance(raw_args, dict):
        args = raw_args
    else:
        try:
            args = json.loads(raw_args or "{}")
        except json.JSONDecodeError:
            logging.getLogger(__name__).warning(
                "Could not parse tool call arguments: %r", raw_args
            )
            m = re.search(r'"query"\s*:\s*"([^"]*)', raw_args or "")
            args = {"query": m.group(1)} if m else {}

    if not isinstance(args, dict):
        logging.getLogger(__name__).warning(
            "Tool call arguments were not an object: %r", args
        )
        args = {}
    return args


def extract_tool_calls(
    llm_response: dict, logger: logging.Logger | None = None
) -> list[dict]:
    log = logger or logging.getLogger(__name__)
    calls = []
    for index, raw in enumerate(llm_response.get("tool_calls") or []):
        func = raw.get("function", {})
        name = func.get("name", "")
        if not name:
            log.warning("Skipping a tool call with no function name: %r", raw)
            continue
        calls.append({
            "id": raw.get("id") or f"call_{index}",
            "name": name,
            "arguments": parse_tool_arguments(func.get("arguments", "{}")),
        })
    return calls


def extract_text(llm_response: dict) -> str:
    content = llm_response.get("content") or ""
    return _strip_thinking_tags(content) if content else ""
