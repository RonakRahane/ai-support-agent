import logging
import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.agent.classifier import classify_query
from app.core.agent import guardrails
from app.core.agent.handoff_ticket import SELF_HARM_POLICY
from app.core.agent.policies import PolicyEngine, PolicyResult
from app.db.transient import reraise_if_transient

logger = logging.getLogger(__name__)


async def classify_node(state: dict, db: AsyncSession) -> dict:
    t = time.time()

    context = ""
    messages = state.get("messages", [])
    if messages:
        recent = messages[-2:]
        context = "\n".join(f"{m['role']}: {m['content']}" for m in recent)

    classification = await classify_query(state["query"], context)

    duration_ms = int((time.time() - t) * 1000)

    trace_entry = {
        "action": "classified",
        "reasoning": f"Category: {classification['category']}, Intent: {classification['intent']} (via {classification.get('classifier', 'unknown')})",
        "input_data": {"query": state["query"]},
        "output_data": classification,
        "duration_ms": duration_ms,
    }

    existing_traces = state.get("trace_entries", [])

    return {
        "classification": classification,
        "trace_entries": existing_traces + [trace_entry],
    }


async def _guardrail_settings(db: AsyncSession, state: dict) -> dict | None:
    """Returns None (the safe defaults) on a failed lookup, so an error never switches safety checks off."""
    # A door's snapshot already read the column; None there means the agent's defaults.
    if state.get("guardrails") is not None or state.get("agent_snapshot") is not None:
        return state.get("guardrails")
    agent_id = state.get("agent_id")
    if not agent_id:
        return None
    try:
        from app.db.models import Agent

        return await db.scalar(select(Agent.guardrails).where(Agent.id == agent_id))
    except Exception as exc:
        reraise_if_transient(exc)
        logger.exception("Could not read guardrails for agent %s — using defaults.", agent_id)
        return None


async def check_policy_node(state: dict, db: AsyncSession, *, screened: bool = False) -> dict:
    """Inbound only; when screened, a keyword hit is held as keyword_hit for the message screen to decide."""
    t = time.time()

    engine = PolicyEngine(db)
    result = await engine.evaluate(state["query"], state["user_id"])
    held: PolicyResult | None = None

    if result.blocked and result.screen_decides and screened:
        # Only a suspicion: "how do I rotate my API key?" is a question, so the screen decides.
        held, result = result, PolicyResult(blocked=False)

    if not result.blocked:
        keyword = _keyword_refusal(state["query"], await _guardrail_settings(db, state))
        if keyword is not None and result.handoff:
            # A hand-off already reaches a person; only self-harm overrides it, for its crisis reply and ticket.
            result = keyword if keyword.policy_name == SELF_HARM_POLICY else result
        elif keyword is not None and screened:
            # A guardrail hit outranks a policy suspicion; the screen still sees the policy flag.
            held = keyword
        elif keyword is not None:
            result = keyword

    duration_ms = int((time.time() - t) * 1000)

    if held is not None:
        reasoning = f"Blocked: False; {held.policy_name} keywords matched, so the message screen decides"
    elif result.handoff:
        reasoning = f"Handed to a person by {result.policy_name}"
    else:
        reasoning = f"Blocked: {result.blocked}" + (f" by {result.policy_name}" if result.blocked else "")
    trace_entry = {
        "action": "policy_checked",
        "reasoning": reasoning,
        "input_data": {"query": state["query"]},
        "output_data": result.to_dict() | ({"keyword_hit": held.to_dict()} if held else {}),
        "policy_applied": result.policy_name,
        "duration_ms": duration_ms,
    }

    existing_traces = state.get("trace_entries", [])

    update = {
        "policy_result": result.to_dict(),
        "trace_entries": existing_traces + [trace_entry],
    }

    if held is not None:
        update["keyword_hit"] = held.to_dict()
    if result.blocked:
        update.update(refusal_update(result))

    return update


def _keyword_refusal(query: str, settings: dict | None) -> PolicyResult | None:
    verdict = guardrails.check(query, direction="inbound", settings=settings)
    if verdict.blocked:
        return PolicyResult(
            blocked=True,
            policy_name=f"guardrail:{verdict.category}",
            reason=f"Inbound message matched the {verdict.category} guardrail.",
            suggested_response=verdict.refusal,
        )
    if guardrails.abuse_only(query):
        # Insults alone get a calm reply asking what went wrong, not a search and a ticket.
        return PolicyResult(
            blocked=True,
            policy_name=guardrails.ABUSE_ONLY_POLICY,
            reason="Inbound message was only abusive language.",
            suggested_response=guardrails.CATALOGUE[guardrails.CATEGORY_ABUSE].refusal,
        )
    return None


def refusal_update(result: PolicyResult) -> dict:
    return {
        "answer": result.suggested_response,
        "citations": [],
        "confidence": {
            "score": 0.0,
            "action": "blocked",
            "factors": {},
            "reasoning": f"Blocked by policy: {result.policy_name}",
        },
    }
