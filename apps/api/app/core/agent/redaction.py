from __future__ import annotations

from typing import Any

from app.core.agent.verification import redact_internals


__all__ = ["redact_internals", "redact_payload", "summarize_tool_result"]

# Matched case-insensitively as substrings, so shopify_access_token and apiKey are both caught.
_SENSITIVE_KEY_FRAGMENTS = (
    "token",
    "secret",
    "password",
    "api_key",
    "apikey",
    "authorization",
    "credential",
    "access_token",
    "encrypted",
)

MAX_STRING_CHARS = 500
MAX_LIST_ITEMS = 10
MAX_DEPTH = 6

_REDACTED = "[redacted]"
_TRUNCATED_SUFFIX = "...[truncated]"


def redact_payload(value: Any, _depth: int = 0) -> Any:
    if _depth > MAX_DEPTH:
        return "[depth-limit]"

    if value is None or isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        return _truncate(value)

    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            if _is_sensitive_key(key_str):
                redacted[key_str] = _REDACTED
            else:
                redacted[key_str] = redact_payload(item, _depth + 1)
        return redacted

    if isinstance(value, (list, tuple, set)):
        items = list(value)
        capped = [redact_payload(item, _depth + 1) for item in items[:MAX_LIST_ITEMS]]
        if len(items) > MAX_LIST_ITEMS:
            capped.append(f"[{len(items) - MAX_LIST_ITEMS} more items omitted]")
        return capped

    return _truncate(str(value))


def summarize_tool_result(tool_name: str, data: dict | None) -> dict:
    """Search results keep only chunk ids, titles and scores: the audit needs the sources, not the text."""
    if not data:
        return {}

    if tool_name in ("search_kb", "search_kb_keyword"):
        chunks = data.get("chunks") or []
        return redact_payload(
            {
                "chunk_count": len(chunks),
                "chunks": [
                    {
                        "chunk_id": c.get("chunk_id"),
                        "title": c.get("title"),
                        "score": c.get("score"),
                    }
                    for c in chunks
                    if isinstance(c, dict)
                ],
                "has_conflict": data.get("has_conflict", False),
                "below_threshold": data.get("below_threshold", False),
            }
        )

    return redact_payload(data)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS)


def _truncate(text: str) -> str:
    if len(text) <= MAX_STRING_CHARS:
        return text
    return text[:MAX_STRING_CHARS] + _TRUNCATED_SUFFIX
