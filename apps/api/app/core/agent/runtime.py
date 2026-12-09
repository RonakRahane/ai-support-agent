from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.agent.loop import LoopResult
from app.core.agent.graph import AGENT_GRAPH
from app.core.agent.graph_state import AgentState
from app.core.agent.handoff import BUDGET_EXCEEDED, NO_RESULT, code_for_agent_escalation, code_for_rejected_draft
from app.core.agent.handoff_ticket import (
    file_handoff, finalise_handoff, honour_promised_handoff, ticket_for_guardrail_block,
)
from app.core.agent.runtime_hydration import RuntimeHydration
from app.core.agent.runtime_persist import RuntimePersistence
from app.core.agent.runtime_tasks import RuntimeTasks
from app.core.agent.safety_buffer import ResponseSafetyBuffer
from app.core.agent.verification import PRIVACY_CHECK
from app.core.billing.usage import UsageService
from app.core.memory.hydrator import MemoryHydrator
from app.core.observability.tracing import generate_trace_id
from app.core.security.origins import ORIGIN_ALLOWLIST_KEY
from app.core.security.privacy import business_domains
from app.tools import ToolExecutor, ToolRegistry, create_default_registry


def agent_snapshot(agent: Any) -> dict:
    config = getattr(agent, "config", None)
    return {
        "guardrails": getattr(agent, "guardrails", None),
        "temperature": getattr(agent, "temperature", None),
        "escalation_threshold": getattr(agent, "escalation_threshold", None),
        "model": getattr(agent, "model", None),
        "system_prompt": getattr(agent, "system_prompt", None),
        "support_available": bool(getattr(agent, "support_available", False)),
        "business_domains": list(business_domains(
            config.get(ORIGIN_ALLOWLIST_KEY) if isinstance(config, dict) else None
        )),
    }

logger = logging.getLogger(__name__)

SAFE_ESCALATION_MESSAGE = (
    "I want to make sure you get the right help. "
    "Let me connect you with our support team who can assist you further."
)


