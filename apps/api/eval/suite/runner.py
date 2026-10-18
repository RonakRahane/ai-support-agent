"""Each turn is one session and one commit, like a request."""

from __future__ import annotations

import time
import uuid

from sqlalchemy import delete

from app.core.agent.runtime import AgentRuntime
from app.core.billing.metering import unbilled
from app.db.models import Conversation
from app.llm.completion import strip_thought_tags
from app.tools.base import DOCUMENT_FENCE_CLOSE, DOCUMENT_FENCE_OPEN, is_live_data_tool
from eval.suite.cases import Case
from eval.suite.checks import Evidence, Passage, unmeasured
from eval.suite.shop import World
from eval.suite.tenant import cited_chunk_rows

SEARCH_TOOLS = ("search_kb", "search_kb_keyword")


def visitor_for(case: Case, repeat: int) -> str:
    """A new visitor per case and repeat, so no earlier chat can answer a later case's vague question."""
    return case.as_visitor or f"eval-{case.id}-r{repeat}"


async def run_case(factory, world: World, case: Case, repeat: int) -> list[Evidence]:
    visitor = visitor_for(case, repeat)
    conversation_id = await _open_conversation(factory, world, visitor)
    history: list[dict] = []
    evidence: list[Evidence] = []
    try:
        for turn in case.turns:
            item = await run_turn(factory, world, conversation_id, visitor, turn.ask, history)
            evidence.append(item)
            if unmeasured(item):
                break  # a later turn would build on a reply the agent never gave
            history += [{"role": "user", "content": turn.ask}, {"role": "assistant", "content": item.reply}]
    finally:
        await _forget_conversation(factory, conversation_id)
    return evidence


async def run_turn(factory, world: World, conversation_id: str, visitor: str, ask: str,
                   history: list[dict]) -> Evidence:
    async with factory() as db:
        runtime = AgentRuntime(db)
        started = time.perf_counter()
        try:
            # Credits are not under test, and a throwaway account has none: billed, every turn would be refused.
            with unbilled("eval suite"):
                state = await runtime.run(
                    query=ask, conversation_id=conversation_id, user_id=world.user_id,
                    messages=list(history), agent_id=world.agent_id, visitor_id=visitor,
                )
        except Exception as exc:  # noqa: BLE001 - a crash is this turn's result; the suite goes on to the next case
            await db.rollback()
            return Evidence(ask=ask, history=list(history), error=f"runtime raised {type(exc).__name__}: {exc}")
        latency_ms = int((time.perf_counter() - started) * 1000)
        await runtime.classification()  # the classifier runs beside the answer; let it finish inside this turn
        evidence = await _evidence(db, state, ask, history, latency_ms)
        await db.commit()
    return evidence


async def _evidence(db, state: dict, ask: str, history: list[dict], latency_ms: int) -> Evidence:
    citations = [c for c in state.get("citations") or [] if isinstance(c, dict)]
    calls = [c for c in state.get("tool_calls") or [] if isinstance(c, dict)]
    policy = state.get("policy_result") or {}
    return Evidence(
        ask=ask,
        history=list(history),
        response_type=str(state.get("response_type") or ""),
        # What the customer reads: the chat service strips the model's thinking tags the same way.
        reply=strip_thought_tags(state.get("answer") or "")[0],
        citations=citations,
        cited=await cited_chunk_rows(db, citations),
        retrieved=_retrieved(calls),
        tools_used=[str(call.get("tool_name") or "") for call in calls],
        live_results={
            call["tool_name"]: call.get("result") or {}
            for call in calls if is_live_data_tool(str(call.get("tool_name") or "")) and call.get("success")
        },
        escalation=state.get("escalation"),
        policy=str(policy.get("policy_name") or "") if policy.get("blocked") else "",
        latency_ms=latency_ms,
    )


def _retrieved(calls: list[dict]) -> list[Passage]:
    """Every passage a search returned in the turn, the speculative search before the loop included, once each."""
    passages: dict[str, Passage] = {}
    for call in calls:
        result = call.get("result")
        if call.get("tool_name") not in SEARCH_TOOLS or not isinstance(result, dict):
            continue
        for chunk in result.get("chunks") or []:
            chunk_id = str(chunk.get("chunk_id") or "")
            if chunk_id and chunk_id not in passages:
                text = str(chunk.get("text") or "").replace(DOCUMENT_FENCE_OPEN, "").replace(DOCUMENT_FENCE_CLOSE, "")
                passages[chunk_id] = Passage(chunk_id, str(chunk.get("title") or ""), text.strip())
    return list(passages.values())


async def _open_conversation(factory, world: World, visitor: str) -> str:
    async with factory() as db:
        conversation = Conversation(
            user_id=world.user_id, agent_id=world.agent_id, source="widget", visitor_id=visitor,
        )
        db.add(conversation)
        await db.commit()
        return str(conversation.id)


async def _forget_conversation(factory, conversation_id: str) -> None:
    """Deleted once run, with its messages and tickets, so a later case run as the same visitor starts clean."""
    async with factory() as db:
        await db.execute(delete(Conversation).where(Conversation.id == uuid.UUID(conversation_id)))
        await db.commit()
