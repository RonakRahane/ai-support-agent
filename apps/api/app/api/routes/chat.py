from __future__ import annotations

import asyncio
import contextlib
import logging

import anyio
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.sse import sse as _sse
from app.api.dependencies.auth import User, verify_token
from app.config import get_settings
from app.core.agent.greeting import GREETING
from app.core.agent.phases import (
    PHASE_AGENT_LOOP,
    PHASE_HYDRATE,
    PHASE_PERSIST,
    PHASE_PREFLIGHT,
    PHASE_RECEIVED,
    PHASE_VERIFY,
    DraftEvent,
    PhaseRecorder,
    StepEvent,
    with_recorder,
)
from app.core.agent.public_sources import public_citations, with_kinds
from app.core.agent.steps import run_steps
from app.core.chat.request_reads import AgentAndConversation, read_agent_and_conversation
from app.core.chat.service import ChatOutcome, answer_question, dashboard_visitor, resolve_agent
from app.core.security import rate_limit_http
from app.db import round_trips
from app.db.base import commit_at_end, get_db

logger = logging.getLogger(__name__)

STREAM_CANCEL_WAIT_SECONDS = 5.0


router = APIRouter(prefix="/api/v1", tags=["chat"])

MAX_MESSAGE_CHARS = 2000


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS)
    conversation_id: str | None = None
    agent_id: str | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty.")
        return stripped


class ChatResponse(BaseModel):
    message: str
    conversation_id: str
    confidence_score: float
    confidence_action: str
    confidence_factors: dict
    confidence_reasoning: str
    citations: list[dict]
    classification: dict = {}
    follow_up_question: str | None = None
    faithfulness_verdict: str | None = None
    escalation: dict | None = None
    trace_id: str | None = None
    response_type: str | None = None
    tool_calls: list[dict] | None = None
    runtime_version: str | None = None


def _to_response(outcome: ChatOutcome) -> ChatResponse:
    return ChatResponse(**{**outcome.__dict__, "citations": with_kinds(outcome.citations)})


class PublicChatResponse(BaseModel):
    message: str
    conversation_id: str
    confidence_score: float
    confidence_action: str
    citations: list[dict]
    follow_up_question: str | None = None
    response_type: str | None = None
    escalation: dict | None = None
    run_ref: str | None = None


def _public_escalation(escalation: dict | None) -> dict | None:
    if not escalation or escalation.get("rate_limited"):
        return None
    public = {"ticket_id": escalation.get("ticket_id"), "priority": escalation.get("priority")}
    if escalation.get("offer"):
        public["offer"] = True
    # Offer or ticket alike: a person replies in the chat when online, by email when not.
    if escalation.get("offer") or "human_available" in escalation:
        public["human_available"] = bool(escalation.get("human_available"))
    if escalation.get("already_open"):
        public["already_open"] = True
    return public


def _to_public_response(outcome: ChatOutcome) -> PublicChatResponse:
    return PublicChatResponse(
        message=outcome.message,
        conversation_id=outcome.conversation_id,
        confidence_score=outcome.confidence_score,
        confidence_action=outcome.confidence_action,
        citations=public_citations(outcome),
        follow_up_question=outcome.follow_up_question,
        response_type=outcome.response_type,
        run_ref=None if outcome.response_type == GREETING else outcome.trace_id,
        escalation=_public_escalation(outcome.escalation),
    )


def _wants_stream(accept: str | None) -> bool:
    return bool(accept) and "text/event-stream" in accept.lower()


def _check_length(message: str) -> None:
    limit = get_settings().AGENT_MAX_INPUT_CHARS
    if len(message) > limit:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Message exceeds the {limit} character limit. "
                "Please shorten it or split it into separate questions."
            ),
        )


_COUNTED_PHASES = frozenset({
    PHASE_RECEIVED, PHASE_PREFLIGHT, PHASE_HYDRATE, PHASE_AGENT_LOOP, PHASE_VERIFY, PHASE_PERSIST,
})


def _database_work(recorder: PhaseRecorder, conversation_id: str) -> dict | None:
    counter = round_trips.current()
    if counter is None:
        return None
    counter.mark_response()
    counter.label = conversation_id
    return counter.by_phase(
        ((event.phase, event.at_ms) for event in recorder.timeline if event.phase in _COUNTED_PHASES),
        clock_offset_ms=(recorder.started_at - counter.started_at) * 1000,
    )


