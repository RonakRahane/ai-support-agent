from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.core.widget.config import URL
from app.tools.base import LIVE_SOURCE_SCHEME, is_live_data_tool, live_source_id

if TYPE_CHECKING:
    from app.core.chat.service import ChatOutcome

KIND_KB = "kb"
KIND_RECORD = "record"

SEARCH_TOOLS = ("search_kb", "search_kb_keyword")

_PUBLIC_KEYS = ("chunk_id", "title", "excerpt", "score", "source_type", "url")
# The visitor's own earlier words and the merchant's guidance notes are never shown back as sources.
_NOT_A_SOURCE = ("conversation:", "memory:")
_MAX_NAME = 60

# A record is titled from its own result, never from the title the model wrote.
_RECORD_TITLES = {
    "shopify_get_customer": "Your account",
    "get_customer_profile": "Your support history",
    "get_past_conversations": "Your earlier conversations",
}
_STORE_NOTE = " (live store data)"


def citation_kind(citation: dict) -> str | None:
    chunk_id = str(citation.get("chunk_id") or "")
    if chunk_id.startswith(LIVE_SOURCE_SCHEME):
        return KIND_RECORD
    if chunk_id.startswith(_NOT_A_SOURCE):
        return None
    return KIND_KB


def with_kinds(citations: list[dict] | None) -> list[dict]:
    out = []
    for citation in citations or []:
        if not isinstance(citation, dict):
            continue
        kind = citation_kind(citation)
        out.append({**citation, "kind": kind} if kind else dict(citation))
    return out


def ran_ok(call: Any) -> bool:
    return isinstance(call, dict) and not call.get("refused") and call.get("success", True) is not False


def _results(calls: list[dict], tool_name: str) -> list[dict]:
    return [
        call["result"] for call in calls
        if ran_ok(call) and call.get("tool_name") == tool_name and isinstance(call.get("result"), dict)
    ]


def _distinct(values: list[Any]) -> list[str]:
    seen: list[str] = []
    for value in values:
        text = str(value or "").strip()[:_MAX_NAME]
        if text and text not in seen:
            seen.append(text)
    return seen


def order_numbers(calls: list[dict]) -> list[str]:
    return _distinct([
        (result.get("order") or {}).get("order_number")
        for result in _results(calls, "shopify_get_order") if isinstance(result.get("order"), dict)
    ])


def product_names(calls: list[dict]) -> list[str]:
    return _distinct([
        product.get("title")
        for result in _results(calls, "shopify_search_products")
        for product in result.get("products") or [] if isinstance(product, dict)
    ])


def names(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return f"{items[0]} and {len(items) - 1} more"


def record_title(tool_name: str, calls: list[dict]) -> str:
    if tool_name == "shopify_get_order":
        numbers = order_numbers(calls)
        title = f"{'Orders' if len(numbers) > 1 else 'Order'} {names(numbers)}" if numbers else "Your order"
    elif tool_name == "shopify_search_products":
        title = names(product_names(calls)) or "Products"
    else:
        title = _RECORD_TITLES.get(tool_name, "Your details")
    return title + (_STORE_NOTE if tool_name.startswith("shopify_") else "")


def _record_url(tool_name: str, calls: list[dict]) -> str | None:
    """Links out only to a customer-facing page: the tracking page of the single order shown."""
    if tool_name != "shopify_get_order":
        return None
    urls = _distinct([
        ((result.get("order") or {}).get("tracking") or {}).get("url")
        for result in _results(calls, tool_name) if isinstance(result.get("order"), dict)
    ])
    return urls[0] if len(order_numbers(calls)) == 1 and len(urls) == 1 else None


def _public(citation: dict, calls: list[dict]) -> dict | None:
    kind = citation_kind(citation)
    if kind is None:
        return None
    public = {key: citation[key] for key in _PUBLIC_KEYS if key in citation}
    if kind == KIND_RECORD:
        tool_name = str(citation.get("chunk_id"))[len(LIVE_SOURCE_SCHEME):]
        public["title"] = record_title(tool_name, calls)
        public["url"] = _record_url(tool_name, calls)
    else:
        public["title"] = str(citation.get("source_title") or citation.get("title") or "").strip() or "Help article"
    url = public.get("url")
    if not (isinstance(url, str) and URL.match(url)):
        public.pop("url", None)
    public["kind"] = kind
    return public


def _distinct_sources(sources: list[dict | None]) -> list[dict]:
    seen: set[tuple] = set()
    out = []
    for source in sources:
        if source is None:
            continue
        key = (source["kind"], source.get("url") or source["title"])
        if key not in seen:
            seen.add(key)
            out.append(source)
    return out


def checked_sources(calls: list[dict]) -> list[dict]:
    found: list[dict | None] = []
    for call in calls:
        if not ran_ok(call):
            continue
        name = str(call.get("tool_name") or "")
        result = call.get("result") if isinstance(call.get("result"), dict) else {}
        if name in SEARCH_TOOLS:
            found.extend(
                _public({key: chunk.get(key) for key in ("chunk_id", "title", "source_type", "url")}, calls)
                for chunk in result.get("chunks") or [] if isinstance(chunk, dict) and chunk.get("chunk_id")
            )
        elif is_live_data_tool(name) and result.get("found", True):
            found.append(_public({"chunk_id": live_source_id(name)}, calls))
    return _distinct_sources(found)


def public_citations(outcome: ChatOutcome) -> list[dict]:
    calls = [call for call in outcome.tool_calls or [] if isinstance(call, dict)]
    cited = _distinct_sources([
        _public(citation, calls) for citation in outcome.citations or [] if isinstance(citation, dict)
    ])
    if cited or outcome.response_type != "escalate":
        return cited
    return checked_sources(calls)
