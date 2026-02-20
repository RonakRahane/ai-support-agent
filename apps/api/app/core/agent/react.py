from __future__ import annotations

import json

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.core.agent.phases import emit_phase, tool_phase
from app.core.agent.react_agent import agent_node
from app.core.agent.react_state import FINISH_TERMINAL_TOOL, MAX_PROSE_NUDGES, ReactState, _deps, for_the_model
from app.core.agent.steps import announce
from app.tools.base import ToolResult

NODE_AGENT = "agent"
NODE_TOOLS = "tools"


async def tools_node(state: ReactState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    budget = deps.budget
    log = deps.logger

    requested_calls = state.get("requested_calls") or []
    tool_call_records = list(state.get("tool_calls") or [])
    observation_messages = list(state.get("observations") or [])

    calls_to_run = (
        requested_calls if deps.execute_all_tool_calls() else requested_calls[:1]
    )
    if len(calls_to_run) < len(requested_calls):
        log.info(
            "Model requested %d tool calls; executing the first only "
            "(AGENT_EXECUTE_ALL_TOOL_CALLS is off). Not run: %s",
            len(requested_calls),
            [c["name"] for c in requested_calls[len(calls_to_run):]],
        )

    executed: list[dict] = []
    terminal_result: ToolResult | None = None
    terminal_tool_name = ""

    for call in calls_to_run:
        status = budget.check()
        if status.exceeded:
            log.warning(
                "Budget exhausted mid-turn after %d of %d planned calls: %s",
                len(executed), len(calls_to_run), status.reason,
            )
            break

        tool_name = call["name"]
        tool_args = call["arguments"]

        offered = state.get("offered_tools")
        if offered and tool_name not in offered:
            # Refuse a tool this turn did not offer, even though the registry would run it.
            log.warning(
                "Model called '%s', which was not offered this turn (%s) — refused.",
                tool_name, ", ".join(offered),
            )
            result = ToolResult(
                success=False,
                error=(
                    f"'{tool_name}' is not available on this turn. "
                    f"Choose one of: {', '.join(offered)}."
                ),
                tool_name=tool_name,
            )
            budget.record_call()
            tool_call_records.append({
                "tool_name": tool_name,
                "arguments": tool_args,
                "result": result.data,
                "success": False,
                "error": result.error,
                "duration_ms": 0,
                "is_terminal": False,
                "iteration": budget.call_count,
                "refused": True,
            })
            executed.append({"call": call, "result": result})
            continue

        log.info(
            "Agent loop iteration %d: calling '%s' (%d of %d this turn)",
            budget.call_count + 1, tool_name, len(executed) + 1, len(calls_to_run),
        )

        emit_phase(tool_phase(tool_name))
        result = await deps.executor.execute(tool_name, tool_args, deps.tool_context)
        budget.record_call()

        tool_call_records.append({
            "tool_name": tool_name,
            "arguments": tool_args,
            "result": result.data,
            "success": result.success,
            "error": result.error,
            "duration_ms": result.duration_ms,
            "is_terminal": result.is_terminal,
            "iteration": budget.call_count,
        })
        announce(tool_call_records, tool_name)
        executed.append({"call": call, "result": result})

        if result.is_terminal:
            terminal_result = result
            terminal_tool_name = tool_name
            if len(executed) < len(calls_to_run):
                log.info(
                    "Terminal tool '%s' ran; skipping %d later call(s) in the turn.",
                    tool_name, len(calls_to_run) - len(executed),
                )
            break

    if executed:
        observation_messages.append({
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": item["call"]["id"],
                    "type": "function",
                    "function": {
                        "name": item["call"]["name"],
                        "arguments": json.dumps(item["call"]["arguments"]),
                    },
                }
                for item in executed
            ],
        })
        for item in executed:
            res = item["result"]
            observation_messages.append({
                "role": "tool",
                "tool_call_id": item["call"]["id"],
                "content": json.dumps(
                    for_the_model(res.data) if res.success else {"error": res.error}
                ),
            })

    update: dict = {
        "tool_calls": tool_call_records,
        "observations": observation_messages,
        "requested_calls": [],
    }
    if terminal_result is not None:
        update["finish"] = {
            "kind": FINISH_TERMINAL_TOOL,
            "tool_name": terminal_tool_name,
            "result": terminal_result,
        }
    return update


def budget_gate(state: ReactState, config: RunnableConfig) -> str:
    """Ending with no finish is the budget signal; loop.py builds the budget_exceeded result from it."""
    if state.get("finish"):
        return END

    status = _deps(config).budget.check()
    if status.exceeded:
        _deps(config).logger.warning(
            "Agent loop budget exceeded: %s", status.reason
        )
        return END
    return NODE_AGENT


def route_after_agent(state: ReactState, config: RunnableConfig) -> str:
    if state.get("finish"):
        return END
    if state.get("requested_calls"):
        return NODE_TOOLS
    return budget_gate(state, config)


def build_react_graph() -> StateGraph:
    builder = StateGraph(ReactState)

    builder.add_node(NODE_AGENT, agent_node)
    builder.add_node(NODE_TOOLS, tools_node)

    builder.add_conditional_edges(
        START, budget_gate, {NODE_AGENT: NODE_AGENT, END: END}
    )
    builder.add_conditional_edges(
        NODE_AGENT, route_after_agent,
        {NODE_TOOLS: NODE_TOOLS, NODE_AGENT: NODE_AGENT, END: END},
    )
    builder.add_conditional_edges(
        NODE_TOOLS, budget_gate, {NODE_AGENT: NODE_AGENT, END: END}
    )

    return builder


REACT_GRAPH = build_react_graph().compile()


def recursion_limit_for(max_calls: int) -> int:
    """A backstop against an engine bug, not a second budget: if it fires, the budget gate failed."""
    return 2 * (max(max_calls, 0) + 2) + MAX_PROSE_NUDGES + 8
