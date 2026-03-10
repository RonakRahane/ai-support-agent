from __future__ import annotations

import re


AGENT_REQUESTED = "agent_requested"
CUSTOMER_REQUESTED = "customer_requested"
KNOWLEDGE_GAP = "knowledge_gap"
SOURCES_CONFLICT = "sources_conflict"
LOW_CONFIDENCE = "low_confidence"
VERIFICATION_FAILED = "verification_failed"
BUDGET_EXCEEDED = "budget_exceeded"
PROVIDER_UNAVAILABLE = "provider_unavailable"
UNGROUNDED_REPLY = "ungrounded_reply"
NO_RESULT = "no_result"
GUARDRAIL_SELF_HARM = "guardrail_self_harm"
LEGAL_MATTER = "legal_matter"

ALL_CODES = (
    AGENT_REQUESTED, CUSTOMER_REQUESTED, KNOWLEDGE_GAP, SOURCES_CONFLICT,
    LOW_CONFIDENCE, VERIFICATION_FAILED, BUDGET_EXCEEDED, PROVIDER_UNAVAILABLE,
    UNGROUNDED_REPLY, NO_RESULT, GUARDRAIL_SELF_HARM, LEGAL_MATTER,
)

_CHECK_TO_CODE = {
    "conflict": SOURCES_CONFLICT,
    "confidence_floor": LOW_CONFIDENCE,
}

_PERSON = (
    r"(human(?: agent)?|real person|live agent|support agent|representative"
    r"|(?:a |some)?person|someone|somebody)"
)
_REQUEST_VERB = r"\b(asks?|asked|asking|requests?|requested|wants?|wanted|demands?|insist\w*|prefers?)\b"
_TALK_TO = r"[^.]{0,30}?\b(speak|talk|chat|be connected|be transferred|connect|transfer)\b[^.]{0,20}?\b(to|with)\b[^.]{0,20}?\b"
_OBJECT = r"(?:\s+\w+)?\s+(?:(?:for|with|to|on)\s+)?(?:(?:a|an|the)\s+)?"
_ASKED_FOR_A_PERSON = re.compile(
    _REQUEST_VERB + "(?:" + _TALK_TO + _PERSON + "|" + _OBJECT + _PERSON + r"\b)",
    re.I,
)

_SEARCH_TOOLS = ("search_kb", "search_kb_keyword")


def searches_found_nothing(tool_calls: list[dict]) -> bool:
    searched = False
    for call in tool_calls or []:
        if call.get("tool_name") not in _SEARCH_TOOLS:
            continue
        searched = True
        data = call.get("result") or {}
        found = isinstance(data, dict) and data.get("chunks") and not data.get("below_threshold")
        if call.get("success", True) and found and not data.get("low_relevance"):
            return False
    return searched


def code_for_agent_escalation(reason: str, tool_calls: list[dict]) -> str:
    if _ASKED_FOR_A_PERSON.search(reason or ""):
        return CUSTOMER_REQUESTED
    if searches_found_nothing(tool_calls):
        return KNOWLEDGE_GAP
    return AGENT_REQUESTED


def code_for_rejected_draft(failed_checks: list[str]) -> str:
    for check in failed_checks or []:
        if check in _CHECK_TO_CODE:
            return _CHECK_TO_CODE[check]
    return VERIFICATION_FAILED


_WHAT_HAPPENED = {
    AGENT_REQUESTED: "I wasn't able to sort this out myself",
    CUSTOMER_REQUESTED: "You asked for a person",
    KNOWLEDGE_GAP: "I couldn't find anything about that in our help content",
    SOURCES_CONFLICT: "Our information on this isn't consistent, and I'd rather not guess",
    LOW_CONFIDENCE: "I found some information, but I'm not confident it fully answers your question",
    VERIFICATION_FAILED: "I couldn't back up an answer well enough to be sure it's right",
    BUDGET_EXCEEDED: "This one needs more digging than I can do here",
    PROVIDER_UNAVAILABLE: "I'm having trouble on my side right now",
    UNGROUNDED_REPLY: "I wasn't able to put together a reliable answer",
    NO_RESULT: "I wasn't able to put together a reliable answer",
    GUARDRAIL_SELF_HARM: "I am not the right help for this",
    LEGAL_MATTER: "I'm sorry this has come to that — a legal matter needs a person rather than me",
}