class AgentRuntime(RuntimeHydration, RuntimeTasks, RuntimePersistence):
    def __init__(
        self,
        db: AsyncSession,
        registry: ToolRegistry | None = None,
        hydrator: MemoryHydrator | None = None,
        safety_buffer: ResponseSafetyBuffer | None = None,
        usage: UsageService | None = None,
        replay: bool = False,
    ) -> None:
        self._db = db
        self.replay = replay
        self._registry = registry or create_default_registry()
        self._registry_injected = registry is not None
        self._executor = ToolExecutor(self._registry)
        self._hydrator_injected = hydrator is not None
        self._hydrator = hydrator or MemoryHydrator(db)
        self._classification: asyncio.Task | None = None
        self._screen: asyncio.Task | None = None
        # Shares the request's session: a second connection would not see this transaction's uncommitted chunks.
        self._safety_buffer = safety_buffer or ResponseSafetyBuffer(db)
        self._usage = usage or UsageService(db)

    async def run(
        self,
        query: str,
        conversation_id: str,
        user_id: str,
        messages: list[dict],
        agent_id: str,
        source: str = "widget",
        agent: Any | None = None,
        visitor_id: str | None = None,
    ) -> dict:
        state: AgentState = {
            "query": query,
            "conversation_id": conversation_id,
            "user_id": user_id,
            "agent_id": agent_id,
            "source": source,
            "visitor_id": visitor_id,
            "messages": messages,
            "trace_id": generate_trace_id(),
            "trace_entries": [],
            "tokens_used": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "start_time": time.time(),
            "tool_calls": [],
            "observations": [],
            "draft_answer": None,
            "iteration_count": 0,
            "response_type": "",
            "citations": [],
            "runtime_version": "agentic",
        }
        if agent is not None:
            state["agent_snapshot"] = agent_snapshot(agent)

        try:
            final = await AGENT_GRAPH.ainvoke(
                state,
                config={"configurable": {"runtime": self}},
            )
        finally:
            if self._screen is not None and not self._screen.done():
                self._screen.cancel()
        return dict(final)

    async def resolve_commerce_tools(self, user_id: str) -> bool:
        settings = get_settings()
        if self._registry_injected or not settings.AGENT_ENABLE_COMMERCE_TOOLS:
            return settings.AGENT_ENABLE_COMMERCE_TOOLS

        try:
            from app.core.cache.layer import cached_json, commerce_key
            from app.integrations.shopify.service import ShopifyConnectionService

            async def read() -> dict:
                service = ShopifyConnectionService(self._db)
                count = await service.count_active(user_id)
                scopes = await service.granted_scopes(user_id) if count else None
                return {"connected": int(count), "granted": sorted(scopes) if scopes is not None else None}

            cached = await cached_json(commerce_key(user_id), ttl=60, compute=read)
            connected = int(cached.get("connected") or 0)
            granted = set(cached["granted"]) if cached.get("granted") is not None else None
        except Exception:
            logger.exception("Could not check Shopify connections; leaving commerce tools on.")
            return True

        if connected:
            # Only granted scopes: Shopify never widens a grant after install, so other tools can only fail.
            if granted is not None:
                self._registry = create_default_registry(granted_scopes=granted)
                self._executor = ToolExecutor(self._registry)
            return True

        logger.info(
            "No connected store for user %s — building the registry without commerce tools.",
            user_id,
        )
        self._registry = create_default_registry(enable_commerce=False)
        self._executor = ToolExecutor(self._registry)
        return False

    def has_real_session(self) -> bool:
        return isinstance(self._db, AsyncSession)

    async def _verify(self, state: dict, settings) -> None:
        buffer_result = await self._safety_buffer.verify(state)
        state["answer"] = buffer_result.final_answer
        state["verification_passed"] = (
            buffer_result.approved if state.get("response_type") == "answer" else None
        )

        failed_checks = [c.check_name for c in buffer_result.check_results if not c.passed]
        if not buffer_result.approved and PRIVACY_CHECK in failed_checks:
            # Someone else's personal data is refused, not handed off: there is nothing for a person to do.
            state["response_type"] = "blocked"
            state["citations"] = []
            state["confidence"] = {
                "score": 0.0,
                "action": "blocked",
                "factors": {"privacy": True},
                "reasoning": "The draft contained someone else's personal data.",
            }
        elif not buffer_result.approved:
            state["response_type"] = "escalate"
            state["citations"] = []
            state["escalation"] = {
                "reason": (
                    "Verification failed: " + "; ".join(buffer_result.rejection_reasons)
                ),
                "priority": "medium",
                "reason_code": code_for_rejected_draft(failed_checks),
                "failed_checks": failed_checks,
            }
            state["confidence"] = {
                "score": 0.0,
                "action": "escalate",
                "factors": {"verification_failed": True},
                "reasoning": "Draft answer rejected by the verification gate.",
            }

        state["trace_entries"].append({
            "action": "safety_buffer_verification",
            "reasoning": (
                f"approved={buffer_result.approved}, redacted={buffer_result.redacted}"
            ),
            "input_data": {"require_citations": settings.AGENT_REQUIRE_CITATIONS},
            "output_data": {
                "approved": buffer_result.approved,
                "redacted": buffer_result.redacted,
                "rejection_reasons": buffer_result.rejection_reasons,
                "checks": [
                    {"check": c.check_name, "passed": c.passed, "reason": c.reason}
                    for c in buffer_result.check_results
                ],
            },
        })

    async def _finalise_handoff(self, state: dict) -> None:
        await finalise_handoff(self._db, state)

    async def _honour_promised_handoff(self, state: dict) -> None:
        await honour_promised_handoff(self._db, state)

    async def _ticket_for_guardrail_block(self, state: dict) -> None:
        await ticket_for_guardrail_block(self._db, state)

    async def _file_handoff(self, state: dict) -> None:
        await file_handoff(self._db, state)

    def _apply_terminal_result(self, state: dict, loop_result: LoopResult) -> None:
        result = loop_result.terminal_result

        if loop_result.response_type == "budget_exceeded":
            state["answer"] = SAFE_ESCALATION_MESSAGE
            state["citations"] = []
            state["escalation"] = {
                "reason": loop_result.budget_reason,
                "priority": "medium",
                "reason_code": BUDGET_EXCEEDED,
            }
            state["confidence"] = {
                "score": 0.0,
                "action": "escalate",
                "factors": {"budget_exceeded": True},
                "reasoning": loop_result.budget_reason,
            }
            state["response_type"] = "escalate"
            return

        if result is None:
            logger.error("Agent loop returned no terminal result — escalating.")
            state["answer"] = SAFE_ESCALATION_MESSAGE
            state["citations"] = []
            state["response_type"] = "escalate"
            state["escalation"] = {
                "reason": "Agent loop produced no result.",
                "priority": "medium",
                "reason_code": NO_RESULT,
            }
            state["confidence"] = {
                "score": 0.0,
                "action": "escalate",
                "factors": {},
                "reasoning": "No terminal result from the agent loop.",
            }
            return

        data = result.data or {}

        if loop_result.response_type == "answer":
            state["answer"] = data.get("answer", "")
            state["citations"] = data.get("citations", [])
            state["draft_answer"] = data
            state["confidence"] = {
                "score": data.get("confidence_score", 0.0),
                "action": "answer",
                "factors": {"citation_count": data.get("citation_count", len(state["citations"]))},
                "reasoning": (
                    f"Agent submitted an answer with {len(state['citations'])} citation(s)."
                ),
            }

        elif loop_result.response_type == "clarify":
            question = data.get("question", "Could you share a bit more detail?")
            state["answer"] = question
            # Not also follow_up_question: the widget would show it twice, and tapping it would send it as the visitor's.
            state["citations"] = []
            state["confidence"] = {
                "score": 0.5,
                "action": "clarify",
                "factors": {"reason": data.get("reason", "")},
                "reasoning": data.get("reason", "Missing information from the customer."),
            }

        else:
            state["answer"] = data.get("message", SAFE_ESCALATION_MESSAGE)
            state["citations"] = []
            code = data.get("reason_code") or code_for_agent_escalation(
                data.get("reason", ""), loop_result.tool_calls,
            )
            state["escalation"] = {
                "ticket_id": data.get("ticket_id"),
                "priority": data.get("priority", "medium"),
                "reason": data.get("reason", ""),
                "reason_code": code,
                "customer_message": data.get("customer_message") or None,
                **({"rate_limited": True} if data.get("rate_limited") else {}),
            }
            state["confidence"] = {
                "score": 0.0,
                "action": "escalate",
                "factors": {},
                "reasoning": data.get("reason", "Escalated by the agent."),
            }
