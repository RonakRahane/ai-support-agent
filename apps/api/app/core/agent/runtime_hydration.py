from __future__ import annotations

import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.memory.hydrator import MemoryHydrator
from app.core.memory.schema import AgentMemory
from app.core.security.privacy import EMAIL_ADDRESS, snapshot_domains
from app.db import round_trips
from app.db.transient import reraise_if_transient
from app.tools.base import ToolContext

logger = logging.getLogger(__name__)


SPECULATIVE_TOOL = "search_kb"
PRODUCT_SEARCH_TOOL = "shopify_search_products"
ORDER_TOOL = "shopify_get_order"


def _seed_context(db, state: dict, query: str) -> ToolContext:
    return ToolContext(
        user_id=state["user_id"],
        conversation_id=state["conversation_id"],
        agent_id=state["agent_id"],
        db=db,
        customer_query=query,
        visitor_id=state.get("visitor_id"),
        business_domains=snapshot_domains(state),
    )


def _observation(tool_name: str, arguments: dict, result, started: float) -> dict:
    return {
        "tool_name": tool_name,
        "arguments": arguments,
        "data": result.data,
        "success": result.success,
        "error": result.error,
        "duration_ms": int((time.perf_counter() - started) * 1000),
    }


class RuntimeHydration:
    async def _hydrate(
        self,
        state: dict,
        user_id: str,
        agent_id: str,
        conversation_id: str,
        visitor_id: str | None = None,
        side: AsyncSession | None = None,
    ) -> AgentMemory | None:
        settings = get_settings()
        if not settings.AGENT_ENABLE_MEMORY:
            if side is not None:
                await side.close()
            return None

        try:
            if side is not None:
                # Own session to overlap the search; safe because it reads only rows committed before this request.
                with round_trips.lane(round_trips.SIDE_LANE):
                    async with side:
                        memory = await MemoryHydrator(side).hydrate(
                            user_id=user_id,
                            agent_id=agent_id,
                            conversation_id=conversation_id,
                            visitor_id=visitor_id,
                        )
            else:
                memory = await self._hydrator.hydrate(
                    user_id=user_id,
                    agent_id=agent_id,
                    conversation_id=conversation_id,
                    visitor_id=visitor_id,
                )
        except Exception as exc:
            if side is None:
                # On the request's own session a dropped connection would fail every later statement.
                reraise_if_transient(exc)
            logger.exception("Memory hydration failed — continuing without customer context.")
            state["trace_entries"].append({
                "action": "memory_hydrated",
                "reasoning": "Hydration failed; proceeding without customer context.",
                "output_data": {"degraded": True},
            })
            return None

        state["memory"] = memory.model_dump()
        state["trace_entries"].append({
            "action": "memory_hydrated",
            "reasoning": (
                f"Loaded {len(memory.active_messages)} active message(s), "
                f"{len(memory.recent_summaries)} summary/summaries, "
                f"{len(memory.open_escalations)} open escalation(s)"
            ),
            "input_data": {"conversation_id": conversation_id},
            "output_data": {
                "active_message_count": len(memory.active_messages),
                "summary_count": len(memory.recent_summaries),
                "escalation_count": len(memory.open_escalations),
                "is_repeat_customer": bool(
                    memory.profile and memory.profile.is_repeat_customer
                ),
            },
        })
        return memory

    def hydration_is_independent(self) -> bool:
        return (
            not self._hydrator_injected
            and self.has_real_session()
            and get_settings().AGENT_CONCURRENT_HYDRATION
        )

    async def open_hydration_session(self) -> AsyncSession | None:
        """Never waits on the pool: requests that each wait for a second connection would deadlock it."""
        if not (self.hydration_is_independent() and get_settings().AGENT_ENABLE_MEMORY):
            return None
        try:
            from app.db.base import open_session_without_waiting

            return await open_session_without_waiting()
        except Exception:
            logger.exception("Could not open a hydration session; hydrating on the request's.")
            return None

    async def speculative_search(self, state: dict) -> dict | None:
        if not get_settings().AGENT_SPECULATIVE_RETRIEVAL:
            return None
        if SPECULATIVE_TOOL not in self._registry:
            return None
        query = (state.get("query") or "").strip()
        if not query:
            return None

        started = time.perf_counter()
        try:
            result = await self._executor.execute(
                SPECULATIVE_TOOL, {"query": query}, _seed_context(self._db, state, query),
            )
        except Exception:
            logger.exception("Speculative search failed — the model will search for itself.")
            return None
        return _observation(SPECULATIVE_TOOL, {"query": query}, result, started)

    async def speculative_product_search(self, state: dict) -> dict | None:
        from app.core.agent.direct import asks_for_live_data, product_search_terms

        if not get_settings().AGENT_SPECULATIVE_PRODUCTS:
            return None
        if PRODUCT_SEARCH_TOOL not in self._registry:
            return None
        query = (state.get("query") or "").strip()
        terms = product_search_terms(query)
        if not terms or asks_for_live_data(query):
            return None

        arguments = {"query": " ".join(terms)}
        started = time.perf_counter()
        try:
            result = await self._executor.execute(PRODUCT_SEARCH_TOOL, arguments, _seed_context(self._db, state, query))
        except Exception:
            logger.exception("Speculative product search failed — the model will search for itself.")
            return None
        data = result.data if isinstance(result.data, dict) else {}
        if not result.success or not data.get("found"):
            return None
        return _observation(PRODUCT_SEARCH_TOOL, arguments, result, started)

    async def speculative_order_lookup(self, state: dict) -> dict | None:
        """Looks up the order once both the email and order number are given, as the model often stalled instead."""
        from app.core.agent.direct import order_reference

        if ORDER_TOOL not in self._registry:
            return None
        query = (state.get("query") or "").strip()
        email = EMAIL_ADDRESS.search(query)
        order_number = order_reference(query, state.get("messages") or [])
        if email is None or order_number is None:
            return None

        arguments = {"order_number": order_number, "email": email.group(0)}
        started = time.perf_counter()
        try:
            result = await self._executor.execute(ORDER_TOOL, arguments, _seed_context(self._db, state, query))
        except Exception:
            logger.exception("Speculative order lookup failed — the model will look it up itself.")
            return None
        return _observation(ORDER_TOOL, arguments, result, started) if result.success else None
