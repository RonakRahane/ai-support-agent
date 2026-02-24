from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.core.agent.verification import VerificationResult
from app.core.observability.rag_stages import record as record_stage
from app.core.verification.citations import CitationVerdict

logger = logging.getLogger(__name__)

REJECTED_DRAFT_CHARS = 1000

# Caps the event list only; cross_tenant_citation_attempts is never truncated because the alert reads it.
MAX_SECURITY_EVENTS = 20


@dataclass
class SafetyBufferResult:
    approved: bool
    final_answer: str
    redacted: bool
    rejection_reasons: list[str]
    check_results: list[VerificationResult]
    record: dict[str, Any] = field(default_factory=dict)


def _result(
    state: dict,
    *,
    approved: bool,
    final_answer: str,
    draft: str,
    redacted: bool,
    rejection_reasons: list[str],
    failure_codes: list[str],
    check_results: list[VerificationResult],
    resolution: CitationVerdict | None = None,
    stages: dict[str, Any] | None = None,
) -> SafetyBufferResult:
    record = {
        "approved": approved,
        "checks": [
            {
                "check": c.check_name,
                "passed": c.passed,
                "reason": c.reason,
                **({"details": c.details} if c.details else {}),
            }
            for c in check_results
        ],
        "rejection_reasons": rejection_reasons,
        "failure_reason": failure_codes[0] if failure_codes else None,
        "failure_reasons": failure_codes,
        "rejected_draft": None if approved else (draft or "")[:REJECTED_DRAFT_CHARS],
        "redacted": redacted,
        "citation_resolution": resolution.telemetry() if resolution else None,
        "cross_tenant_citation_attempts": resolution.cross_tenant_attempts if resolution else 0,
        "security_events": (resolution.security_events if resolution else [])[:MAX_SECURITY_EVENTS],
        "stages": stages or {},
    }
    state["verification"] = record
    state["verification_passed"] = approved

    return SafetyBufferResult(
        approved=approved,
        final_answer=final_answer,
        redacted=redacted,
        rejection_reasons=rejection_reasons,
        check_results=check_results,
        record=record,
    )


def _record_verification_stage(
    state: dict, stages: dict[str, Any], stage: str, **fields
) -> None:
    record_stage(stages, stage, **fields)
    try:
        for call in state.get("tool_calls", []):
            result = call.get("result")
            if isinstance(result, dict) and isinstance(result.get("rag_stages"), dict):
                record_stage(result["rag_stages"], stage, **fields)
    except Exception:  # noqa: BLE001 - observability is never fatal
        logger.debug("Could not record verification stage %s.", stage, exc_info=True)
