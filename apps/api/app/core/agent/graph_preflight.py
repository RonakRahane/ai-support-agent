from __future__ import annotations

import logging
from typing import Any

from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.agent.graph_state import NODE_PREFLIGHT, AgentState, _runtime, replaying
from app.core.agent.greeting import GREETED, GREETING, greeting_reply, is_greeting
from app.core.agent.handoff_ticket import policy_handoff
from app.core.agent.nodes import check_policy_node, classify_node
from app.core.agent.phases import emit_phase
from app.core.agent.tuning import load_agent_tuning
from app.core.billing import model_access
from app.core.billing.metering import is_unbilled
from app.core.billing.plans import INTERNAL_PLAN_SLUG
from app.core.billing.pricing import message_price
from app.core.billing.spend_reads import read_spend_state
from app.core.billing.usage import FEATURE_CONVERSATIONS
from app.db.transient import reraise_if_transient

logger = logging.getLogger(__name__)


# Shown to shoppers at a plan limit: blames no one and leaks no billing state.
QUOTA_BLOCKED_MESSAGE = (
    "Live chat support is temporarily unavailable for this store. "
    "Please reach out to the store directly and they'll be happy to help."
)
from app.core.billing.usage import MERCHANT_QUOTA_MESSAGE  # noqa: E402 — beside the shopper sentence it pairs with
from app.core.billing import ceiling as daily_ceiling  # noqa: E402


async def _agent_model(runtime: Any, state: AgentState) -> str | None:
    """The agent's own model: the snapshot's when one was passed, else the agent row's."""
    snapshot = state.get("agent_snapshot")
    if snapshot is not None:
        return snapshot.get("model")
    return (await load_agent_tuning(
        runtime._db, user_id=state["user_id"], agent_id=state["agent_id"],
    )).model


async def _model_off_plan(runtime: Any, state: AgentState, account, model: str | None) -> dict | None:
    """When the account's plan may not use the agent's model: the trace entry for the switch, and the
    agent's stored model reset to the plan's default, so a downgrade never keeps a model it no longer pays for."""
    if not get_settings().BILLING_ENABLED:
        return None
    try:
        plan_slug = account.plan.slug if account is not None else await runtime._usage.get_plan_slug(state["user_id"])
    except Exception as exc:
        reraise_if_transient(exc)
        logger.exception("Could not read the plan for %s — not checking its model.", state["user_id"])
        return None
    if plan_slug == INTERNAL_PLAN_SLUG:
        return None
    replacement = await model_access.replacement_model(runtime._db, model, plan_slug)
    if replacement is None:
        return None
    if not replaying(runtime) and state.get("agent_id") and isinstance(runtime._db, AsyncSession):
        try:
            async with runtime._db.begin_nested():
                await model_access.reset_agent_model(
                    runtime._db, user_id=state["user_id"], agent_id=state["agent_id"],
                    disallowed=model, replacement=replacement,
                )
        except Exception as exc:
            reraise_if_transient(exc)
            logger.exception("Could not store the reset model for agent %s.", state.get("agent_id"))
    return {
        "model": replacement,
        "entry": {
            "action": "model_reset",
            "reasoning": (
                f"The {plan_slug} plan may not use {model or 'the deployment model'}, so this message was "
                f"answered on {replacement} and the agent was moved to it."
            ),
            "output_data": {"from": model, "to": replacement, "plan": plan_slug},
        },
    }


