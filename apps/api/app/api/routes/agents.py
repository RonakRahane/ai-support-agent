import re
import uuid
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import verify_token, User, require_workspace_admin
from app.api.dependencies.ownership import owned_agent as _owned_agent, owned_agent_id
from app.db.base import get_db
from app.core.billing import model_access
from app.core.billing.limits import plan_slug_for, require_room_for_agent
from app.core.billing.plans import plan_names_on_sale
from app.core.agent.guardrails import normalise as normalise_guardrails
from app.core.agent.tuning import (
    ESCALATION_THRESHOLD_MAX,
    ESCALATION_THRESHOLD_MIN,
    TEMPERATURE_MAX,
    TEMPERATURE_MIN,
)
from app.db.models import Agent, LLMModel
from app.core.time import utc_now
from app.api.routes.agent_cards import AgentResponse, _agent_response, _agents_with_stats
from app.api.routes.agent_provisioning import _default_model, _ensure_user_exists

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


@router.get("/available-models")
async def list_available_models(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LLMModel)
        .where(LLMModel.is_enabled == True)  # noqa: E712
        .order_by(LLMModel.sort_order, LLMModel.display_name)
    )
    models = result.scalars().all()
    plan_slug = await plan_slug_for(db, user.id)
    names = await plan_names_on_sale(db) if plan_slug is not None else {}
    return [
        {
            "model_id": m.model_id,
            "display_name": m.display_name,
            "provider": m.provider,
            "is_default": m.is_default,
            "tier": m.tier,
            "credits_per_message": m.credits_per_message,
            # Shown but not selectable, so the merchant sees what an upgrade adds.
            "locked": plan_slug is not None and not model_access.plan_may_use(m.allowed_plans, plan_slug),
            "available_on": model_access.available_on(m.allowed_plans, names),
        }
        for m in models
    ]


async def _selectable_model(db: AsyncSession, requested: str, plan_slug: str | None) -> str:
    row = (
        await db.execute(select(LLMModel).where(LLMModel.model_id == requested))
    ).scalar_one_or_none()

    if row is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"'{requested}' is not a model this deployment offers. "
                "Choose one from /api/v1/agents/available-models."
            ),
        )
    if not row.is_enabled:
        raise HTTPException(
            status_code=400,
            detail=(
                f"'{requested}' has been disabled by the platform administrator "
                "and can no longer be selected."
            ),
        )
    if plan_slug is not None and not model_access.plan_may_use(row.allowed_plans, plan_slug):
        plans = model_access.available_on(row.allowed_plans, await plan_names_on_sale(db))
        raise HTTPException(status_code=402, detail=model_access.upgrade_message(row.display_name, plans))
    return row.model_id


class AgentCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, example="E-commerce Support Bot")
    description: Optional[str] = Field(None, example="Handles product inquiries and order status checks")
    system_prompt: Optional[str] = Field(
        "You are a helpful, professional AI support assistant.",
        example="You are an expert customer service assistant for Acme Store."
    )
    model: str = Field("gpt-4o", example="gpt-4o")
    avatar: Optional[str] = Field(None, example="🤖")
    config: Optional[dict[str, Any]] = Field(default_factory=dict)


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AgentUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = None
    avatar: Optional[str] = None
    is_active: Optional[bool] = None
    config: Optional[dict[str, Any]] = None
    temperature: Optional[float] = Field(
        None, ge=TEMPERATURE_MIN, le=TEMPERATURE_MAX,
        description="Sampling temperature for this agent's turn, prose included.",
    )
    escalation_threshold: Optional[float] = Field(
        None, ge=ESCALATION_THRESHOLD_MIN, le=ESCALATION_THRESHOLD_MAX,
        description=(
            "Refuse a drafted answer whose self-reported confidence is below "
            "this, and hand the customer to a human instead."
        ),
    )
    support_available: Optional[bool] = Field(
        None,
        description=(
            "Whether a person is available right now to take a live chat. It "
            "decides what the widget offers when the agent cannot answer: a "
            "live conversation, or an email address and a ticket."
        ),
    )
    escalation_alerts_enabled: Optional[bool] = Field(
        None,
        description="Whether to send an email alert when a conversation is handed off to a person.",
    )
    escalation_email: Optional[str] = Field(
        None,
        max_length=255,
        description=(
            "Email address for hand-off alerts. Null falls back to the verified "
            "account signup email."
        ),
    )

    @field_validator("escalation_email", mode="before")
    @classmethod
    def _blank_email_to_none(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            if not _EMAIL_RE.match(stripped):
                raise ValueError("Enter a valid email address.")
            return stripped
        raise ValueError("Enter a valid email address.")
    guardrails: Optional[dict[str, Any]] = Field(
        None,
        description=(
            "What this agent refuses to say, and to engage with, per category: "
            "{'sexual': {'outbound': true, 'inbound': true}, ...}. Normalised "
            "before it is stored, so an unknown category is dropped rather "
            "than saved as a setting nothing reads."
        ),
    )
    refund_window_days: Optional[int] = Field(
        None, ge=0, le=3650,
        description="Number of days from the anchor date in which an order is eligible for a refund.",
    )
    refund_window_anchor: Optional[Literal["delivery_date", "order_date"]] = Field(
        None,
        description="Date used as the start of the refund window: 'delivery_date' or 'order_date'.",
    )


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(verify_token),
) -> list[AgentResponse]:
    await _ensure_user_exists(db, current_user.id)

    output: list[AgentResponse] = []
    for agent, stats in await _agents_with_stats(db, current_user.id):
        output.append(
            _agent_response(agent, stats)
        )

    return output


