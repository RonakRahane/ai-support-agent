from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VerificationResult:
    check_name: str
    passed: bool
    reason: str = ""
    redacted_text: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


_URL_PATTERN = re.compile(r'https?://[^\s<>"\')]+', re.IGNORECASE)

_SENSITIVE_URL_PATTERNS = [
    re.compile(r'https?://[\w.-]+\.myshopify\.com/admin\b', re.IGNORECASE),
    re.compile(r'[?&](?:access_token|api_key|token|signature|hmac|password)=', re.IGNORECASE),
    re.compile(r'https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?\b', re.IGNORECASE),
]

_PATH_ROOTS = (
    "app", "usr", "var", "etc", "opt", "tmp", "root", "home", "Users", "private",
    "Library", "System", "srv", "proc",
)

# The app's own packages, so "app.core.agent" is masked but a site like "app.acmeflow.example" is not.
_APP_PACKAGES = sorted(
    entry.stem for entry in Path(__file__).resolve().parents[2].iterdir()
    if (entry.is_dir() and (entry / "__init__.py").exists())
    or (entry.suffix == ".py" and entry.stem != "__init__")
)

INTERNAL_PATTERNS = [
    (r'\b(?:search_kb|submit_answer|ask_clarification|escalate_to_human|kb_keyword_search|'
     r'get_customer_profile|get_past_conversations|shopify_get_order|shopify_get_customer|'
     r'shopify_search_products)\b', '[tool]'),
    (r'(?<![\w.])/(?:' + "|".join(_PATH_ROOTS) + r')(?:/[\w.-]+)+', '[path]'),
    (r'(?:[A-Za-z]:\\[\w\\.-]+)', '[path]'),
    (r'(?-i:\bapp\.(?:' + "|".join(map(re.escape, _APP_PACKAGES)) + r')(?:\.\w+)*)', '[internal]'),
    # Code, not English: "rename a column" or "our relationship" must reach the customer untouched.
    (r'(?-i:\b__tablename__\b|\b(?:Column|ForeignKey|relationship)\()', '[internal]'),
    (r'\b(?:sk-|sk_|pk_|rk_|shpat_|shpss_|shpca_|whsec_|xoxb-|ghp_|AKIA)[A-Za-z0-9_\-]{12,}',
     '[redacted]'),
    (r'\b[a-z]{2,10}_(?:live|test|prod)_[A-Za-z0-9]{8,}', '[redacted]'),
    (r'\b(?:Bearer|Basic|Token)\s+[A-Za-z0-9_\-\.=]{16,}', '[redacted]'),
    (r'\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b', '[redacted]'),
]


_COMPILED_PATTERNS = [
    (re.compile(pattern, re.IGNORECASE), replacement)
    for pattern, replacement in INTERNAL_PATTERNS
]

_URL_PLACEHOLDER = "\x00URL{index}\x00"


# Follows the terminal tool, never answer or customer wording (the customer can steer text); add no text exemptions.
CITATION_REQUIRED_BY_TOOL = {
    "submit_answer": True,
    "ask_clarification": False,
    "escalate_to_human": False,
}

CITATION_REQUIRED_BY_RESPONSE_TYPE = {
    "answer": True,
    "clarify": False,
    "escalate": False,
    "blocked": False,
    "budget_exceeded": False,
}


# Only the always-on learned-guidance block is stripped; a document about "memory foam" or "sizing guidance" stays citable.
_MEMORY_ID_PREFIXES = ("mem_", "memory", "learned_guidance", "learned guidance", "guidance")
_MEMORY_MARKERS = ("learned guidance", "learned_guidance")


def _is_memory_reference(citation: dict) -> bool:
    if str(citation.get("kind") or "").strip().lower() in ("memory", "conversation"):
        return not (citation.get("message_ids") or citation.get("message_refs"))
    chunk_id = str(citation.get("chunk_id") or "").strip().lower()
    title = str(citation.get("title") or "").lower()
    return chunk_id.startswith(_MEMORY_ID_PREFIXES) or any(marker in title for marker in _MEMORY_MARKERS)


def citations_required(
    response_type: str | None = None,
    terminal_tool: str | None = None,
) -> bool:
    if terminal_tool:
        return CITATION_REQUIRED_BY_TOOL.get(terminal_tool, True)
    if response_type:
        return CITATION_REQUIRED_BY_RESPONSE_TYPE.get(response_type, True)
    return True


def verify_citations(
    answer: str,
    citations: list[dict],
    *,
    response_type: str | None = None,
    terminal_tool: str | None = None,
) -> VerificationResult:
    if not citations_required(response_type, terminal_tool):
        return VerificationResult(
            check_name="citations",
            passed=True,
            reason=(
                f"No citations required for a "
                f"{terminal_tool or response_type or 'non-answer'} response."
            ),
            details={"required": False},
        )

    effective_citations = list(citations or [])

    if not effective_citations:
        return VerificationResult(
            check_name="citations",
            passed=False,
            reason="Answer contains factual claims but no citations were provided.",
            details={"required": True, "provided": 0},
        )

    # Memory citations are stripped first, so an answer backed only by learned memory fails as uncited.
    memory_citations = [c for c in effective_citations if _is_memory_reference(c)]
    if memory_citations:
        logger.warning(
            "Rejecting %d memory-derived citation(s): memory shapes behaviour, "
            "it does not supply facts.", len(memory_citations),
        )
        effective_citations = [
            c for c in effective_citations if not _is_memory_reference(c)
        ]

    if not effective_citations:
        return VerificationResult(
            check_name="citations",
            passed=False,
            reason=(
                "Answer contains factual claims but its only support was learned "
                "guidance, which cannot be cited."
            ),
            details={"required": True, "provided": len(citations), "memory_stripped": len(memory_citations)},
        )

    named = [
        c for c in effective_citations
        if str(c.get("chunk_id") or "").strip() or str(c.get("tool_name") or "").strip()
    ]
    if not named:
        return VerificationResult(
            check_name="citations",
            passed=False,
            reason="All citations are empty — no valid source references.",
            details={"required": True, "provided": len(citations)},
        )

    return VerificationResult(
        check_name="citations",
        passed=True,
        reason=f"{len(named)} citation(s) present for resolution.",
        details={
            "required": True,
            "provided": len(citations),
            "memory_stripped": len(memory_citations),
            "to_resolve": len(named),
        },
    )