async def preflight(state: AgentState, config: RunnableConfig) -> dict:
    emit_phase(NODE_PREFLIGHT)
    runtime = _runtime(config)
    entries = list(state.get("trace_entries") or [])

    account = await read_spend_state(
        runtime._db, user_id=state["user_id"], agent_id=state.get("agent_id"),
        account=get_settings().BILLING_ENABLED and not is_unbilled(),
    )

    # The daily ceiling runs first: no plan is exempt from it, and `internal` skips credits entirely.
    refuse, used, ceiling = await daily_ceiling.exceeded(
        runtime._db, state.get("agent_id")
    )
    if refuse:
        reason = (
            f"Agent {state.get('agent_id')} has handled {used} messages since midnight UTC, "
            f"which is its daily ceiling of {ceiling}."
        )
        entries.append({
            "action": "daily_ceiling_checked",
            "reasoning": reason,
            "output_data": {"used": used, "ceiling": ceiling},
        })
        hours = daily_ceiling.hours_until_reset()
        return {
            "halt": "quota_exceeded",
            "response_type": "quota_exceeded",
            "answer": (
                f"This agent has reached its daily limit of {ceiling} messages. It resets at "
                f"midnight UTC, in about {hours} hour{'s' if hours != 1 else ''}; "
                "until then your customers are told chat is unavailable."
                if state.get("source") == "dashboard"
                else QUOTA_BLOCKED_MESSAGE
            ),
            "citations": [],
            "confidence": {
                "score": 0.0,
                "action": "quota_exceeded",
                "factors": {},
                "reasoning": reason,
            },
            "trace_entries": entries,
        }

    model = await _agent_model(runtime, state)
    off_plan = await _model_off_plan(runtime, state, account, model)
    if off_plan is not None:
        model = off_plan["model"]
        entries.append(off_plan["entry"])
    # Priced up front and recorded on the run, so a model switched mid-conversation cannot change this answer's cost.
    price = await message_price(runtime._db, model)
    # A free improvement check spends no credit, so an empty balance must not refuse it.
    quota = None if is_unbilled() else await runtime._usage.check_quota(
        state["user_id"], FEATURE_CONVERSATIONS, credits=price.credits, account=account,
    )
    if quota is not None and not quota.allowed:
        entries.append({
            "action": "quota_checked",
            "reasoning": quota.reason,
            "output_data": quota.to_dict(),
        })
        merchant_facing = state.get("source") == "dashboard"
        return {
            "halt": "quota_exceeded",
            "response_type": "quota_exceeded",
            "answer": MERCHANT_QUOTA_MESSAGE if merchant_facing else (quota.message or QUOTA_BLOCKED_MESSAGE),
            "citations": [],
            "confidence": {
                "score": 0.0,
                "action": "quota_exceeded",
                "factors": {},
                "reasoning": quota.reason,
            },
            "trace_entries": entries,
        }

    if is_greeting(state.get("query")):
        entries.append({
            "action": "greeted",
            "reasoning": "The message was only a greeting, so it was answered without the agent.",
            "input_data": {"query": state.get("query")},
        })
        return {
            "halt": GREETED,
            "response_type": GREETING,
            "answer": greeting_reply(state["query"]),
            "citations": [],
            "classification": {"category": "general", "intent": GREETING},
            "confidence": {
                "score": 1.0,
                "action": GREETING,
                "factors": {},
                "reasoning": "A fixed reply to a greeting; there was nothing to look up.",
            },
            "trace_entries": entries,
        }

    classification_inline: dict | None = None
    if replaying(runtime):
        entries.append({
            "action": "classified",
            "reasoning": "Not classified: a replay test skips the classifier's model call.",
            "input_data": {"query": state.get("query")},
            "output_data": {"skipped": "replay"},
        })
    elif hasattr(runtime, "start_classification"):
        runtime.start_classification(
            classify_node({**state, "trace_entries": []}, runtime._db)
        )
    else:
        classification_inline = await classify_node({**state, "trace_entries": []}, runtime._db)

    commerce_available = await runtime.resolve_commerce_tools(state["user_id"])

    work: dict = {**state, "trace_entries": entries}
    snapshot = state.get("agent_snapshot")
    work["guardrails"] = (
        snapshot.get("guardrails") if snapshot is not None
        else await _load_guardrails(runtime, state.get("agent_id"))
    )
    screens = _screens(runtime)
    work.update(await check_policy_node(work, runtime._db, screened=screens))

    update = {
        "policy_result": work.get("policy_result", {}),
        "commerce_tools_available": commerce_available,
        "trace_entries": work.get("trace_entries", entries),
        "guardrails": work.get("guardrails"),
        "message_price": price.to_state(),
    }
    if off_plan is not None:
        update["answer_model"] = off_plan["model"]
    if work.get("keyword_hit"):
        update["keyword_hit"] = work["keyword_hit"]
    if classification_inline is not None:
        update["classification"] = classification_inline.get("classification", {})
        update["trace_entries"] = list(update["trace_entries"]) + list(
            classification_inline.get("trace_entries") or []
        )

    policy = work.get("policy_result", {})
    if policy.get("handoff"):
        update.update(policy_handoff(policy))
    elif policy.get("blocked"):
        update["halt"] = "blocked"
        update["response_type"] = "blocked"
        update["answer"] = policy.get("suggested_response") or (
            "I can only help with questions about your order and this shop."
        )
    elif screens:
        # Keywords miss many wordings: the model screens the message in parallel, and agent_loop waits for its
        # verdict before anything the model wrote can reach the customer.
        runtime.start_screen(work)
    return update


def _screens(runtime: Any) -> bool:
    return (
        get_settings().AGENT_SCREEN_MESSAGES
        and not replaying(runtime)
        and hasattr(runtime, "start_screen")
    )


async def _load_guardrails(runtime: Any, agent_id: str | None) -> dict | None:
    """None on failure means the defaults (every outbound check on), so a failed read never fails open."""
    if not agent_id:
        return None
    try:
        from sqlalchemy import select

        from app.db.models import Agent

        return await runtime._db.scalar(
            select(Agent.guardrails).where(Agent.id == agent_id)
        )
    except Exception as exc:
        reraise_if_transient(exc)
        logger.exception(
            "Could not read guardrails for agent %s — the defaults apply.", agent_id
        )
        return None
