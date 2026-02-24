"""Fails closed: a check that cannot run counts as failed and the customer is handed to a person."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.observability.rag_stages import (
    STAGE_CITATIONS,
    STAGE_CONFLICT,
    STAGE_FAITHFULNESS,
)
from app.core.agent import guardrails
from app.core.agent.verification import (
    VerificationResult,
    verify_citations,
    verify_confidence,
    verify_privacy,
    redact_internals,
    check_conflict,
)
from app.core.agent.groundedness import verify_groundedness
from app.core.verification.citations import (
    KIND_CHUNK,
    CitationVerdict,
    CitationRejection,
    REJECT_STORE_UNAVAILABLE,
    classify_citation,
)
from app.core.verification.citation_resolution import resolve_citations
from app.core.agent.safety_sources import (
    _cited_transcript_sources,
    _extract_sources_from_tool_calls,
    _transcript,
    customer_text,
    enrich_citations,
    ordered_sources,
    today_source,
)
from app.core.agent.safety_record import SafetyBufferResult, _record_verification_stage, _result
from app.core.security.privacy import PRIVATE_INFORMATION_REFUSAL, snapshot_domains, withhold_personal_emails

logger = logging.getLogger(__name__)

class ResponseSafetyBuffer:
    def __init__(
        self,
        db: AsyncSession | None = None,
        resolver=None,
    ) -> None:
        self._db = db
        self._resolver = resolver or resolve_citations

    async def verify(self, state: dict) -> SafetyBufferResult:
        response_type = state.get("response_type", "")
        raw_answer = state.get("answer", "")
        citations = state.get("citations", [])
        terminal_tool = _terminal_tool(state)

        check_results: list[VerificationResult] = []
        rejection_reasons: list[str] = []
        failure_codes: list[str] = []
        stages: dict[str, Any] = {}

        redact_res = redact_internals(raw_answer)
        check_results.append(redact_res)
        effective_answer = redact_res.redacted_text if redact_res.redacted_text else raw_answer
        is_redacted = redact_res.redacted_text is not None

        # Every reply the model wrote, not only answers: a clarifying question can leak an address too.
        domains = snapshot_domains(state)
        privacy_res = verify_privacy(effective_answer, domains=domains, customer_text=customer_text(state))
        check_results.append(privacy_res)
        if not privacy_res.passed:
            logger.warning("SafetyBuffer withheld a reply containing someone else's personal data.")
            return _result(
                state, approved=False, final_answer=PRIVATE_INFORMATION_REFUSAL,
                draft=withhold_personal_emails(raw_answer, domains), redacted=is_redacted,
                rejection_reasons=[privacy_res.reason], failure_codes=[privacy_res.check_name],
                check_results=check_results, stages=stages,
            )

        if response_type != "answer":
            return _result(
                state,
                approved=True,
                final_answer=effective_answer,
                draft=raw_answer,
                redacted=is_redacted,
                rejection_reasons=[],
                failure_codes=[],
                check_results=check_results,
                stages=stages,
            )

        conflict_res = check_conflict(state)
        check_results.append(conflict_res)
        _record_verification_stage(state, stages, STAGE_CONFLICT, **conflict_res.details)
        if not conflict_res.passed:
            rejection_reasons.append(conflict_res.reason)
            failure_codes.append(conflict_res.check_name)

        confidence_res = verify_confidence(
            state, _confidence_floor(state), terminal_tool=terminal_tool,
        )
        check_results.append(confidence_res)
        if not confidence_res.passed:
            rejection_reasons.append(confidence_res.reason)
            failure_codes.append(confidence_res.check_name)

        sources = _extract_sources_from_tool_calls(state)
        # conversation:N is 1-based in prompt order; any other order points citations at the wrong message.
        sources.extend(_cited_transcript_sources(state, citations))
        if not sources:
            sources = citations

        citation_res = verify_citations(
            effective_answer, citations,
            response_type=response_type, terminal_tool=terminal_tool,
        )
        check_results.append(citation_res)
        if not citation_res.passed:
            rejection_reasons.append(citation_res.reason)
            failure_codes.append(citation_res.check_name)

        # Runs even after a structural failure, so every cross-tenant citation attempt is counted.
        resolution = await self._resolve(state, citations)
        resolution_res = VerificationResult(
            check_name="citation_resolution",
            passed=resolution.passed,
            reason=resolution.reason,
            details=resolution.telemetry(),
        )
        check_results.append(resolution_res)
        _record_verification_stage(
            state, stages, STAGE_CITATIONS,
            passed=citation_res.passed and resolution.passed,
            citations=len(citations),
            **resolution.telemetry(),
        )
        if resolution.passed:
            enrich_citations(citations, state.get("tool_calls") or [])
        if not resolution.passed and citations:
            rejection_reasons.append(resolution.reason)
            failure_codes.append(resolution_res.check_name)

        # Date first so the judge's length cap never cuts it; never alone, or a date would stand in for a source.
        sources = ordered_sources(sources, citations)
        dated = [await today_source(self._db, state.get("user_id")), *sources] if sources else sources
        ground_res = await verify_groundedness(effective_answer, dated, context=customer_text(state))
        check_results.append(ground_res)
        _record_verification_stage(
            state, stages, STAGE_FAITHFULNESS,
            passed=ground_res.passed, sources=len(sources), **ground_res.details,
        )
        # Tiers that decline to judge leave the verdict unchecked rather than claim a check that never ran.
        tier = ground_res.details.get("tier")
        if tier not in ("trivial", "no_sources"):
            state["faithfulness_verdict"] = "FAITHFUL" if ground_res.passed else "UNFAITHFUL"
        if not ground_res.passed:
            rejection_reasons.append(ground_res.reason)
            failure_codes.append(ground_res.check_name)

        guard = guardrails.check(
            effective_answer,
            direction="outbound",
            settings=state.get("guardrails"),
        )
        check_results.append(VerificationResult(
            check_name="guardrails",
            passed=not guard.blocked,
            reason=(
                f"The answer matched the {guard.category} guardrail "
                f"({guard.matched!r})." if guard.blocked else "No guardrail matched."
            ),
            details=guard.as_dict(),
        ))
        if guard.blocked:
            logger.warning(
                "SafetyBuffer blocked an answer on the %s guardrail (matched %r).",
                guard.category, guard.matched,
            )
            rejection_reasons.append(
                f"The answer contains {guard.category} content, which this agent blocks."
            )
            failure_codes.append("guardrails")

        if rejection_reasons:
            logger.warning(
                "SafetyBuffer REJECTED draft answer: %s",
                "; ".join(rejection_reasons),
            )
            safe_fallback = (
                "I want to make sure you get completely accurate and verified information. "
                "Let me connect you with our support team."
            )
            return _result(
                state,
                approved=False,
                final_answer=safe_fallback,
                draft=raw_answer,
                redacted=is_redacted,
                rejection_reasons=rejection_reasons,
                failure_codes=failure_codes,
                check_results=check_results,
                resolution=resolution,
                stages=stages,
            )

        return _result(
            state,
            approved=True,
            final_answer=effective_answer,
            draft=raw_answer,
            redacted=is_redacted,
            rejection_reasons=[],
            failure_codes=[],
            check_results=check_results,
            resolution=resolution,
            stages=stages,
        )

    async def _resolve(self, state: dict, citations: list[dict]) -> CitationVerdict:
        kwargs = dict(
            user_id=state.get("user_id"),
            agent_id=state.get("agent_id"),
            tool_calls=state.get("tool_calls", []),
            conversation_id=state.get("conversation_id"),
            transcript=_transcript(state),
        )

        if not _claims_a_chunk(citations):
            return await self._resolver(citations, db=None, **kwargs)

        if self._db is not None:
            return await self._resolver(citations, db=self._db, **kwargs)

        try:
            from app.db.base import get_session_factory

            factory = get_session_factory()
            async with factory() as session:
                return await self._resolver(citations, db=session, **kwargs)
        except Exception as exc:  # noqa: BLE001 - the reason belongs in the verdict
            logger.exception("Could not open a session to resolve citations — failing closed.")
            return CitationVerdict(
                passed=False,
                reason=f"Citations could not be checked against the knowledge base: {exc}",
                rejections=[CitationRejection(
                    REJECT_STORE_UNAVAILABLE, "", "no database session could be opened",
                )],
            )


def _confidence_floor(state: dict) -> float:
    from app.config import get_settings
    from app.core.agent.tuning import clamp_escalation_threshold

    stored = state.get("escalation_threshold")
    if isinstance(stored, (int, float)) and not isinstance(stored, bool):
        return clamp_escalation_threshold(float(stored))
    return clamp_escalation_threshold(
        get_settings().AGENT_ESCALATION_CONFIDENCE_THRESHOLD
    )


def _claims_a_chunk(citations: list[dict]) -> bool:
    return any(classify_citation(c).kind == KIND_CHUNK for c in citations or [])


def _terminal_tool(state: dict) -> str | None:
    for call in reversed(state.get("tool_calls", []) or []):
        if call.get("is_terminal"):
            name = str(call.get("tool_name") or "")
            return name or None
    return None
