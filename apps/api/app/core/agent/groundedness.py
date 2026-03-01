from __future__ import annotations

import hashlib
import logging
from collections import OrderedDict
from functools import partial
from typing import Awaitable, Callable

from app.core.agent.verification import VerificationResult
from app.core.faithfulness import answer_claims, lightweight_faithfulness_check

logger = logging.getLogger(__name__)


def judge_band() -> tuple[float, float]:
    from app.config import get_settings

    settings = get_settings()
    return (
        settings.VERIFICATION_JUDGE_BAND_LOW,
        settings.VERIFICATION_JUDGE_BAND_HIGH,
    )


def judge_enabled() -> bool:
    from app.config import get_settings

    return get_settings().VERIFICATION_LLM_JUDGE_ENABLED

_JUDGE_CACHE: OrderedDict[str, bool] = OrderedDict()
_JUDGE_CACHE_MAX = 512

JUDGE_PROMPT = """You are checking whether a support answer is supported by its sources.

You will see the customer's question (context only, never evidence), the sources and the answer. You will not see
the reasoning that produced the answer, and you must not assume anything the sources do not state.

Judge the answer's factual claims about the business: its products, plans, prices, limits, policies, dates,
procedures, contacts and capabilities. Do not judge questions back to the customer, offers to help or to pass the
conversation to a person, requests for details such as an ID or an email, apologies, or plain restatements of the
customer's own words. A claim is supported when the sources state it, in the same or other words.

CUSTOMER QUESTION:
{question}

SOURCES:
{sources}

ANSWER:
{answer}

Reply with exactly one word on the first line: SUPPORTED if every factual claim about the business is supported by
the sources, or UNSUPPORTED if any such claim is missing from them or contradicts them. If UNSUPPORTED, name that
claim on the second line in a few words."""


def _nothing_was_checked(answer: str, context: str = "") -> bool:
    numbers, terms = answer_claims(answer, context)
    return not numbers and not terms


# The judge reasons before its verdict: caps of 16 or 128 truncate it and silently pass borderline answers.
JUDGE_MAX_TOKENS = 256

# Longest first: 'UNSUPPORTED' contains 'SUPPORTED', so the order is load-bearing.
_VERDICTS = (("UNSUPPORTED", False), ("SUPPORTED", True))


def _parse_verdict(raw: str | None) -> bool | None:
    """Reads only the first line's word, so a second line mentioning UNSUPPORTED cannot flip the verdict."""
    lines = [line.strip().upper() for line in (raw or "").splitlines() if line.strip()]
    if not lines:
        logger.warning(
            "Groundedness judge returned no content — likely truncated at "
            "max_tokens=%d before the verdict. The uncertain band is passing "
            "unchecked until this is raised.", JUDGE_MAX_TOKENS,
        )
        return None
    for text in (lines[0], " ".join(lines)):
        for word, supported in _VERDICTS:
            if word in text:
                return supported
    logger.warning("Groundedness judge returned an unparseable verdict: %r", lines[0][:60])
    return None