def _refuse_config(config: dict | None) -> None:
    """config is written only by validating endpoints; accepting it here would bypass the domain ceiling."""
    if config:
        raise HTTPException(
            status_code=422,
            detail=(
                "config cannot be set here. Use PUT /api/v1/agents/{id}/origins for allowed "
                "domains and the /api/v1/agents/{id}/widget endpoints for the widget design."
            ),
        )


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    req: AgentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(verify_token),
) -> AgentResponse:
    _refuse_config(req.config)
    await _ensure_user_exists(db, current_user.id)
    await require_room_for_agent(db, current_user.id)

    plan_slug = await plan_slug_for(db, current_user.id)
    model = (
        await _selectable_model(db, req.model, plan_slug)
        if "model" in req.model_fields_set
        else await _default_model(db, plan_slug)
    )

    new_id = f"agent_{uuid.uuid4().hex[:12]}"
    agent = Agent(
        id=new_id,
        user_id=current_user.id,
        name=req.name,
        description=req.description,
        system_prompt=req.system_prompt,
        model=model,
        avatar=req.avatar or "🤖",
        is_active=True,
        config={},
    )
    db.add(agent)
    await db.commit()

    return _agent_response(agent)


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(verify_token),
) -> AgentResponse:
    found = await _agents_with_stats(db, current_user.id, agent_id=agent_id)
    if not found:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent, stats = found[0]

    return _agent_response(agent, stats)


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: str,
    req: AgentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(verify_token),
) -> AgentResponse:
    agent = await _owned_agent(db, agent_id, current_user.id)

    _refuse_config(req.config)

    if req.name is not None:
        agent.name = req.name
    if req.description is not None:
        agent.description = req.description
    if req.system_prompt is not None:
        agent.system_prompt = req.system_prompt
    if req.model is not None and req.model != agent.model:
        agent.model = await _selectable_model(
            db, req.model, await plan_slug_for(db, current_user.id),
        )
    if req.avatar is not None:
        agent.avatar = req.avatar
    if req.guardrails is not None:
        agent.guardrails = normalise_guardrails(req.guardrails)
    if req.is_active is not None:
        agent.is_active = req.is_active
    if req.temperature is not None:
        agent.temperature = req.temperature
    if req.escalation_threshold is not None:
        agent.escalation_threshold = req.escalation_threshold
    if req.support_available is not None and req.support_available != agent.support_available:
        agent.support_available = req.support_available
        agent.support_available_at = utc_now()
    if req.escalation_alerts_enabled is not None:
        agent.escalation_alerts_enabled = req.escalation_alerts_enabled
    if "escalation_email" in req.model_fields_set:
        agent.escalation_email = str(req.escalation_email) if req.escalation_email else None
    if "refund_window_days" in req.model_fields_set or "refund_window_anchor" in req.model_fields_set:
        cfg = dict(agent.config or {})
        if "refund_window_days" in req.model_fields_set:
            if req.refund_window_days is None:
                cfg.pop("refund_window_days", None)
            else:
                cfg["refund_window_days"] = req.refund_window_days
        if "refund_window_anchor" in req.model_fields_set:
            if req.refund_window_anchor is None:
                cfg.pop("refund_window_anchor", None)
            else:
                cfg["refund_window_anchor"] = req.refund_window_anchor
        agent.config = cfg

    agent.updated_at = utc_now()
    await db.commit()

    _, stats = (await _agents_with_stats(db, current_user.id, agent_id=agent.id))[0]

    return _agent_response(agent, stats)


AGENT_DELETE_MAX_PAGES = 20


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_workspace_admin),
) -> None:
    """Knowledge, then conversations, then the agent row: originals and Redis buffers are found via rows."""
    from sqlalchemy import delete as sql_delete

    from app.core.account.purge import purge_agent_cache, purge_conversations, purge_knowledge

    await owned_agent_id(db, agent_id, current_user.id)

    for _ in range(AGENT_DELETE_MAX_PAGES):
        knowledge = await purge_knowledge(db, user_id=current_user.id, agent_id=agent_id)
        conversations = await purge_conversations(db, user_id=current_user.id, agent_id=agent_id)
        if knowledge.complete and conversations.complete:
            break
    else:
        await db.commit()
        raise HTTPException(
            status_code=409,
            detail="This agent holds a lot of data and is still being deleted. Try again in a moment.",
        )

    await purge_agent_cache(agent_id)
    await db.execute(
        sql_delete(Agent).where(Agent.id == agent_id, Agent.user_id == current_user.id)
    )
    await db.commit()
