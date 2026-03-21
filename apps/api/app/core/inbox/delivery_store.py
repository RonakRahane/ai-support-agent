from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select, update

from app.core.time import utc_now
from app.db.models import Conversation, Message

MAX_CATCH_UP = 50


@dataclass(frozen=True)
class Cursor:
    at: datetime
    id: uuid.UUID

    def encode(self) -> str:
        return f"{self.at.isoformat()}|{self.id}"

    @staticmethod
    def decode(raw: str | None) -> "Cursor | None":
        if not raw:
            return None
        timestamp, _, identifier = raw.partition("|")
        try:
            return Cursor(datetime.fromisoformat(timestamp), uuid.UUID(identifier))
        except (ValueError, TypeError):
            return None


# Privacy: only what _public sends; sources and sentiment stay in the database.
_PUBLIC_COLUMNS = (Message.id, Message.role, Message.content, Message.created_at)


def _public(message: Any) -> dict[str, Any]:
    """Widget payload for a public site: no confidence, citations, sentiment or internal ids."""
    return {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "from_human": message.role == "agent",
        "created_at": message.created_at.isoformat() if message.created_at else None,
        "cursor": Cursor(message.created_at, message.id).encode() if message.created_at else None,
    }


async def read_since(
    session_factory: Any,
    conversation_id: str,
    after: Cursor | None,
    *,
    agent_id: str,
    limit: int = MAX_CATCH_UP,
) -> list[dict[str, Any]]:
    """Scope comes from joining conversations (messages has no tenant column); an unscoped read is refused."""
    if not agent_id:
        raise ValueError("Reading a conversation requires an agent. Refusing an unscoped read.")

    conversation_uuid = uuid.UUID(str(conversation_id))

    async with session_factory() as session:
        query = (
            select(*_PUBLIC_COLUMNS)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Message.conversation_id == conversation_uuid,
                Conversation.agent_id == agent_id,
            )
        )
        if after is not None:
            query = query.where(
                or_(
                    Message.created_at > after.at,
                    and_(Message.created_at == after.at, Message.id > after.id),
                )
            )
            query = query.order_by(Message.created_at.asc(), Message.id.asc()).limit(limit)
            rows = list((await session.execute(query)).all())
        else:
            query = query.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit)
            rows = list(reversed((await session.execute(query)).all()))

        return [_public(row) for row in rows]


def undelivered_ids(messages: list[dict[str, Any]]) -> list[str]:
    return [message["id"] for message in messages if message.get("from_human")]


async def mark_delivered(
    session_factory: Any,
    conversation_id: str,
    *,
    agent_id: str,
    message_ids: list[str],
) -> int:
    if not message_ids:
        return 0
    if not agent_id:
        raise ValueError("Recording delivery requires an agent. Refusing an unscoped write.")

    conversation_uuid = uuid.UUID(str(conversation_id))
    ids = [uuid.UUID(str(value)) for value in message_ids]

    async with session_factory() as session:
        result = await session.execute(
            update(Message)
            .where(
                Message.id.in_(ids),
                Message.delivered_at.is_(None),
                Message.conversation_id.in_(
                    select(Conversation.id).where(
                        Conversation.id == conversation_uuid,
                        Conversation.agent_id == agent_id,
                    )
                ),
            )
            .values(delivered_at=utc_now())
        )
        await session.commit()
        return result.rowcount or 0