def redact_internals(text: str) -> VerificationResult:
    redaction_count = 0
    preserved_urls: list[str] = []

    def _stash_url(match: re.Match) -> str:
        url = match.group(0)
        if _is_sensitive_url(url):
            return "[redacted_url]"
        preserved_urls.append(url)
        return _URL_PLACEHOLDER.format(index=len(preserved_urls) - 1)

    redacted, url_hits = _URL_PATTERN.subn(_stash_url, text)
    redaction_count += url_hits - len(preserved_urls)

    applied: list[str] = []
    for pattern, replacement in _COMPILED_PATTERNS:
        redacted, count = pattern.subn(replacement, redacted)
        if count:
            applied.append(replacement)
        redaction_count += count

    for index, url in enumerate(preserved_urls):
        redacted = redacted.replace(_URL_PLACEHOLDER.format(index=index), url)

    if redaction_count > 0:
        logger.warning(
            "Redacted %d internal pattern(s) from customer response",
            redaction_count,
        )
        return VerificationResult(
            check_name="redaction",
            passed=True,
            reason=f"Redacted {redaction_count} internal reference(s).",
            redacted_text=redacted,
            details={"count": redaction_count, "kinds": sorted(set(applied))},
        )

    return VerificationResult(
        check_name="redaction",
        passed=True,
        reason="No internal references detected.",
        redacted_text=None,
        details={"count": 0, "kinds": []},
    )


def _is_sensitive_url(url: str) -> bool:
    return any(pattern.search(url) for pattern in _SENSITIVE_URL_PATTERNS)


PRIVACY_CHECK = "privacy"


def verify_privacy(text: str, *, domains: tuple[str, ...] = (), customer_text: str = "") -> VerificationResult:
    """Fails on an email address that belongs to neither the business nor the customer; the record keeps a count only."""
    from app.core.security.privacy import personal_emails

    found = personal_emails(text, domains=domains, customer_text=customer_text)
    if found:
        return VerificationResult(
            check_name=PRIVACY_CHECK,
            passed=False,
            reason=f"The reply contains {len(found)} email address(es) belonging to someone other than the customer.",
            details={"personal_emails": len(found)},
        )
    return VerificationResult(
        check_name=PRIVACY_CHECK,
        passed=True,
        reason="No one else's personal data.",
        details={"personal_emails": 0},
    )


def check_conflict(state: dict) -> VerificationResult:
    # has_conflict is the key KBSearchOutput emits; renaming either side silently disables this check.
    tool_calls = state.get("tool_calls", [])
    for tc in tool_calls:
        result_data = tc.get("result", {})
        if isinstance(result_data, dict):
            if result_data.get("has_conflict"):
                explanation = result_data.get("conflict_explanation") or "sources disagree"
                return VerificationResult(
                    check_name="conflict",
                    passed=False,
                    reason=(
                        "Knowledge base returned conflicting information "
                        f"({explanation}). Cannot provide a blended answer — "
                        "must escalate."
                    ),
                    details={
                        "detected": True,
                        "explanation": explanation,
                        "sources": result_data.get("conflicting_sources") or [],
                    },
                )

    return VerificationResult(
        check_name="conflict",
        passed=True,
        reason="No conflicts detected in source documents.",
        details={"detected": False},
    )


CONFIDENCE_REPORTING_TOOL = "submit_answer"


def verify_confidence(
    state: dict,
    threshold: float,
    *,
    terminal_tool: str | None = None,
) -> VerificationResult:
    """Gates only submit_answer turns (others carry fixed confidences); a missing number counts as 0.0."""
    if terminal_tool != CONFIDENCE_REPORTING_TOOL:
        return VerificationResult(
            check_name="confidence_floor",
            passed=True,
            reason=(
                f"No self-reported confidence on a "
                f"{terminal_tool or 'non-answer'} response."
            ),
            details={"applies": False, "threshold": round(float(threshold), 3)},
        )

    reported = _reported_confidence(state)
    passed = reported >= threshold
    return VerificationResult(
        check_name="confidence_floor",
        passed=passed,
        reason=(
            f"Self-reported confidence {reported:.2f} is at or above the "
            f"{threshold:.2f} floor."
            if passed else
            f"The agent reported {reported:.2f} confidence in this answer, below "
            f"the {threshold:.2f} floor set for it. Handing to a human."
        ),
        details={
            "applies": True,
            "reported": round(reported, 3),
            "threshold": round(float(threshold), 3),
        },
    )


def _reported_confidence(state: dict) -> float:
    for source, key in (("draft_answer", "confidence_score"), ("confidence", "score")):
        holder = state.get(source)
        if isinstance(holder, dict):
            value = holder.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return max(0.0, min(1.0, float(value)))
    return 0.0
