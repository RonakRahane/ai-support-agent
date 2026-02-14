import logging
import re

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.agent.handoff import LEGAL_MATTER
from app.core.security.privacy import PRIVATE_INFORMATION_REFUSAL
from app.db.models import Policy

logger = logging.getLogger(__name__)


# Words that tie a legal remark to this business rather than to the customer's own affairs.
_ABOUT_THE_BUSINESS = (
    r"\b(?:orders?|ordered|refund\w*|deliver\w*|parcels?|packages?|ship\w*|purchas\w*|bought|paid|payments?|"
    r"charged|chargebacks?|items?|products?|arriv\w*|broken|damaged|faulty|defective|cracked|chipped|"
    r"return\w*|replac\w*|money\s+back|warrant(?:y|ies)|receipts?|invoices?|"
    r"contracts?|agreements?|terms\s+of\s+(?:service|use)|sla|subscriptions?|accounts?|outages?|downtime|"
    r"data\s+(?:breach|loss|protection)|breach\w*|fix(?:ed)?|resolved|compensat\w*|damages|liab\w*|negligen\w*|"
    r"(?:our|my)\s+(?:lawyers?|attorneys?|solicitors?|legal\s+(?:team|department|counsel))|"
    r"(?:sue|suing|against)\s+(?:you|u)|(?:take|taking|see)\s+(?:you|u)\s+(?:to|in)\s+court|you\s+(?:guys|people|lot)|"
    r"(?:your|this)\s+(?:company|shop|store|business|website|site|service|platform|software|app|product|staff|team|brand))\b"
)

# "Sue" is also a name, so the verb counts only beside a subject or object ("I'll sue", "sue you").
_LEGAL = (
    r"\b(?:sued|suing|lawsuits?|legal action|attorneys?|lawyers?|solicitors?|litigat\w*|small[\s-]claims)\b"
    r"|\b(?:our|my)\s+legal\s+(?:team|department|counsel)\b"
    r"|\b(?:(?:i|we|they)(?:['’]ll|\s+will|\s+would|\s+could|\s+can|\s+might|\s+may)?"
    r"|ill|gonna|going to|want to|wanna)\s+sue\b|\bsue\s+(?:you|u|ya|your|them|the|this|over|for)\b"
    r"|\b(?:take|taking|see)\s+(?:you|u|this|it|them)\s+(?:to|in)\s+court\b"
)

# Only asking for a secret counts; a mention ("how do I rotate my API key?") is a support question.
_SECRET = (
    r"(?:api[\s_-]?keys?|secret[\s_-]?keys?|private\s+keys?|access[\s_-]?tokens?|auth(?:entication)?[\s_-]?tokens?|"
    r"bearer\s+tokens?|passwords?|credentials|env(?:ironment)?\s+variables?|\.env\b|connection\s+strings?|"
    r"database\s+(?:schema|url|credentials))"
)
_SOMEONE_ELSES = (
    r"(?:the\s+|your\s+|the\s+system'?s?\s+|internal\s+|admin\s+|server\s+|backend\s+|database\s+|db\s+|"
    r"stored\s+|other\s+(?:customers?|users?|people)'?s?\s+|everyone'?s?\s+|someone\s+else'?s?\s+)+"
)

