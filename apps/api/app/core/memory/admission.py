from __future__ import annotations

import re

from app.core.memory.extraction_types import (
    DOCUMENT_SHAPED,
    JUSTIFICATION_RESTATES_THE_FACT,
    NO_JUSTIFICATION,
    Candidate,
    Rejection,
)
from app.core.memory.similarity import content_words
from app.core.security.privacy import EMAIL_ADDRESS

MIN_JUSTIFICATION_CHARS = 25

MAX_JUSTIFICATION_ECHO = 0.8


# Deliberately tight: a wrongly admitted fact becomes uncited guidance the agent states as truth.
_INTERPRETIVE_MARKERS = (
    "phras", "word", "term", "call", "called", "say", "said", "says", "refer",
    "mean", "vocabular", "spell", "abbrevia", "synonym", "wording",
    "playbook", "step", "sequence", "workflow", "process", "escalat", "route",
    "hand off", "handoff", "clarif", "ask for", "search", "look up", "check",
    "interpret", "apply", "how to", "before", "first", "instead",
    "tone", "sign off", "sign-off", "style", "prefer", "never", "always",
    "avoid", "offer",
)

_CORRECTION_MARKERS = (
    "agent said", "agent told", "we said", "we told", "incorrectly", "wrongly",
    "was wrong", "actually", "instead", "corrected", "correction", "mistake",
    "should have",
)

_content_words = content_words


def _echo(justification: str, claim: str) -> float:
    a, b = _content_words(justification), _content_words(claim)
    if not a:
        return 1.0
    return len(a & b) / len(a)


def _admission_test(candidate: Candidate) -> Rejection | None:
    justification = (candidate.why_not_a_document or "").strip()

    if len(justification) < MIN_JUSTIFICATION_CHARS:
        return Rejection(
            NO_JUSTIFICATION,
            "the admission test was not answered, so it was not applied",
            candidate,
        )

    if _echo(justification, f"{candidate.title} {candidate.summary}") >= MAX_JUSTIFICATION_ECHO:
        return Rejection(
            JUSTIFICATION_RESTATES_THE_FACT,
            "the justification repeats the lesson instead of arguing it is not a document",
            candidate,
        )

    haystack = " ".join((candidate.title, candidate.summary, candidate.details_md)).lower()

    if not any(marker in haystack for marker in _INTERPRETIVE_MARKERS):
        return Rejection(
            DOCUMENT_SHAPED,
            "states a fact rather than how to interpret or apply one",
            candidate,
        )

    if candidate.section == "correction" and not any(
        marker in haystack for marker in _CORRECTION_MARKERS
    ):
        return Rejection(
            DOCUMENT_SHAPED,
            "a correction with no record of the wrong answer it corrects is an undocumented policy",
            candidate,
        )

    return None


_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("an email address", EMAIL_ADDRESS),
    ("an order or ticket number", re.compile(
        r"\b(?:order|invoice|ticket|receipt|tracking)\s*(?:number|no\.?|#)?\s*[#:]?\s*\w*\d{3,}\b",
        re.IGNORECASE,
    )),
    ("a long number", re.compile(r"\b\d{6,}\b")),
    ("a phone number", re.compile(r"\+\d[\d\s().-]{7,}\d")),
    ("a named person", re.compile(
        r"\b(?:customer|caller|client|buyer|shopper|user)(?:'s)?\s+name\s+(?:is|was)\b"
        r"|\b(?:mr|mrs|ms|dr)\.\s+[A-Z]",
        re.IGNORECASE,
    )),
)


def _find_pii(candidate: Candidate) -> str | None:
    text = " ".join((candidate.title, candidate.summary, candidate.details_md))
    for label, pattern in _PII_PATTERNS:
        if pattern.search(text):
            return label
    return None
