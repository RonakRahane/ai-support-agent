"""No Clerk sign-in here; trust comes from the agent's allowed origins and the signed widget session."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.chat import (
    ChatRequest,
    _check_length,
    _stream,
    _to_public_response,
    _wants_stream,
)
from app.core.agent.phases import PhaseRecorder
from app.core.chat.request_reads import read_agent_and_conversation
from app.core.chat.service import answer_question
from app.core.resilience import load_shed
from app.core.security import rate_limit, rate_limit_http, rate_limit_plans
from app.core.security.public_auth import (
    dashboard_origins,
    issue_session,
    require_registered_origin,
    resolve_public_agent,
    session_matches_key,
    verify_session,
)
from app.core.time import utc_now
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["chat"])

WIDGET_SEEN_STAMP_SECONDS = 60


def _seen_stamp_is_due(agent, origin: str) -> bool:
    from app.core.time import as_utc

    last = as_utc(agent.widget_last_seen_at)
    if last is None or agent.widget_first_seen_at is None:
        return True
    if (agent.widget_last_origin or "") != origin[:255]:
        return True
    return (utc_now() - last).total_seconds() >= WIDGET_SEEN_STAMP_SECONDS


class PublicSessionRequest(BaseModel):
    key: str | None = Field(default=None, min_length=1, max_length=64)
    agent_id: str | None = Field(default=None, min_length=1, max_length=100)
    visitor: str | None = Field(default=None, min_length=8, max_length=100)


def _rate_limited(decision: rate_limit.Decision) -> JSONResponse:
    return rate_limit_http.rate_limited_response(
        decision, "Too many messages. Please wait a moment and try again."
    )


# Starting a chat is refused only while the pool is nearly full; the widget retries once after Retry-After.
@router.post(
    "/public/session",
    response_model=None,
    dependencies=[Depends(load_shed.refuse_start_when_pool_full)],
)
async def public_session(
    request: PublicSessionRequest,
    http_request: Request,
    origin: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    # Base limits only, before any database read: a per-plan lookup would query on an unauthenticated agent id.
    decision = await rate_limit.enforce(
        "session",
        identities={
            "ip": rate_limit.client_ip(http_request),
            "agent": request.key or request.agent_id or "",
        },
    )
    if not decision.allowed:
        return _rate_limited(decision)

    agent = await resolve_public_agent(
        db, public_key=request.key, agent_id=request.agent_id
    )
    verified_origin = require_registered_origin(agent, origin)
    # by_key records the credential presented, so a pre-rotation session cannot outlive the rotation.
    token, expires_in = issue_session(
        agent, verified_origin, by_key=bool(request.key), visitor_id=request.visitor,
    )

    # Read agent.id before the commit: a failed commit expires it, and reading it then raises PendingRollbackError.
    agent_id = agent.id
    if verified_origin not in dashboard_origins():
        try:
            if _seen_stamp_is_due(agent, verified_origin):
                agent.widget_last_seen_at = utc_now()
                agent.widget_last_origin = verified_origin[:255]
                if agent.widget_first_seen_at is None:
                    agent.widget_first_seen_at = agent.widget_last_seen_at
                await db.commit()
        except Exception:  # noqa: BLE001
            await db.rollback()
            logger.warning("Could not stamp widget_last_seen for agent %s.", agent_id)

    return {"token": token, "expires_in": expires_in, "agent_id": agent_id}


@router.post(
    "/public/chat",
    response_model=None,
    dependencies=[Depends(load_shed.refuse_when_overloaded)],
)
async def public_chat(
    request: ChatRequest,
    http_request: Request,
    accept: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    origin: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    recorder = PhaseRecorder(
        stream=_wants_stream(accept), measured_from="request_handler"
    )
    _check_length(request.message)

    session = verify_session(authorization, origin)

    ip = rate_limit.client_ip(http_request)
    decision = await rate_limit.enforce(
        "chat",
        identities={
            "session": session.session_id,
            "ip": ip,
            "ip_day": f"{session.agent_id}:{ip}",
            "agent": session.agent_id,
        },
        multiplier=await rate_limit_plans.plan_multiplier_for_agent(db, session.agent_id),
    )
    if not decision.allowed:
        return _rate_limited(decision)

    read = await read_agent_and_conversation(
        db, agent_id=session.agent_id, conversation_id=request.conversation_id,
        visitor_id=session.visitor_id,
    )
    agent = read.agent
    require_registered_origin(agent, origin)

    if not session_matches_key(session, agent):
        raise HTTPException(
            status_code=401,
            detail="A valid widget session is required.",
        )

    if _wants_stream(accept):
        return await _stream(
            db, request, agent, recorder, source="widget", visitor_id=session.visitor_id, read=read,
            client_ip=ip,
        )

    return _to_public_response(
        await answer_question(
            db,
            message=request.message,
            conversation_id=request.conversation_id,
            agent=agent,
            source="widget",
            visitor_id=session.visitor_id,
            read=read,
            client_ip=ip,
        )
    )
