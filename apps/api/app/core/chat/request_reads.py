from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.memory.long_term import _visitor_clause
from app.db.models import Agent, Conversation

AGENT_NOT_FOUND = "Agent not found."


@dataclass(frozen=True)
class AgentAndConversation:
    agent: Agent
    conversation: Conversation | None


def conversation_uuid(conversation_id: str | None) -> uuid.UUID | None:
    if not conversation_id:
        return None
    try:
        return uuid.UUID(str(conversation_id))
    except (ValueError, AttributeError):
        return None


async def read_agent_and_conversation(
    db: AsyncSession, *, agent_id: str, conversation_id: str | None, visitor_id: str | None,
) -> AgentAndConversation:
    """404 when the agent does not exist; conversation is None when it is not this visitor's on this agent."""
    wanted = conversation_uuid(conversation_id)
    if wanted is None or not visitor_id:
        agent = (await db.execute(select(Agent).where(Agent.id == agent_id))).scalars().first()
        conversation = None
    else:
        row = (await db.execute(
            select(Agent, Conversation)
            .outerjoin(Conversation, and_(
                Conversation.id == wanted,
                Conversation.user_id == Agent.user_id,
                Conversation.agent_id == Agent.id,
                _visitor_clause(visitor_id),
            ))
            .where(Agent.id == agent_id)
        )).first()
        agent, conversation = (row[0], row[1]) if row is not None else (None, None)
    if agent is None:
        raise HTTPException(status_code=404, detail=AGENT_NOT_FOUND)
    return AgentAndConversation(agent=agent, conversation=conversation)
