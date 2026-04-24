from __future__ import annotations

from app.core.memory.store import SECTIONS
from app.core.time import utc_now
from app.db.models import AgentMemory

BUNDLE_DELIMITER = "<!-- memory-entry -->"
BUNDLE_HEADER = "<!-- agent-memory-bundle v1 -->"

# Oversized bundles are refused whole, not half-applied: anything this large is a mistake or an attack.
MAX_IMPORT_ENTRIES = 200
MAX_IMPORT_CHARS = 400_000


def _fm_quote(value: str) -> str:
    return '"' + str(value or "").replace("\\", "\\\\").replace('"', '\\"') + '"'


def _fm_unquote(value: str) -> str:
    value = (value or "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value.replace('\\"', '"').replace("\\\\", "\\")


def export_bundle(entries: list[AgentMemory], *, agent_id: str) -> str:
    out = [
        BUNDLE_HEADER,
        f"<!-- agent: {agent_id} -->",
        f"<!-- exported: {utc_now().isoformat()} -->",
        f"<!-- entries: {len(entries)} -->",
        "",
    ]
    for entry in entries:
        out.append(BUNDLE_DELIMITER)
        out.append("---")
        out.append(f"id: {entry.id}")
        out.append(f"section: {entry.section}")
        out.append(f"title: {_fm_quote(entry.title)}")
        out.append(f"status: {entry.status}")
        out.append(f"confidence: {entry.confidence}")
        out.append(f"source_thread_id: {entry.source_thread_id}")
        out.append(f"source_run_id: {entry.source_run_id}")
        out.append(f"created: {entry.created_at.isoformat() if entry.created_at else ''}")
        out.append(f"updated: {entry.updated_at.isoformat() if entry.updated_at else ''}")
        out.append(f"included_count: {entry.used_count or 0}")
        out.append(
            f"last_included: {entry.last_used_at.isoformat() if entry.last_used_at else ''}"
        )
        out.append("---")
        out.append("")
        out.append("## Summary")
        out.append(entry.summary or "")
        out.append("")
        out.append("## Details")
        out.append(entry.details_md or "")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


class ParsedEntry:
    __slots__ = (
        "section", "title", "summary", "details_md",
        "source_thread_id", "source_run_id", "confidence", "claimed_status", "error",
    )

    def __init__(self, **kw):
        for slot in self.__slots__:
            setattr(self, slot, kw.get(slot))


def parse_bundle(text: str) -> list[ParsedEntry]:
    if text and len(text) > MAX_IMPORT_CHARS:
        raise ValueError(
            f"Bundle is {len(text)} characters; the limit is {MAX_IMPORT_CHARS}."
        )

    chunks = [c for c in (text or "").split(BUNDLE_DELIMITER)[1:] if c.strip()]
    if not chunks:
        stripped = (text or "").lstrip()
        chunks = [stripped] if stripped.startswith("---") else []

    parsed: list[ParsedEntry] = []
    for chunk in chunks:
        parsed.append(_parse_entry(chunk))
    return parsed


def _parse_entry(chunk: str) -> ParsedEntry:
    lines = chunk.strip().splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines or lines[0].strip() != "---":
        return ParsedEntry(error="entry has no `---` front matter block")

    front: dict[str, str] = {}
    body_start = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            body_start = index + 1
            break
        if ":" in line:
            key, _, value = line.partition(":")
            front[key.strip().lower()] = value.strip()
    if body_start is None:
        return ParsedEntry(error="front matter block is not closed with `---`")

    summary, details = _split_body(lines[body_start:])

    section = front.get("section", "").strip().lower()
    title = _fm_unquote(front.get("title", ""))
    if section not in SECTIONS:
        return ParsedEntry(
            title=title or None,
            error=f"section {section!r} is not one of {', '.join(SECTIONS)}",
        )
    if not title:
        return ParsedEntry(error="entry has no title")
    if not summary.strip():
        return ParsedEntry(title=title, error="entry has no `## Summary` text")

    try:
        confidence = float(front.get("confidence", "0.5"))
    except ValueError:
        confidence = 0.5

    return ParsedEntry(
        section=section,
        title=title[:200],
        summary=summary.strip(),
        details_md=details.strip(),
        source_thread_id=_fm_unquote(front.get("source_thread_id", "")),
        source_run_id=_fm_unquote(front.get("source_run_id", "")),
        confidence=max(0.0, min(1.0, confidence)),
        claimed_status=(front.get("status", "") or "").strip().lower() or None,
        error=None,
    )


def _split_body(lines: list[str]) -> tuple[str, str]:
    summary: list[str] = []
    details: list[str] = []
    target = None
    for line in lines:
        heading = line.strip().lower()
        if heading.startswith("## summary"):
            target = summary
            continue
        if heading.startswith("## details"):
            target = details
            continue
        if target is None:
            target = summary
        target.append(line)
    return "\n".join(summary).strip(), "\n".join(details).strip()
