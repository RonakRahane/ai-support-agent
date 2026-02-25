"""Every database read is scoped to one tenant, agent and visitor."""

from __future__ import annotations

import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.memory.schema import (
    AgentMemory,
    CustomerProfile,
    ConversationSummary,
    OpenEscalation,
)
from app.core.memory.short_term import ShortTermMemory
from app.core.memory.long_term import _visitor_clause, get_user_history, get_customer_profile
from app.db.models import Escalation, Conversation

logger = logging.getLogger(__name__)

MAX_SUMMARIES = 3

MAX_ESCALATIONS = 5


class MemoryHydrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._short_term = ShortTermMemory()

    async def hydrate(
        self,
        user_id: str,
        agent_id: str,
        conversation_id: str,
        visitor_id: str | None = None,
    ) -> AgentMemory:
        start = time.time()

        # Sequential on purpose: they share an AsyncSession, which cannot run concurrent statements.
        async def _guarded(coro):
            try:
                return await coro
            except Exception as exc:  # noqa: BLE001 — every loader is non-fatal
                return exc

        active = await _guarded(self._load_active_messages(conversation_id))
        summaries = await _guarded(self._load_recent_summaries(user_id, agent_id, visitor_id))
        profile = await _guarded(self._load_customer_profile(user_id, agent_id, visitor_id))
        escalations = await _guarded(self._load_open_escalations(user_id, agent_id, visitor_id))

        active_messages = active if isinstance(active, list) else []
        recent_summaries = summaries if isinstance(summaries, list) else []
        customer_profile = profile if isinstance(profile, CustomerProfile) else None
        open_escalations = escalations if isinstance(escalations, list) else []

        for label, result in [
            ("active_messages", active),
            ("recent_summaries", summaries),
            ("customer_profile", profile),
            ("open_escalations", escalations),
        ]:
            if isinstance(result, Exception):
                logger.warning(
                    "Memory hydration failed for %s: %s",
                    label, result,
                )

        elapsed_ms = int((time.time() - start) * 1000)
        logger.info(
            "Memory hydrated in %dms (messages=%d, summaries=%d, escalations=%d)",
            elapsed_ms,
            len(active_messages),
            len(recent_summaries),
            len(open_escalations),
        )

        return AgentMemory(
            active_messages=active_messages,
            recent_summaries=recent_summaries,
            profile=customer_profile,
            open_escalations=open_escalations,
            preferences={},
        )

    async def _load_active_messages(self, conversation_id: str) -> list[dict]:
        return await self._short_term.get_messages(conversation_id)

    async def _load_recent_summaries(
        self, user_id: str, agent_id: str, visitor_id: str | None = None,
    ) -> list[ConversationSummary]:
        raw_summaries = await get_user_history(
            user_id=user_id,
            agent_id=agent_id,
            limit=MAX_SUMMARIES,
            db=self._db,
            visitor_id=visitor_id,
        )
        return [
            ConversationSummary(
                conversation_id=s["conversation_id"],
                summary=s["summary"],
                status=s.get("status"),
                last_activity=s.get("last_activity"),
            )
            for s in raw_summaries
            if s.get("summary")
        ]

    async def _load_customer_profile(
        self, user_id: str, agent_id: str, visitor_id: str | None = None,
    ) -> CustomerProfile:
        raw = await get_customer_profile(
            user_id=user_id, agent_id=agent_id, db=self._db, visitor_id=visitor_id,
        )
        return CustomerProfile(
            user_id=raw["user_id"],
            contact_count=raw.get("contact_count", 0),
            is_repeat_customer=raw.get("is_repeat_customer", False),
            first_contact=raw.get("first_contact"),
            last_contact=raw.get("last_contact"),
            escalation_count=raw.get("escalation_count", 0),
            status_breakdown=raw.get("status_breakdown", {}),
        )

    async def _load_open_escalations(
        self, user_id: str, agent_id: str, visitor_id: str | None = None,
    ) -> list[OpenEscalation]:
        result = await self._db.execute(
            select(Escalation)
            .join(Conversation, Escalation.conversation_id == Conversation.id)
            .where(
                Conversation.user_id == user_id,
                Conversation.agent_id == agent_id,
                # Not an inline ==: SQLAlchemy compiles == None to IS NULL, matching every anonymous conversation.
                _visitor_clause(visitor_id),
                Escalation.status.in_(["pending", "assigned"]),
            )
            .order_by(Escalation.created_at.desc())
            .limit(MAX_ESCALATIONS)
        )
        rows = result.scalars().all()

        return [
            OpenEscalation(
                ticket_id=str(e.ticket_id),
                status=e.status,
                priority=e.priority,
                reason=e.reason,
                created_at=e.created_at.isoformat() if e.created_at else None,
            )
            for e in rows
        ]