async def _stream(
    db: AsyncSession, request: ChatRequest, agent, recorder: PhaseRecorder,
    source: str, visitor_id: str | None = None, read: AgentAndConversation | None = None,
    client_ip: str | None = None,
) -> StreamingResponse:
    async def generate():
        # Sent before the first database statement so the visitor sees progress.
        recorder.emit(PHASE_RECEIVED)
        work = asyncio.create_task(
            with_recorder(
                recorder,
                answer_question(
                    db,
                    message=request.message,
                    conversation_id=request.conversation_id,
                    agent=agent,
                    source=source,
                    visitor_id=visitor_id,
                    client_ip=client_ip,
                    **({"read": read} if read is not None else {}),
                ),
            )
        )
        work.add_done_callback(lambda _: recorder.close())
        draft_sent = False

        try:
            async for event in recorder.events():
                if isinstance(event, DraftEvent):
                    draft_sent = True
                    yield _sse("draft", {"text": event.text})
                elif isinstance(event, StepEvent):
                    yield _sse("step", event.step)
                else:
                    yield _sse("status", {"text": event.text, "phase": event.phase, "at_ms": event.at_ms})

            outcome = await work

            recorder.mark_token()
            database = _database_work(recorder, outcome.conversation_id)
            logger.info(
                "chat stream: first visible %sms, first draft %sms, first verified token %sms, "
                "phases=%s, db=%s",
                recorder.first_visible_ms,
                recorder.first_draft_ms,
                recorder.first_token_ms,
                ",".join(recorder.phases_run()),
                round_trips.compact(database) if database else "-",
            )

            for step in run_steps(recorder, outcome):
                yield _sse("step", step)
            yield _sse("token", {"text": outcome.message, "replaces_draft": True})
            payload = (
                _to_public_response(outcome) if source == "widget" else _to_response(outcome)
            )
            yield _sse("metadata", payload.model_dump())
            yield _sse("done", {**recorder.to_dict(), **({"db": database} if database else {})})
        except Exception:
            logger.exception("Streaming chat failed.")
            yield _sse("error", {"message": "Something went wrong. Please try again."})
        finally:
            if not work.done() and draft_sent:
                # A draft is shown: finish the run so it is recorded and charged, or closing the socket gets it free.
                # Shielded because Starlette cancels this scope on disconnect.
                with anyio.CancelScope(shield=True):
                    with contextlib.suppress(Exception):
                        await asyncio.wait_for(
                            asyncio.shield(work), timeout=float(get_settings().AGENT_MAX_SECONDS),
                        )
            if not work.done():
                work.cancel()
                # Wait for the cancelled run before get_db closes their shared session (else IllegalStateChangeError).
                # Shielded because a cancelled scope re-raises cancellation at every await.
                with anyio.CancelScope(shield=True):
                    with contextlib.suppress(Exception, asyncio.CancelledError):
                        await asyncio.wait_for(asyncio.shield(work), timeout=STREAM_CANCEL_WAIT_SECONDS)

    commit_at_end(db)
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


_DASHBOARD_LIMIT = Depends(rate_limit_http.limit_by_user("dashboard"))


@router.post("/chat", response_model=None, dependencies=[_DASHBOARD_LIMIT])
@router.post(
    "/chat/", response_model=None, include_in_schema=False, dependencies=[_DASHBOARD_LIMIT]
)
async def chat(
    request: ChatRequest,
    accept: str | None = Header(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    recorder = PhaseRecorder(
        stream=_wants_stream(accept), measured_from="request_handler"
    )
    _check_length(request.message)
    read = None
    if request.agent_id:
        read = await read_agent_and_conversation(
            db, agent_id=request.agent_id, conversation_id=request.conversation_id,
            visitor_id=dashboard_visitor(user.id),
        )
        agent = read.agent
    else:
        agent = await resolve_agent(db, request.agent_id, user.id)

    if agent.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agent not found.")

    if _wants_stream(accept):
        return await _stream(db, request, agent, recorder, source="dashboard", read=read)

    return _to_response(
        await answer_question(
            db,
            message=request.message,
            conversation_id=request.conversation_id,
            agent=agent,
            source="dashboard",
            **({"read": read} if read is not None else {}),
        )
    )


_GONE = {
    "/api/v1/chat/stream": "Use POST /api/v1/chat with 'Accept: text/event-stream'.",
    "/api/v1/agent/chat": "Use POST /api/v1/public/chat.",
}


@router.post("/chat/stream", include_in_schema=False)
async def chat_stream_gone(http_request: Request):
    raise HTTPException(status_code=410, detail=_GONE["/api/v1/chat/stream"])


@router.post("/agent/chat", include_in_schema=False)
async def agent_chat_gone(http_request: Request):
    raise HTTPException(status_code=410, detail=_GONE["/api/v1/agent/chat"])
