from __future__ import annotations

import logging
import re

import fitz

logger = logging.getLogger(__name__)


_HEADING_SIZE_MARGIN = 0.5

# The chunker reads markdown headings of level 1-4 only; a deeper heading would be invisible to it.
_MAX_HEADING_LEVEL = 4

_BOLD_HEADING_MAX_CHARS = 80

_BOLD_FLAG = 1 << 4

_FURNITURE_ZONE = 0.08


def _spans(doc: fitz.Document):
    for i in range(doc.page_count):
        page = doc.load_page(i)
        height = page.rect.height or 1.0
        for block in page.get_text("dict").get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                bbox = line.get("bbox") or block.get("bbox") or (0, 0, 0, 0)
                if bbox[1] < height * _FURNITURE_ZONE or bbox[3] > height * (1 - _FURNITURE_ZONE):
                    continue
                for span in line.get("spans", []):
                    yield span


def _body_font_size(doc: fitz.Document) -> float:
    weights: dict[float, int] = {}
    for span in _spans(doc):
        size = _bucket(span.get("size", 0))
        weights[size] = weights.get(size, 0) + len(span.get("text", ""))

    weights.pop(0.0, None)
    if not weights:
        return 0.0
    return max(weights.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def _heading_levels(doc: fitz.Document, body_size: float) -> dict[float, int]:
    if not body_size:
        return {}

    sizes = {
        _bucket(span.get("size", 0))
        for span in _spans(doc)
        if _bucket(span.get("size", 0)) >= body_size + _HEADING_SIZE_MARGIN
    }
    ordered = sorted(sizes, reverse=True)[:_MAX_HEADING_LEVEL]
    return {size: level for level, size in enumerate(ordered, start=1)}


def _bucket(size: float) -> float:
    return round(float(size) * 2) / 2


def _page_lines(page: fitz.Page, body_size: float, heading_levels: dict[float, int]) -> list[dict]:
    tables = _find_tables(page)
    height = page.rect.height or 1.0

    items: list[dict] = []
    consumed: set[int] = set()

    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue

        bbox = block.get("bbox", (0, 0, 0, 0))
        owner = _covering_table(bbox, tables)
        if owner is not None:
            index = tables.index(owner)
            if index not in consumed:
                consumed.add(index)
                items.append(
                    {
                        "kind": "table",
                        "text": _table_markdown(owner),
                        "level": 0,
                        "furniture": False,
                    }
                )
            continue

        for line in block.get("lines", []):
            text = "".join(span.get("text", "") for span in line.get("spans", []))
            text = re.sub(r"[ \t]+", " ", text).strip()
            if not text:
                continue

            level = _heading_level(line, text, body_size, heading_levels)
            y0 = line.get("bbox", bbox)[1]
            y1 = line.get("bbox", bbox)[3]
            items.append(
                {
                    "kind": "heading" if level else "text",
                    "text": text,
                    "level": level,
                    "furniture": y0 < height * _FURNITURE_ZONE
                    or y1 > height * (1 - _FURNITURE_ZONE),
                }
            )

    for index, table in enumerate(tables):
        if index not in consumed:
            items.append(
                {"kind": "table", "text": _table_markdown(table), "level": 0, "furniture": False}
            )

    return [item for item in items if item["text"]]


def _heading_level(line: dict, text: str, body_size: float, heading_levels: dict[float, int]) -> int:
    spans = line.get("spans", [])
    if not spans:
        return 0

    largest = max(_bucket(span.get("size", 0)) for span in spans)
    if largest in heading_levels:
        return heading_levels[largest]

    all_bold = all(span.get("flags", 0) & _BOLD_FLAG for span in spans)
    if (
        all_bold
        and largest >= body_size
        and len(text) <= _BOLD_HEADING_MAX_CHARS
        and not text.rstrip().endswith((".", ",", ";", ":"))
    ):
        return min(_MAX_HEADING_LEVEL, len(heading_levels) + 1)

    return 0


def _find_tables(page: fitz.Page) -> list:
    try:
        return list(page.find_tables().tables)
    except Exception as exc:
        logger.warning("Table detection failed on page %d: %s", page.number + 1, exc)
        return []


def _covering_table(bbox, tables):
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    for table in tables:
        x0, y0, x1, y1 = table.bbox
        if x0 <= cx <= x1 and y0 <= cy <= y1:
            return table
    return None


def _table_markdown(table) -> str:
    try:
        rows = table.extract()
    except Exception as exc:
        logger.warning("Table extraction failed: %s", exc)
        return ""

    header: list[str] | None = None
    try:
        if table.header is not None and table.header.external and table.header.names:
            header = [_cell(name) for name in table.header.names]
    except Exception:
        header = None

    body = [[_cell(c) for c in row] for row in rows]
    body = [row for row in body if any(row)]
    if not body and not header:
        return ""

    if header is None:
        header, body = body[0], body[1:]

    width = max([len(header)] + [len(row) for row in body])
    lines = [
        _row(header, width),
        "| " + " | ".join(["---"] * width) + " |",
    ]
    lines.extend(_row(row, width) for row in body)
    return "\n".join(lines)


def _row(cells: list[str], width: int) -> str:
    padded = list(cells) + [""] * (width - len(cells))
    return "| " + " | ".join(padded) + " |"


def _cell(value) -> str:
    text = "" if value is None else str(value)
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()
