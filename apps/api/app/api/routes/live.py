"""Every route needs a widget session, a registered origin and a conversation the visitor owns."""

from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.core.chat.request_reads import conversation_uuid, read_agent_and_conversation
from app.core.inbox import delivery, delivery_store
from app.core.security import rate_limit, rate_limit_http
from app.core.security.public_auth import (
    require_registered_origin,
    session_matches_key,
    verify_session,
)
from app.db.base import get_session_factory
from app.db.uninterrupted import finish_db_work
from app.api.sse import sse as _sse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/public", tags=["widget"])

# Same body for unknown and not-yours conversations, so an id cannot be confirmed as real.
_NOT_FOUND = "No such conversation."


def stream_sessions():
    """Session factory for short-lived sessions; get_db would pin one pooled connection per open channel."""
    return get_session_factory()


def _rate_limited(decision: rate_limit.Decision) -> JSONResponse:
    return rate_limit_http.rate_limited_response(
        decision, "Too many requests just now — please wait a moment."
    )


async def _authorise(
    conversation_id: str,
    authorization: str | None,
    origin: str | None,
    http_request: Request,
    session_factory,
):
    session = verify_session(authorization, origin)

    decision = await rate_limit.enforce(
        "stream",
        identities={
            "session": session.session_id,
            "ip": rate_limit.client_ip(http_request),
        },
    )
    if not decision.allowed:
        return session, decision

    if conversation_uuid(conversation_id) is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)

    async with session_factory() as db:
        # One statement: the agent, plus the conversation only if this visitor owns it (no visitor, no conversation).
        read = await read_agent_and_conversation(
            db, agent_id=session.agent_id, conversation_id=conversation_id, visitor_id=session.visitor_id,
        )
        # Re-read the allowlist instead of trusting the token, so removing a domain revokes live sessions.
        require_registered_origin(read.agent, origin)

        # Also check the current widget key, so rotating a leaked key ends sessions minted under the old one.
        if not session_matches_key(session, read.agent):
            raise HTTPException(status_code=401, detail="A valid widget session is required.")

    if read.conversation is None:
        raise HTTPException(status_code=404, detail=_NOT_FOUND)

    return session, decision


@router.get("/conversations/{conversation_id}/messages", response_model=None)
async def poll_messages(
    conversation_id: str,
    http_request: Request,
    after: str | None = Query(default=None, max_length=120),
    authorization: str | None = Header(default=None),
    origin: str | None = Header(default=None),
    session_factory=Depends(stream_sessions),
):
    session, decision = await _authorise(
        conversation_id, authorization, origin, http_request, session_factory
    )
    if not decision.allowed:
        return _rate_limited(decision)

    cursor = delivery_store.Cursor.decode(after)
    messages = await delivery_store.read_since(
        session_factory, conversation_id, cursor, agent_id=session.agent_id,
    )
    await delivery_store.mark_delivered(
        session_factory, conversation_id, agent_id=session.agent_id,
        message_ids=delivery_store.undelivered_ids(messages),
    )
    return {
        "messages": messages,
        "cursor": (
            messages[-1]["cursor"] if messages
            else (cursor.encode() if cursor else None)
        ),
    }


@router.get("/conversations/{conversation_id}/messages/stream", response_model=None)
async def stream_messages(
    conversation_id: str,
    http_request: Request,
    after: str | None = Query(default=None, max_length=120),
    authorization: str | None = Header(default=None),
    origin: str | None = Header(default=None),
    session_factory=Depends(stream_sessions),
):
    session, decision = await _authorise(
        conversation_id, authorization, origin, http_request, session_factory
    )
    if not decision.allowed:
        return _rate_limited(decision)

    if delivery.at_capacity(conversation_id, session.agent_id):
        raise HTTPException(
            status_code=503,
            detail="Too many open connections. Please retry shortly.",
            headers={"Retry-After": "5"},
        )

    async def events():
        cursor = delivery_store.Cursor.decode(after)
        yield ": connected\n\n"

        try:
            async with delivery.open_channel(
                conversation_id, session.agent_id
            ) as channel:
                deadline = time.monotonic() + delivery.MAX_CHANNEL_SECONDS
                while time.monotonic() < deadline:
                    # Otherwise a visitor closing the tab mid-read would discard the pooled connection.
                    try:
                        batch = await finish_db_work(delivery_store.read_since(
                            session_factory, conversation_id, cursor,
                            agent_id=session.agent_id,
                        ))
                    except Exception:
                        logger.exception(
                            "Reply channel could not read conversation %s.", conversation_id
                        )
                        batch = []

                    for message in batch:
                        yield _sse("message", message)
                        if message.get("cursor"):
                            cursor = delivery_store.Cursor.decode(message["cursor"])

                    receipts = delivery_store.undelivered_ids(batch)
                    if receipts:
                        try:
                            await finish_db_work(delivery_store.mark_delivered(
                                session_factory, conversation_id,
                                agent_id=session.agent_id, message_ids=receipts,
                            ))
                        except Exception:
                            logger.warning(
                                "Could not record delivery for conversation %s.",
                                conversation_id, exc_info=True,
                            )

                    poll = (
                        delivery.SAFETY_POLL_SECONDS
                        if delivery._bus_healthy
                        else delivery.DEGRADED_POLL_SECONDS
                    )
                    if len(batch) >= delivery_store.MAX_CATCH_UP:
                        continue

                    woken = await channel.wait(min(poll, delivery.HEARTBEAT_SECONDS))
                    if not woken:
                        yield ": heartbeat\n\n"

                yield _sse("reconnect", {"after": cursor.encode() if cursor else None})
        except delivery.ChannelFull:
            yield _sse("busy", {"retry_after": 5})
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Reply channel failed for conversation %s.", conversation_id)
            yield _sse("error", {"message": "The live connection stopped."})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


