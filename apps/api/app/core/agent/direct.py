from __future__ import annotations

import re

# Questions that need a live store lookup; only applied when the store tools are connected.
_LIVE_DATA = re.compile(
    r"(\bmy (order|orders|package|parcel|delivery|shipment|refund|return|account|invoice|subscription|payment)\b"
    r"|\border (number|no\.?|#|id|status)\b"
    r"|\b(track|tracking|where is|where'?s|status of|has .{0,20} (shipped|arrived|been sent))\b"
    r"|#\s?\d{3,}"
    r"|\b\d{5,}\b"
    r"|\b[a-z]{2,4}-?\d{4,}\b)",
    re.IGNORECASE,
)

COMMERCE_TOOL_PREFIXES = ("shopify_",)

# Shopify's default order names: "#1004", "order 1004", "order number: 1004", "order no. #1004".
_ORDER_REFERENCE = re.compile(r"(?:#\s?|\border\s*(?:number|no\.?|#)?\s*:?\s*#?)(\d{3,12})\b", re.IGNORECASE)


def asks_for_live_data(query: str) -> bool:
    return bool(_LIVE_DATA.search(query or ""))


def seed_top_score(seed: dict | None) -> float:
    if not seed or not seed.get("success"):
        return 0.0
    data = seed.get("data") or {}
    if data.get("below_threshold") or data.get("has_conflict"):
        return 0.0
    scores = [
        float(chunk.get("score") or 0.0)
        for chunk in (data.get("chunks") or [])
        if isinstance(chunk, dict)
    ]
    return max(scores, default=0.0)


def direct_answer_eligible(
    query: str,
    seed: dict | None,
    *,
    tool_names: list[str] | tuple[str, ...],
    enabled: bool,
    min_score: float,
) -> bool:
    if not enabled or not seed:
        return False
    if seed_top_score(seed) < min_score:
        return False
    has_commerce = any(name.startswith(COMMERCE_TOOL_PREFIXES) for name in tool_names)
    return not (has_commerce and asks_for_live_data(query))


def citations_in_seed(citations: list[dict] | None, seed: dict | None) -> bool:
    if not citations:
        return False
    data = (seed or {}).get("data") or {}
    known = {
        str(chunk.get("chunk_id") or "")
        for chunk in (data.get("chunks") or [])
        if isinstance(chunk, dict)
    }
    for citation in citations:
        chunk_id = str((citation or {}).get("chunk_id") or (citation or {}).get("id") or "")
        if not chunk_id or chunk_id.startswith(("conversation:", "tool:", "memory:")):
            continue
        if chunk_id not in known:
            return False
    return True


def seed_came_back_empty(seed: dict | None) -> bool:
    if not seed or not seed.get("success"):
        return False
    data = seed.get("data") or {}
    if data.get("has_conflict"):
        return False
    return bool(data.get("below_threshold")) or not data.get("chunks")


def empty_seed_settles_search(
    query: str,
    seed: dict | None,
    *,
    first_turn: bool,
    returning_visitor: bool,
    tool_names: list[str] | tuple[str, ...],
    enabled: bool,
) -> bool:
    if not enabled or not first_turn or returning_visitor:
        return False
    if any(name.startswith(COMMERCE_TOOL_PREFIXES) for name in tool_names):
        return False
    return seed_came_back_empty(seed)


_NOT_PRODUCT_WORDS = frozenset("""
    a about above all also am an and any anything are as at available availability
    be below best buy can cheap cheaper cheapest cost costs could currently do does
    dollar dollars each else euro euros every expensive for from get give got has
    have how i if in inr is it its item items just know less like list looking me
    more most much my need of on one ones or order our over pay please price priced
    prices pricing product products rupee rupees sale sell selling sells shop show
    some something stock store tell than that the them there these they this those
    to under usd want was we what when where which who why will with would you your
""".split())


def _singular(word: str) -> str:
    """Shopify matches word starts, so plurals are cut to a shared stem (hoodies -> hood, berries -> berr)."""
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3]
    if len(word) > 4 and word.endswith(("sses", "shes", "ches", "xes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def product_search_terms(query: str, *, limit: int = 4) -> list[str]:
    terms: list[str] = []
    for raw in re.findall(r"[a-z0-9]+(?:'[a-z]+)?", (query or "").lower()):
        word = re.sub(r"'s$", "", raw).replace("'", "")
        if word.isdigit() or len(word) < 3 or word in _NOT_PRODUCT_WORDS:
            continue
        word = _singular(word)
        if len(word) < 3 or word in _NOT_PRODUCT_WORDS or word in terms:
            continue
        terms.append(word)
    return terms[:limit]


def order_reference(query: str, messages: list[dict]) -> str | None:
    """The order number in this message, else in the customer's own earlier messages, newest first."""
    earlier = [m.get("content") or "" for m in reversed(messages) if m.get("role") == "user"]
    for text in (query, *earlier):
        found = _ORDER_REFERENCE.search(text or "")
        if found:
            return f"#{found.group(1)}"
    return None