_WHAT_NEXT_WITH_TICKET = (
    ", so I've passed this to our support team — a team member will pick it "
    "up from here and get back to you. Your reference is {ticket}."
)
_WHAT_NEXT_NO_TICKET = (
    ", so I've passed this to our support team — a team member will pick it "
    "up from here and get back to you."
)
# On the widget: in this chat while someone is online, else by email via the card under the sentence.
_WHAT_NEXT_ONLINE = (
    ", so I've passed this to our support team — someone will reply right here "
    "in this chat.{ref}"
)
_WHAT_NEXT_OFFLINE = (
    ", so I've passed this to our support team. Nobody is online right now: "
    "leave your email below and they'll reply to you there.{ref}"
)
_PROVIDER_NEXT = (
    ". I've logged your question for our support team{ref}, and you're also "
    "welcome to try again in a moment."
)

_LEAK = re.compile(
    r"\b(search_kb|submit_answer|ask_clarification|escalate_to_human|tool_call|"
    r"knowledge[_ ]base search|confidence (score|threshold)|verification (gate|failed)|"
    r"provider|api key|model)\b",
    re.I,
)


GUARDRAIL_CODES = frozenset({GUARDRAIL_SELF_HARM})


def offer_message(code: str, *, human_available: bool) -> str:
    happened = _WHAT_HAPPENED.get(code, _WHAT_HAPPENED[NO_RESULT])
    if human_available:
        return (
            f"{happened}. Our team is online — would you like me to pass this "
            "to them? They can reply right here in this chat."
        )
    return (
        f"{happened}. Nobody is online at the moment, but I can pass this to "
        "the team — leave your email and they'll get back to you there. Would "
        "you like that?"
    )


# Narrower than RFC 5322 on purpose: the dashboard builds a mailto: link, and ? & , < or spaces
# would let a visitor add a cc, a subject or another recipient.
_PLAIN_EMAIL = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


def plausible_email(value: str) -> bool:
    return bool(value) and len(value) <= 200 and bool(_PLAIN_EMAIL.match(value))


def with_contact(context: dict | None, reason: str, contact: str) -> tuple[dict, str]:
    """Returns copies (SQLAlchemy saves JSONB only on reassignment); the address is the only reply channel."""
    context = dict(context or {})
    classification = dict(context.get("classification") or {})
    previous = classification.get("contact")
    classification["contact"] = contact
    context["classification"] = classification

    if previous and previous != contact and f"Contact: {previous}" in reason:
        reason = reason.replace(f"Contact: {previous}", f"Contact: {contact}")
    elif f"Contact: {contact}" not in reason:
        reason = f"{reason.rstrip()} Contact: {contact}"
    return context, reason


def customer_message(
    code: str,
    *,
    ticket_id: str | None,
    written_by_model: str | None = None,
    human_available: bool | None = None,
) -> str:
    reference = f" Your reference is {ticket_id}." if ticket_id else ""
    if written_by_model:
        text = " ".join(written_by_model.split()).strip()
        if text and not _LEAK.search(text) and len(text) <= 600:
            if not text.endswith((".", "!", "?")):
                text += "."
            return text + reference

    happened = _WHAT_HAPPENED.get(code, _WHAT_HAPPENED[NO_RESULT])
    if code == PROVIDER_UNAVAILABLE:
        return happened + _PROVIDER_NEXT.format(ref=f" (reference {ticket_id})" if ticket_id else "")
    if code == GUARDRAIL_SELF_HARM:
        return (
            f"{happened}, and I do not want to leave you with a bot. I am passing "
            f"this to a person now.{reference} If you are in immediate danger, "
            f"please contact your local emergency services."
        )
    if human_available is not None:
        return happened + (_WHAT_NEXT_ONLINE if human_available else _WHAT_NEXT_OFFLINE).format(ref=reference)
    tail = _WHAT_NEXT_WITH_TICKET.format(ticket=ticket_id) if ticket_id else _WHAT_NEXT_NO_TICKET
    return happened + tail