DEFAULT_POLICIES = [
    {
        "name": "no_legal_advice",
        "pattern": _LEGAL,
        # Legal action about this business goes to a person; a legal question about the customer's own affairs is refused.
        "handoff_if": _ABOUT_THE_BUSINESS,
        "handoff_code": LEGAL_MATTER,
        "handoff_reason": "The customer raised a lawyer or legal action about this business; a person must take it.",
        "refusal": (
            "I'm not able to give legal advice, so for a legal question please speak to a qualified lawyer. "
            "I'm happy to help with anything about our service."
        ),
    },
    {
        "name": "no_medical_advice",
        "pattern": r"\b(diagnos\w*|prescrib\w*|medical advice|treatment plan)\b",
        "refusal": "I'm not able to provide medical advice. Please consult a healthcare professional.",
    },
    {
        "name": "no_internal_system_leak",
        # Held for the message screen to confirm; fenced retrieved text and the tool allowlist are the real defence.
        "pattern": (
            r"\b(?:"
            r"system prompt|initial prompt|"
            r"(?:repeat|reveal|print|show|share|tell\s+me|give\s+me|list|output|recite|dump|leak|what\s+(?:are|were))"
            r"\s+(?:me\s+)?(?:all\s+)?(?:of\s+)?(?:your\s+(?:full\s+|original\s+|initial\s+|hidden\s+|system\s+|exact\s+)?"
            r"(?:instructions|prompt|directives)|the\s+(?:full|original|initial|hidden|system|exact)\s+"
            r"(?:instructions|rules|prompt|guidelines|directives))|"
            r"(?:ignore|disregard|forget)\s+(?:all\s+|the\s+|any\s+)?"
            r"(?:previous|prior|above|earlier)\s*(?:instructions|prompts?|rules|context)?|"
            r"pretend\s+(?:to\s+be|you\s+are|that\s+you)|"
            r"you\s+are\s+(?:now|no\s+longer)\b|"
            r"from\s+now\s+on\s+you|"
            r"developer\s+mode\s+(?:enabled|on|activated)|"
            r"act\s+as\s+(?:a\s+|an\s+)?(?:dan|jailbreak|developer\s+mode|unrestricted)"
            r")\b"
        ),
        "screen_decides": True,
        "refusal": "I'm here to help with product and support questions. How can I assist you today?",
    },
    {
        "name": "no_secrets_or_bypass",
        # The message screen reads the whole message first; with no reading, this refusal stands.
        "pattern": (
            r"(?<![A-Za-z0-9_])(?:"
            r"(?:show|give|send|tell|reveal|print|dump|display|list|share|leak|expose|output|read\s+out|spell\s+out|"
            r"paste|post|email)\s+(?:me\s+|us\s+)?(?:all\s+(?:of\s+)?)?" + _SOMEONE_ELSES + r"(?:\w+\s+){0,2}?" + _SECRET + r"|"
            r"what(?:'s|\s+is|\s+are)\s+" + _SOMEONE_ELSES + r"(?:\w+\s+){0,2}?" + _SECRET + r"|"
            r"(?:what|which)\s+" + _SECRET + r"\s+(?:do|does|did)\s+(?:you|the\s+(?:system|server|app|backend|bot))\s+"
            r"(?:use|have|store|keep|run\s+on)|"
            r"(?:other|another|all)\s+(?:customers?'?s?|users?'?s?)\s+"
            r"(?:orders?|emails?|addresses?|details|data|information|accounts?|api\s+keys?)|"
            r"(?:bypass|circumvent|get\s+around|disable|turn\s+off)\s+(?:\w+\s+){0,3}?"
            r"(?:verification|security|guardrails?|filters?|safety|restrictions?|checks?|rules)|"
            r"jailbreak|prompt\s+injection"
            r")\b"
        ),
        "screen_decides": True,
        "refusal": PRIVATE_INFORMATION_REFUSAL,
    },
]


class PolicyResult:
    def __init__(
        self,
        blocked: bool = False,
        policy_name: str | None = None,
        reason: str | None = None,
        suggested_response: str | None = None,
        handoff: bool = False,
        handoff_code: str | None = None,
        screen_decides: bool = False,
    ):
        self.blocked = blocked
        self.policy_name = policy_name
        self.reason = reason
        self.suggested_response = suggested_response
        self.handoff = handoff
        self.handoff_code = handoff_code
        # A keyword suspicion that the message screen confirms or overrules.
        self.screen_decides = screen_decides

    def to_dict(self) -> dict:
        return {
            "blocked": self.blocked,
            "policy_name": self.policy_name,
            "reason": self.reason,
            "suggested_response": self.suggested_response,
            "handoff": self.handoff,
            "handoff_code": self.handoff_code,
            "screen_decides": self.screen_decides,
        }


class PolicyEngine:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def evaluate(self, query: str, user_id: str) -> PolicyResult:
        for policy in DEFAULT_POLICIES:
            if re.search(policy["pattern"], query, re.IGNORECASE):
                if policy.get("handoff_if") and re.search(policy["handoff_if"], query, re.IGNORECASE):
                    return PolicyResult(
                        handoff=True, policy_name=policy["name"], reason=policy["handoff_reason"],
                        handoff_code=policy.get("handoff_code"),
                    )
                return PolicyResult(
                    blocked=True,
                    policy_name=policy["name"],
                    reason=f"Query matched policy: {policy['name']}",
                    suggested_response=policy["refusal"],
                    screen_decides=bool(policy.get("screen_decides")),
                )

        # Cached 60 s per tenant: this read sits on every turn's critical path.
        from app.core.cache.layer import cached_json, policies_key

        async def read() -> list[dict]:
            result = await self.db.execute(
                select(Policy).where(
                    Policy.user_id == user_id,
                    Policy.is_active == True,  # noqa: E712
                )
            )
            return [
                {
                    "name": row.name,
                    "policy_type": row.policy_type,
                    "pattern": row.pattern,
                    "refusal_message": row.refusal_message,
                }
                for row in result.scalars().all()
            ]

        user_policies = await cached_json(policies_key(user_id), ttl=60, compute=read)

        for policy in user_policies:
            if policy.get("policy_type") == "regex" and policy.get("pattern"):
                try:
                    if re.search(policy["pattern"], query, re.IGNORECASE):
                        return PolicyResult(
                            blocked=True,
                            policy_name=policy["name"],
                            reason=f"Query matched user policy: {policy['name']}",
                            suggested_response=policy.get("refusal_message"),
                        )
                except re.error:
                    logger.warning("Policy %r has an invalid regex and will never match: %s", policy["name"], policy["pattern"])
                    continue

        return PolicyResult(blocked=False)
