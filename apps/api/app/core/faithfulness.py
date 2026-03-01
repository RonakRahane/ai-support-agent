import re


_COMMON_STOPWORDS = {
    "The", "This", "That", "These", "Those", "Here", "There", "Based", "According",
    "Each", "Every", "All", "Some", "Any", "For", "With", "From", "About", "Into",
    "Over", "After", "Before", "Under", "Above", "Below", "Between", "Through",
    "During", "Without", "Within", "Along", "Following", "Regarding", "However",
    "Therefore", "Furthermore", "Moreover", "Overall", "In", "On", "At", "By",
    "To", "Of", "If", "As", "We", "You", "They", "It", "He", "She", "Our", "Your",
    "Their", "Its", "My", "His", "Her", "Customer", "Support", "Product", "Service",
    "System", "User", "Details", "Information", "Note", "Please", "Thank", "Thanks",
}


# A list marker ("1. Open the step") numbers steps; it states no fact.
_LIST_MARKER = re.compile(r"(?m)^[ \t]*(?:\d{1,2}[.)]|[-*•])[ \t]+")
# An identifier the customer typed (INV-BL-2026-10) is echoed, not claimed.
_IDENTIFIER = re.compile(r"\b(?=[\w-]*[A-Za-z])(?=[\w-]*\d)[A-Za-z0-9][\w-]*\b")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
_TERM = re.compile(r"\b[A-Z][A-Za-z0-9-]+\b")
# Shaped like a name wherever it stands in the sentence: AcmeFlow, HubSpot, SSO, V4.
_PROPER_SHAPED = re.compile(r"[A-Z][a-z0-9-]*[A-Z][\w-]*|[A-Z0-9-]{2,}|[\w-]*\d[\w-]*")
_OPENING_MARKUP = " \t*_#>\"“‘'([`"


def _number(token: str) -> str:
    if _THOUSANDS.fullmatch(token):
        token = token.replace(",", "")
    try:
        value = float(token)
    except ValueError:
        return token
    return str(int(value)) if value.is_integer() else f"{value:f}".rstrip("0").rstrip(".")


def _numbers(text: str) -> set[str]:
    return {_number(token) for token in _NUMBER.findall(text)}


def _opens_a_sentence(text: str, start: int) -> bool:
    before = text[:start].rstrip(_OPENING_MARKUP)
    return not before or before[-1] in ".!?:;\n"


def answer_claims(answer: str, context: str = "") -> tuple[set[str], set[str]]:
    """The checkable numbers and names in an answer; a bare number is checked even if the customer said it."""
    said = (context or "").lower()
    plain = _LIST_MARKER.sub("", answer)
    for identifier in set(_IDENTIFIER.findall(plain)):
        if identifier.lower() in said:
            plain = plain.replace(identifier, " ")
    terms = {
        match.group(0) for match in _TERM.finditer(plain)
        if match.group(0) not in _COMMON_STOPWORDS and len(match.group(0)) > 2
        and (not _opens_a_sentence(plain, match.start()) or _PROPER_SHAPED.fullmatch(match.group(0)))
        and match.group(0).lower() not in said
    }
    return _numbers(plain), terms


def lightweight_faithfulness_check(
    answer: str,
    sources: list[dict],
    *,
    context: str = "",
) -> dict:
    if not answer.strip() or not sources:
        return {
            "is_faithful": True,
            "verdict": "FAITHFUL",
            "confidence": 1.0,
        }

    source_text = " ".join(src.get("content", "") for src in sources).lower()
    answer_numbers, answer_terms = answer_claims(answer, context)

    missing_numbers = sorted(answer_numbers - _numbers(source_text))
    missing_terms = sorted(t for t in answer_terms if t.lower() not in source_text)
    number_score = 1 - len(missing_numbers) / len(answer_numbers) if answer_numbers else 1.0
    term_score = 1 - len(missing_terms) / len(answer_terms) if answer_terms else 1.0
    confidence = round(number_score * 0.5 + term_score * 0.5, 3)
    unsupported = {"unsupported_numbers": missing_numbers, "unsupported_terms": missing_terms}

    if confidence >= 0.7:
        return {"is_faithful": True, "verdict": "FAITHFUL", "confidence": confidence, **unsupported}
    if confidence >= 0.4:
        return {"is_faithful": True, "verdict": "CHECK_NEEDED", "confidence": confidence, **unsupported}
    return {"is_faithful": False, "verdict": "UNFAITHFUL", "confidence": confidence, **unsupported}
