from __future__ import annotations

from typing import Any

from app.core.time import utc_now
from app.core.widget.config import DESIGN_FIELDS, _bounded, _text, read_design

# agents.config is shared JSONB (the origin allowlist lives there too): writers spread what they were
# given and never write a key they do not own.

# The draft is a nested key the public config endpoint never reads, so unpublished edits stay invisible.
DRAFT_KEY = "widget_draft"
VERSIONS_KEY = "widget_versions"
VERSION_NUMBER_KEY = "widget_published_version"
PUBLISHED_AT_KEY = "widget_published_at"

MAX_VERSIONS = 10


def draft_design(config: dict[str, Any] | None) -> dict[str, Any]:
    cfg = config or {}
    stored = cfg.get(DRAFT_KEY)
    return read_design(stored if isinstance(stored, dict) else cfg)


def read_versions(config: dict[str, Any] | None) -> list[dict[str, Any]]:
    entries = (config or {}).get(VERSIONS_KEY)
    if not isinstance(entries, list):
        return []
    return [
        {
            "version": _bounded(entry.get("version"), 0, 10**9, 0),
            "published_at": _text(entry.get("published_at"), 64, ""),
            "design": read_design(entry.get("design")),
        }
        for entry in entries
        if isinstance(entry, dict)
    ]


def store_draft(config: dict[str, Any] | None, design: dict[str, Any]) -> dict[str, Any]:
    return {
        **(config or {}),
        DRAFT_KEY: {**design, "updated_at": utc_now().isoformat()},
    }


def publish_draft(config: dict[str, Any] | None, design: dict[str, Any]) -> dict[str, Any]:
    current = dict(config or {})
    history_so_far = read_versions(current)
    highest = max(
        [_bounded(current.get(VERSION_NUMBER_KEY), 0, 10**9, 0)]
        + [entry["version"] for entry in history_so_far]
    )
    version = highest + 1
    published_at = utc_now().isoformat()

    entry = {"version": version, "published_at": published_at, "design": dict(design)}
    history = [entry, *history_so_far][:MAX_VERSIONS]

    return {
        **current,
        **design,
        DRAFT_KEY: {**design, "updated_at": published_at},
        VERSION_NUMBER_KEY: version,
        PUBLISHED_AT_KEY: published_at,
        VERSIONS_KEY: history,
    }


def unpublish(config: dict[str, Any] | None) -> dict[str, Any]:
    current = dict(config or {})
    for field in DESIGN_FIELDS:
        current.pop(field, None)
    current[PUBLISHED_AT_KEY] = None
    return current


def is_live(config: dict[str, Any] | None) -> bool:
    return bool((config or {}).get(PUBLISHED_AT_KEY))


def designs_match(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return all(left.get(field) == right.get(field) for field in DESIGN_FIELDS)
