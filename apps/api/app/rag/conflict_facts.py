"""Two passages conflict only on different values for the same thing, never for sharing a word or a unit."""

from __future__ import annotations

import re
from dataclasses import dataclass

# (negative, positive) statements. A pair conflicts only between sentences that share a subject word.
CONTRADICTION_PAIRS = [
    (r"\b(?:not?|non)[\s-]*refundable\b", r"\brefundable\b"),
    (r"\bno\s+returns?\b", r"\b(?:allows?|accepts?|accepted|permitted)\s+returns?\b|\breturns?\s+(?:are\s+)?(?:accepted|allowed|permitted|within)\b"),
    (r"\bfree\s+shipping\b", r"\bshipping\s+(?:fee|charge|cost)\b"),
    (r"\bdiscontinued\b", r"\bavailable\b"),
    (r"\bout\s+of\s+stock\b", r"\bin\s+stock\b"),
    (r"\bnon-?transferable\b", r"\btransferable\b"),
    (r"\bno\s+warranty\b", r"\bwarranty\s+included\b"),
]
_SIDES = [
    (pair, is_positive, re.compile(pattern, re.IGNORECASE))
    for pair, sides in enumerate(CONTRADICTION_PAIRS)
    for is_positive, pattern in zip((False, True), sides)
]

_SENTENCE_BREAK = re.compile(r"(?<=[.!?;])\s+|\n+")
_NEGATED = re.compile(r"(?:\b(?:not|no|never|non|longer)[\s-]*|n't\s+)$", re.IGNORECASE)
_STOPWORDS = frozenset(
    "a an the and or but if of to in on at by for with from within without under over into up as is are was were "
    "be been being it its this that these those we you your our us they their them i me my all any every each some "
    "no not non never only can cannot could may might must will would should do does did have has had there here "
    "than then so also just more less most other such per via when while after before about which who what where "
    "how unless except".split()
)
_GENERIC_NOUNS = frozenset({"item", "order", "product", "piece", "purchase", "customer"})

_TOPICS = {
    "return": r"return(?:s|ed|ing)?", "refund": r"refund(?:s|ed|ing)?", "shipping": r"shipping",
    "delivery": r"deliver(?:y|ies)", "warranty": r"warrant(?:y|ies)", "exchange": r"exchange[sd]?",
    "cancellation": r"cancellations?", "trial": r"trials?", "guarantee": r"guarantee[sd]?",
}
_TOPIC = re.compile(
    r"\b(?:" + "|".join(f"(?P<{name}>{form})" for name, form in _TOPICS.items()) + r")\b", re.IGNORECASE,
)
# A word naming one variant of a policy: standard delivery and express delivery are different things.
_VARIANTS = frozenset({
    "standard", "express", "economy", "priority", "next-day", "same-day", "international", "domestic",
    "partial", "full", "extended",
})
# "30 days of delivery": the policy word dates the quantity; it is not its subject.
_TIME_REFERENCE = re.compile(
    r"(?:\b(?:from|after|since|following|upon|before)|\b(?:minute|hour|day|week|month|year)s?\s+of)"
    r"\s+(?:[^\s,;:]+\s+){0,3}$",
    re.IGNORECASE,
)

_DURATION = re.compile(
    r"\b(\d+(?:[.,]\d+)?)(?:\s*(?:-|–|—|to)\s*(\d+(?:[.,]\d+)?))?[\s-]*((?:working|business)[\s-]+)?"
    r"(minute|hour|day|week|month|year)s?\b",
    re.IGNORECASE,
)
# Each unit in its kind's base unit; months stay apart from days, as a month has no fixed length.
_UNITS = {
    "minute": ("time", 1), "hour": ("time", 60), "day": ("time", 1440), "week": ("time", 10080),
    "month": ("months", 1), "year": ("months", 12),
}
_MONEY = re.compile(
    r"([€$£])\s?(\d[\d,.]*\d|\d)|\b(\d[\d,.]*\d|\d)\s?(€|eur\b|euros?\b|usd\b|dollars?\b|gbp\b)",
    re.IGNORECASE,
)
_CURRENCIES = {
    "€": "€", "eur": "€", "euro": "€", "euros": "€", "$": "$", "usd": "$", "dollar": "$", "dollars": "$",
    "£": "£", "gbp": "£",
}
# "free over €60", "orders of €500 or more": a limit, not a price.
_LIMIT_BEFORE = re.compile(r"\b(?:over|above|under|below|from|to|least|than|minimum|maximum)\W*$", re.IGNORECASE)
_LIMIT_AFTER = re.compile(r"\W*(?:\+|or\s+(?:more|less|over|above|under|below)\b)", re.IGNORECASE)


@dataclass(frozen=True)
class Fact:
    """A quantity one sentence states for one policy, e.g. (return, time, 30 days)."""
    subject: str
    kind: str
    value: tuple[float, float]
    names: frozenset[str]
    written: str


@dataclass(frozen=True)
class Claim:
    """One side of a CONTRADICTION_PAIRS entry, with the words of its sentence that say what it is about."""
    pair: int
    positive: bool
    about: frozenset[str]
    written: str


def read_claims(text: str) -> list[Claim]:
    present = [side for side in _SIDES if side[2].search(text)]
    claims = []
    for sentence in _sentences(text) if present else []:
        for pair, is_positive, pattern in present:
            for match in pattern.finditer(sentence):
                if is_positive and _NEGATED.search(sentence, 0, match.start()):
                    continue  # "not refundable" says nothing is refundable
                rest = sentence[:match.start()] + " " + sentence[match.end():]
                claims.append(Claim(pair, is_positive, _content_words(rest), match.group()))
    return claims


