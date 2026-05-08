"""These are hard deletes, but the credit ledger stays."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_workspace_admin
from app.api.dependencies.ownership import owned_agent_id
from app.api.routes.inbox import _NOT_FOUND as TICKET_NOT_FOUND
from app.core.account.purge import TRAFFIC_INTERNAL, purge_conversations
from app.core.account.purge_rows import delete_ticket, delete_trace
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["deletes"])

CONVERSATION_NOT_FOUND = "Conversation not found"
TRACE_NOT_FOUND = "Trace not found"


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        chat = str(uuid.UUID(conversation_id))
    except ValueError:
        raise HTTPException(status_code=404, detail=CONVERSATION_NOT_FOUND) from None

    if not (await purge_conversations(db, user_id=user.id, ids=[chat])).deleted:
        raise HTTPException(status_code=404, detail=CONVERSATION_NOT_FOUND)
    logger.info("Conversation %s deleted by %s.", chat, user.id)


@router.delete("/conversations")
async def delete_test_chats(
    agent_id: str = Query(...),
    traffic: str = Query(..., pattern=f"^{TRAFFIC_INTERNAL}$"),
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """One page of the agent's test chats; the client repeats it until `complete`."""
    scoped = await owned_agent_id(db, agent_id, user.id)
    result = await purge_conversations(db, user_id=user.id, agent_id=scoped, traffic=traffic)

    logger.info(
        "Deleted %d test chats of agent %s for %s; %d remaining.",
        result.deleted, scoped, user.id, result.remaining,
    )
    return {"scope": scoped, **result.as_dict()}


@router.delete("/traces/{trace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_trace_record(
    trace_id: str,
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    if not await delete_trace(db, user_id=user.id, trace_id=trace_id):
        raise HTTPException(status_code=404, detail=TRACE_NOT_FOUND)
    logger.info("Trace %s deleted by %s.", trace_id, user.id)


@router.delete("/inbox/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_support_ticket(
    ticket_id: str,
    agent_id: str | None = Query(default=None),
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    if not await delete_ticket(db, user_id=user.id, ticket_id=ticket_id, agent_id=agent_id):
        raise HTTPException(status_code=404, detail=TICKET_NOT_FOUND)
    logger.info("Ticket %s deleted by %s.", ticket_id, user.id)
