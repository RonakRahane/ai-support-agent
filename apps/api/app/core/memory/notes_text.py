from __future__ import annotations

import re
from dataclasses import dataclass

QUICK_NOTES_HEADING = "Quick notes"

_HEADING = re.compile(r"^##[ \t]+(.*\S)[ \t]*$")


@dataclass(frozen=True)
class NoteSection:
    heading: str
    body: str


def heading_of(line: str) -> str | None:
    """The text of a `## ` heading line, or None; `###` and deeper stay inside their section."""
    match = _HEADING.match(line)
    if match is None:
        return None
    return match.group(1).rstrip("#").strip() or None


def split_sections(content_md: str) -> list[NoteSection]:
    """One section per `## ` heading, and the text before the first heading as one more (heading "")."""
    sections: list[NoteSection] = []
    heading = ""
    lines: list[str] = []
    for line in content_md.splitlines():
        found = heading_of(line)
        if found is None:
            lines.append(line)
            continue
        _close(sections, heading, lines)
        heading, lines = found, []
    _close(sections, heading, lines)
    return sections


def _close(sections: list[NoteSection], heading: str, lines: list[str]) -> None:
    body = "\n".join(lines).strip()
    if heading or body:
        sections.append(NoteSection(heading=heading, body=body))


def append_quick_note(content_md: str, note: str) -> str:
    """Adds one bullet at the end of the Quick notes section, opening that section at the end if there is none."""
    bullet = "- " + " ".join(note.split())
    lines = content_md.split("\n")
    start = next(
        (i for i, line in enumerate(lines) if (heading_of(line) or "").casefold() == QUICK_NOTES_HEADING.casefold()),
        None,
    )
    if start is None:
        return append_section(content_md, f"## {QUICK_NOTES_HEADING}\n{bullet}")

    end = next((i for i in range(start + 1, len(lines)) if heading_of(lines[i]) is not None), len(lines))
    last = max((i for i in range(start, end) if lines[i].strip()), default=start)
    lines.insert(last + 1, bullet)
    return "\n".join(lines)


def append_section(content_md: str, section_md: str) -> str:
    base = content_md.rstrip()
    return f"{base}\n\n{section_md.strip()}\n" if base else f"{section_md.strip()}\n"


def entry_section(title: str, summary: str, details_md: str = "") -> str:
    """A guidance entry as one notes section: its own `##` headings move down a level so it stays one section."""
    head = "## " + (" ".join(title.split()) or "Moved from guidance")
    details = "\n".join(
        f"#{line}" if heading_of(line) is not None else line for line in details_md.strip().splitlines()
    )
    body = "\n\n".join(part for part in (summary.strip(), details) if part)
    return f"{head}\n{body}" if body else head
