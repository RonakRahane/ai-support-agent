import hashlib
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.core.billing.limits import plan_for, require_room_for_domains
from app.core.security.origins import ORIGIN_ALLOWLIST_KEY, normalise_entry
from app.core.security.public_auth import (
    PUBLIC_KEY_PREFIX,
    new_public_key,
    require_registered_origin_if_present,
)
from app.core.security.rate_limit_http import limit_by_ip, limit_by_user
from app.core.time import utc_now
from app.core.widget.config import published_design
from app.core.widget.preview_proxy import PreviewRefused, preview_page
from app.db.base import get_db, release_connection_for_model_call
from app.db.models import Agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


class OriginsRequest(BaseModel):
    origins: list[str] = Field(default_factory=list, max_length=50)


@router.get("/{agent_id}/origins")
async def get_agent_origins(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, current_user.id)

    return {"origins": (agent.config or {}).get(ORIGIN_ALLOWLIST_KEY, [])}


@router.get(
    "/{agent_id}/preview-proxy",
    dependencies=[Depends(limit_by_user("upload"))],
)
async def preview_merchant_page(
    agent_id: str,
    url: str = Query(..., max_length=2000),
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """SSRF-guarded fetch returned as JSON for a sandboxed iframe, never served as a page on this origin."""
    await _owned_agent(db, agent_id, current_user.id)
    await release_connection_for_model_call(db)
    try:
        return await preview_page(url)
    except PreviewRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/{agent_id}/widget-key")
async def get_agent_widget_key(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, current_user.id)
    return {
        "public_key": agent.public_key,
        "rotated_at": agent.public_key_rotated_at.isoformat()
        if agent.public_key_rotated_at
        else None,
        "legacy_agent_id_accepted": agent.public_key_rotated_at is None,
        "widget_first_seen_at": agent.widget_first_seen_at.isoformat()
        if agent.widget_first_seen_at
        else None,
        "widget_last_seen_at": agent.widget_last_seen_at.isoformat()
        if agent.widget_last_seen_at
        else None,
        "widget_last_origin": agent.widget_last_origin,
    }


@router.post("/{agent_id}/widget-key/rotate")
async def rotate_agent_widget_key(
    agent_id: str,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Tokens carry a fingerprint of the key, so a new key ends every live session and the raw-id snippet."""
    agent = await _owned_agent(db, agent_id, current_user.id)

    agent.public_key = new_public_key()
    agent.public_key_rotated_at = utc_now()
    agent.updated_at = utc_now()
    await db.commit()
    await db.refresh(agent)

    logger.info("Widget key rotated for agent %s by %s", agent.id, current_user.id)
    return {
        "public_key": agent.public_key,
        "rotated_at": agent.public_key_rotated_at.isoformat(),
        "legacy_agent_id_accepted": False,
    }


@router.put("/{agent_id}/origins")
async def set_agent_origins(
    agent_id: str,
    req: OriginsRequest,
    current_user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    # Locked: the widget routes rewrite the same config, and an unlocked merge loses the first write.
    agent = await _owned_agent(db, agent_id, current_user.id, lock=True)

    cleaned: list[str] = []
    rejected: list[str] = []
    for raw in req.origins:
        if not (raw or "").strip():
            continue
        entry = normalise_entry(raw)
        if entry is None:
            rejected.append(raw.strip())
        elif entry not in cleaned:
            cleaned.append(entry)
    if rejected:
        raise HTTPException(
            status_code=422,
            detail=(
                "These are not domains a browser could send as an Origin: "
                + ", ".join(repr(r) for r in rejected[:5])
                + ". Use a host like shop.example.com or localhost:3001 — no spaces, "
                "no path — optionally with http:// or https://."
            ),
        )

    require_room_for_domains(await plan_for(db, current_user.id), len(cleaned))

    agent.config = {**(agent.config or {}), ORIGIN_ALLOWLIST_KEY: cleaned}
    agent.updated_at = utc_now()
    await db.commit()

    logger.info("Agent %s origin allowlist set to %d domain(s).", agent_id, len(cleaned))
    return {"origins": cleaned}


async def _powered_by_badge(db: AsyncSession, user_id: str) -> bool:
    plan = await plan_for(db, user_id)
    return bool(plan and plan.powered_by_badge)


@router.get("/public/{agent_id}/config", dependencies=[Depends(limit_by_ip("config"))])
async def get_public_agent_config(
    agent_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    lookup = (
        select(Agent).where(Agent.public_key == agent_id)
        if agent_id.startswith(PUBLIC_KEY_PREFIX)
        else select(Agent).where(Agent.id == agent_id)
    )
    result = await db.execute(lookup)
    agent = result.scalars().first()

    # Preflight: the widget mounts only if this succeeds, so the allowlist applies here too.
    # Vary: Origin because the answer depends on it and is cacheable.
    if agent is not None:
        require_registered_origin_if_present(agent, request.headers.get("origin"))

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found.",
        )

    # Published design only: the draft (widget_draft) must never be served to a live storefront.
    design = published_design(agent.config)
    payload = {
        "agent_id": agent.id,
        "name": agent.name or "Fin AI Agent",
        "greeting": design["greeting"],
        "layout": design["layout"],
        "shape": design["shape"],
        "style": design["style"],
        "color1": design["color1"],
        "color2": design["color2"],
        "icon": design["icon"],
        "icon_color": design["iconColor"],
        "size": design["size"],
        "shadow": design["shadow"],
        "rings": design["rings"],
        "placeholder": design["placeholder"],
        "position": design["position"],
        "offset": design["offset"],
        "theme": design["theme"],
        "bar_theme": design["barTheme"],
        "panel_surface": design["panelSurface"],
        "suggestions": design["suggestions"],
        "show_suggestions": design["showSuggestions"],
        "show_sources": design["showSources"],
        "show_activity": design["showActivity"],
        "bar_width": design["barWidth"],
        "bar_height": design["barHeight"],
        "panel_height": design["panelHeight"],
        "privacy_url": design["privacyUrl"],
        "powered_by": await _powered_by_badge(db, agent.user_id),
    }

    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    etag = f'W/"{hashlib.sha256(body.encode()).hexdigest()[:32]}"'

    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={"ETag": etag})

    return Response(
        content=body,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=60", "Vary": "Origin"},
    )
