from __future__ import annotations

DIAGNOSTICS_VERSION = 1

_STATUS_ORDER = ("ok", "ocr", "blank", "unreadable")


def page_diagnostics(pages: list[dict]) -> dict:
    """Keys are short (p, s, t) to keep up to 1500 entries small; blank pages are kept, never dropped."""
    entries = [
        {
            "p": int(page.get("page") or index + 1),
            "s": str(page.get("status") or "ok"),
            "t": int((page.get("metadata") or {}).get("table_count") or 0),
        }
        for index, page in enumerate(pages)
    ]

    counts = {status: 0 for status in _STATUS_ORDER}
    for entry in entries:
        counts[entry["s"]] = counts.get(entry["s"], 0) + 1

    return {
        "version": DIAGNOSTICS_VERSION,
        "total_pages": len(entries),
        "pages": entries,
        "counts": counts,
        "table_count": sum(entry["t"] for entry in entries),
    }


def pages_with_status(diagnostics: dict | None, status: str) -> list[int]:
    if not diagnostics:
        return []
    return [
        int(entry["p"])
        for entry in diagnostics.get("pages") or []
        if entry.get("s") == status
    ]


def pages_with_tables(diagnostics: dict | None) -> list[int]:
    if not diagnostics:
        return []
    return [
        int(entry["p"])
        for entry in diagnostics.get("pages") or []
        if int(entry.get("t") or 0) > 0
    ]


def summarise(diagnostics: dict | None) -> str | None:
    if not diagnostics or not diagnostics.get("pages"):
        return None

    total = int(diagnostics.get("total_pages") or 0)
    if total == 0:
        return None

    from app.rag.parser import describe_pages

    counts = diagnostics.get("counts") or {}
    clauses: list[str] = []

    read = int(counts.get("ok") or 0)
    if read:
        clauses.append(
            f"{read} of {total} {_plural(total, 'page')} {_were_n(read)} read directly"
        )

    ocr = pages_with_status(diagnostics, "ocr")
    if ocr:
        clauses.append(
            f"{_plural(len(ocr), 'page')} {describe_pages(ocr)} had no text layer "
            f"and {_were(ocr)} recovered by OCR"
        )

    unreadable = pages_with_status(diagnostics, "unreadable")
    if unreadable:
        clauses.append(
            f"{_plural(len(unreadable), 'page')} {describe_pages(unreadable)} "
            f"{_are(unreadable)} "
            f"{'a scanned image' if len(unreadable) == 1 else 'scanned images'} "
            f"that OCR could not read, so "
            f"{_their(unreadable)} content is not searchable"
        )

    blank = pages_with_status(diagnostics, "blank")
    if blank:
        clauses.append(
            f"{_plural(len(blank), 'page')} {describe_pages(blank)} "
            f"{_are(blank)} blank"
        )

    tables = pages_with_tables(diagnostics)
    if tables:
        count = int(diagnostics.get("table_count") or 0)
        clauses.append(
            f"{count} {_plural(count, 'table')} {_were_n(count)} preserved on "
            f"{_plural(len(tables), 'page')} {describe_pages(tables)}"
        )

    if not clauses:
        return None

    if len(clauses) == 1:
        return _sentence(clauses[0])
    if len(clauses) == 2:
        return _sentence(f"{clauses[0]}, and {clauses[1]}")
    return _sentence("; ".join(clauses[:-1]) + "; and " + clauses[-1])


def _plural(count: int, noun: str) -> str:
    return noun if count == 1 else noun + "s"


def _are(numbers: list[int]) -> str:
    return "is" if len(numbers) == 1 else "are"


def _were(numbers: list[int]) -> str:
    return "was" if len(numbers) == 1 else "were"


def _were_n(count: int) -> str:
    return "was" if count == 1 else "were"


def _their(numbers: list[int]) -> str:
    return "its" if len(numbers) == 1 else "their"


def _sentence(body: str) -> str:
    return body[0].upper() + body[1:] + "."