def read_facts(text: str) -> list[Fact]:
    facts = []
    for sentence in _sentences(text):
        quantities = _quantities(sentence)
        subjects = _subjects(sentence) if quantities else []
        if not subjects:
            continue
        names = _names(sentence)
        for start, end, kind, value in quantities:
            subject = _owner(sentence, subjects, start, end)
            if subject:
                facts.append(Fact(subject, kind, value, names, sentence[start:end].strip()))
    return facts


def opposite_claims(claims_a: list[Claim], claims_b: list[Claim]) -> tuple[Claim, Claim, str] | None:
    """Opposite sides of one pair about a shared subject word, which is returned with them."""
    for a in claims_a:
        for b in claims_b:
            shared = a.about & b.about
            if a.pair == b.pair and a.positive != b.positive and shared:
                return a, b, min(shared)
    return None


def different_values(facts_a: list[Fact], facts_b: list[Fact]) -> tuple[Fact, Fact] | None:
    """The same kind of quantity for the same subject in a compatible scope, with no value in common."""
    for key in dict.fromkeys((f.subject, f.kind) for f in facts_a):
        pairs = [
            (a, b) for a in facts_a for b in facts_b
            if (a.subject, a.kind) == key == (b.subject, b.kind) and _same_scope(a.names, b.names)
        ]
        if pairs and all(a.value != b.value for a, b in pairs):
            return pairs[0]
    return None


def _sentences(text: str) -> list[str]:
    """A question states nothing, so it is left out."""
    return [s for s in _SENTENCE_BREAK.split(text) if s.strip() and not s.strip().rstrip("\"'”’)").endswith("?")]


def _content_words(text: str) -> frozenset[str]:
    words = [w for w in re.findall(r"[a-z][a-z'-]+", text.lower()) if w not in _STOPWORDS]
    return frozenset(w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words) - _GENERIC_NOUNS


def _subjects(sentence: str) -> list[tuple[int, str]]:
    """Each policy word with its position, joined to a variant before it ("express delivery", "return shipping")."""
    matches = list(_TOPIC.finditer(sentence))
    found = []
    for match, following in zip(matches, matches[1:] + [None]):
        if following is not None and not sentence[match.end():following.start()].strip():
            continue  # it qualifies the next policy word
        if _TIME_REFERENCE.search(sentence, 0, match.start()):
            continue
        name = match.lastgroup
        previous = sentence[:match.start()].split()
        qualifier = previous[-1].lower() if previous else ""
        compound = _TOPIC.fullmatch(qualifier)
        if compound:
            name = f"{compound.lastgroup} {name}"
        elif qualifier in _VARIANTS:
            name = f"{qualifier} {name}"
        found.append((match.start(), name))
    return found


def _owner(sentence: str, subjects: list[tuple[int, str]], start: int, end: int) -> str | None:
    """The nearest policy word before a quantity, else one right after it that it describes ("a 2-year warranty")."""
    before = [name for at, name in subjects if at < start]
    if before:
        return before[-1]
    after = [name for at, name in subjects if at >= end and len(sentence[end:at].split()) <= 2]
    return after[0] if after else None


def _names(sentence: str) -> frozenset[str]:
    """Capitalised words past the start of a sentence (UK, DHL, Portugal): they narrow what a quantity applies to."""
    names = set()
    for match in re.finditer(r"\b[A-Z][\w&-]*", sentence):
        lead = sentence[:match.start()].rstrip()
        word = match.group().lower()
        if not lead or lead[-1] in ".!?:-*•#" or len(word) < 2:
            continue  # a sentence, a line after a colon or a bullet starts capitalised anyway
        if word not in _VARIANTS and not _TOPIC.fullmatch(word):
            names.add(word)
    return frozenset(names)


def _same_scope(names_a: frozenset[str], names_b: frozenset[str]) -> bool:
    """Sentences that each name something, and nothing in common (UK, US), are about different things."""
    return not (names_a and names_b) or bool(names_a & names_b)


def _quantities(sentence: str) -> list[tuple[int, int, str, tuple[float, float]]]:
    found = []
    for match in _DURATION.finditer(sentence):
        low, high, working, unit = match.groups()
        kind, size = ("working days", 1) if working and unit.lower() == "day" else _UNITS[unit.lower()]
        value = (float(low.replace(",", ".")) * size, float((high or low).replace(",", ".")) * size)
        found.append((match.start(), match.end(), kind, value))
    for match in _MONEY.finditer(sentence):
        symbol, raw = (match.group(1), match.group(2)) if match.group(1) else (match.group(4), match.group(3))
        amount = _amount(raw)
        if amount is None:
            continue
        limit = _LIMIT_BEFORE.search(sentence, 0, match.start()) or _LIMIT_AFTER.match(sentence, match.end())
        kind = _CURRENCIES[symbol.lower()] + (" limit" if limit else "")
        found.append((match.start(), match.end(), kind, (amount, amount)))
    return found


def _amount(raw: str) -> float | None:
    """4.90, 4,90 and 1,200 alike; anything else is skipped rather than guessed."""
    if re.fullmatch(r"\d+(?:[.,]\d{1,2})?", raw):
        return float(raw.replace(",", "."))
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
        return float(re.sub(r"[.,]", "", raw))
    return None
