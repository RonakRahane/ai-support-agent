from __future__ import annotations

import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_workspace_admin, verify_token
from app.api.dependencies.ownership import owned_agent_id
from app.core.account.roles import OWNER
from app.core.account.timezone import forget_account_timezone
from app.core.account.purge import (
    purge_account,
    purge_conversations,
    purge_knowledge,
)
from app.db.base import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/account", tags=["account"])


@router.get("/me")
async def whoami(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = (
        await db.execute(
            text(
                "SELECT email, role, display_timezone, workspace_name, created_at "
                "FROM users WHERE id = :user_id"
            ),
            {"user_id": user.id},
        )
    ).mappings().one_or_none()

    return {
        "id": user.id,
        "email": (row["email"] if row else None),
        "role": (row["role"] if row else OWNER),
        "display_timezone": (row["display_timezone"] if row else "UTC"),
        "workspace_name": (row["workspace_name"] if row else None),
        "created_at": (row["created_at"].isoformat() if row and row["created_at"] else None),
    }


class WorkspaceSettings(BaseModel):
    workspace_name: str | None = Field(default=None, max_length=80)
    display_timezone: str | None = Field(default=None, max_length=64)


@router.patch("/me")
async def update_workspace(
    req: WorkspaceSettings,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> dict:
    updates: dict[str, object] = {}

    if req.workspace_name is not None:
        name = req.workspace_name.strip()
        updates["workspace_name"] = name or None

    if req.display_timezone is not None:
        zone = req.display_timezone.strip()
        try:
            ZoneInfo(zone)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"'{zone}' is not a timezone. Use an IANA name such as Europe/London or Asia/Kolkata.",
            )
        updates["display_timezone"] = zone

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to change.")

    assignments = ", ".join(f"{column} = :{column}" for column in updates)
    await db.execute(
        text(f"UPDATE users SET {assignments} WHERE id = :user_id"),
        {**updates, "user_id": user.id},
    )
    await db.commit()
    if "display_timezone" in updates:
        await forget_account_timezone(user.id)
    logger.info("Account %s updated workspace settings: %s", user.id, sorted(updates))

    return await whoami(user=user, db=db)


@router.delete("/conversations")
async def delete_conversations(
    agent_id: str | None = Query(
        default=None,
        description="Narrow the purge to one agent. Omit to clear the whole account.",
    ),
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    scoped = await owned_agent_id(db, agent_id, user.id)
    result = await purge_conversations(db, user_id=user.id, agent_id=scoped)

    logger.info(
        "Purged %d conversations for %s (agent=%s); %d remaining.",
        result.deleted, user.id, scoped or "all", result.remaining,
    )
    return {"scope": scoped or "account", **result.as_dict()}


@router.delete("/knowledge")
async def delete_knowledge(
    agent_id: str | None = Query(
        default=None,
        description="Narrow the purge to one agent. Omit to clear the whole account.",
    ),
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    scoped = await owned_agent_id(db, agent_id, user.id)
    result = await purge_knowledge(db, user_id=user.id, agent_id=scoped)

    logger.info(
        "Purged %d knowledge sources for %s (agent=%s); %d remaining.",
        result.deleted, user.id, scoped or "all", result.remaining,
    )
    return {"scope": scoped or "account", **result.as_dict()}


@router.delete("")
async def delete_account(
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Erases the workspace in Postgres, Redis and object storage; the Clerk user and credit ledger stay."""
    result = await purge_account(db, user_id=user.id)

    logger.info(
        "Account purge for %s: %d remaining, %d ledger entries retained.",
        user.id, result["remaining"], result["credit_entries_retained"],
    )
    return result