def _hash_judge_input(answer: str, sources: list[dict], question: str = "") -> str:
    source_text = "\n".join(str(s.get("content", "")) for s in sources)
    digest = hashlib.sha256()
    for part in (answer.strip(), source_text, question.strip()):
        digest.update(part.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


JUDGE_SHARED_CACHE_TTL_SECONDS = 24 * 3600


def _remember_verdict(key: str, supported: bool) -> None:
    _JUDGE_CACHE[key] = supported
    _JUDGE_CACHE.move_to_end(key)
    while len(_JUDGE_CACHE) > _JUDGE_CACHE_MAX:
        _JUDGE_CACHE.popitem(last=False)


async def _judge_completion(prompt: str) -> str:
    from app.core.agent.llm_call import short_completion

    return await short_completion(
        [{"role": "user", "content": prompt}], max_tokens=JUDGE_MAX_TOKENS, purpose="judge",
    )


async def _llm_judge(answer: str, sources: list[dict], question: str = "") -> bool | None:
    from app.config import get_settings
    from app.core.cache import layer

    key = _hash_judge_input(answer, sources, question)
    if key in _JUDGE_CACHE:
        _JUDGE_CACHE.move_to_end(key)
        return _JUDGE_CACHE[key]

    source_text = "\n\n".join(
        f"[{s.get('title', 'Source')}]\n{s.get('content', '')}" for s in sources
    )
    prompt = JUDGE_PROMPT.format(
        question=(question or "(not given)")[:1500], sources=source_text[:12000], answer=answer[:4000],
    )

    shared_key = layer.judge_key(get_settings().LLM_MODEL, prompt)
    shared = await layer.get_json(shared_key)
    if isinstance(shared, bool):
        _remember_verdict(key, shared)
        return shared

    try:
        raw = await _judge_completion(prompt)
    except Exception:  # noqa: BLE001 - a judge outage is not an answer defect
        logger.warning("Groundedness judge unavailable; keeping the deterministic verdict.")
        return None

    supported = _parse_verdict(raw)
    if supported is None:
        return None

    _remember_verdict(key, supported)
    await layer.set_json(shared_key, supported, JUDGE_SHARED_CACHE_TTL_SECONDS)
    return supported


async def verify_groundedness(
    answer: str,
    sources: list[dict],
    *,
    context: str = "",
    judge: Callable[[str, list[dict]], Awaitable[bool | None]] | None = None,
) -> VerificationResult:
    """`context` is the customer's own words: echoes of it are not claims, and the judge never treats it as evidence."""
    if not answer.strip():
        return VerificationResult(
            check_name="groundedness",
            passed=True,
            reason="Empty answer — nothing to verify.",
            details={"tier": "trivial"},
        )

    if not sources:
        return VerificationResult(
            check_name="groundedness",
            passed=False,
            reason="Answer has no source documents to verify against.",
            details={"tier": "no_sources"},
        )

    result = lightweight_faithfulness_check(answer, sources, context=context)
    confidence = float(result.get("confidence", 0.0))
    low, high = judge_band()
    unmatched = {
        "unsupported_numbers": result.get("unsupported_numbers", [])[:5],
        "unsupported_terms": result.get("unsupported_terms", [])[:5],
    }

    if result["verdict"] == "UNFAITHFUL":
        return VerificationResult(
            check_name="groundedness",
            passed=False,
            reason=(
                f"Groundedness check failed (confidence={confidence}). "
                f"Answer may contain unsupported claims."
            ),
            details={"tier": "deterministic", "confidence": confidence, "judge": "not_needed", **unmatched},
        )

    uncertain = (low <= confidence < high) or _nothing_was_checked(answer, context)
    if uncertain and judge_enabled():
        verdict = await (judge or partial(_llm_judge, question=context))(answer, sources)
        # With no judge to ask, a number the sources never state is not given the benefit of the doubt.
        if verdict is None and unmatched["unsupported_numbers"]:
            return VerificationResult(
                check_name="groundedness",
                passed=False,
                reason=(
                    f"Groundedness judge unavailable and the answer states numbers the sources do not "
                    f"(deterministic confidence={confidence})."
                ),
                details={"tier": "judge", "confidence": confidence, "judge": "unavailable", **unmatched},
            )
        if verdict is False:
            return VerificationResult(
                check_name="groundedness",
                passed=False,
                reason=(
                    f"Groundedness judge found unsupported claims "
                    f"(deterministic confidence={confidence})."
                ),
                details={"tier": "judge", "confidence": confidence, "judge": "unsupported", **unmatched},
            )
        return VerificationResult(
            check_name="groundedness",
            passed=True,
            reason=(
                f"Groundedness: {result['verdict']} (confidence={confidence}), "
                f"judge={'supported' if verdict else 'unavailable'}."
            ),
            details={
                "tier": "judge",
                "confidence": confidence,
                "judge": "supported" if verdict else "unavailable",
            },
        )

    return VerificationResult(
        check_name="groundedness",
        passed=True,
        reason=f"Groundedness: {result['verdict']} (confidence={confidence}).",
        details={"tier": "deterministic", "confidence": confidence, "judge": "not_needed"},
    )
