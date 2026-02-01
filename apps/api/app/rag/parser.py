"""Blank and unreadable pages are recorded, never dropped, so page numbers stay right for citations."""

from __future__ import annotations

import logging
import os
import re

import fitz

from app.rag import pdf_thread
from app.rag.pdf_layout import _body_font_size, _heading_levels, _page_lines

logger = logging.getLogger(__name__)

OK = "ok"
OCR = "ocr"
BLANK = "blank"
UNREADABLE = "unreadable"

_SCAN_COVERAGE = 0.5


_ocr_probe: bool | None = None


def ocr_available() -> bool:
    global _ocr_probe

    if os.getenv("KNOWLEDGE_OCR_DISABLED", "").strip() not in ("", "0", "false"):
        return False

    if _ocr_probe is None:
        try:
            pdf_thread.call(_probe_ocr)
            _ocr_probe = True
        except Exception as exc:
            logger.info("OCR is unavailable in this process (%s).", exc)
            _ocr_probe = False

    return _ocr_probe


def _probe_ocr() -> None:
    probe = fitz.open()
    try:
        probe.new_page().get_textpage_ocr(full=False)
    finally:
        probe.close()


def reset_ocr_probe() -> None:
    global _ocr_probe
    _ocr_probe = None


def parse_pdf(file_bytes: bytes, filename: str) -> list[dict]:
    """One record per page, in order; runs on the PyMuPDF thread, as MuPDF is single-threaded."""
    return pdf_thread.call(_parse_pdf, file_bytes, filename)


def _parse_pdf(file_bytes: bytes, filename: str) -> list[dict]:
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        if doc.needs_pass:
            # fitz.open accepts an encrypted file and yields empty pages that look blank; raise so the merchant knows.
            raise ValueError("The PDF is password-protected.")

        total = doc.page_count
        body_size = _body_font_size(doc)
        heading_levels = _heading_levels(doc, body_size)

        per_page = [_page_lines(doc.load_page(i), body_size, heading_levels) for i in range(total)]
        furniture = _repeated_furniture(per_page)

        pages = []
        for index, lines in enumerate(per_page):
            kept = [ln for ln in lines if not (ln["furniture"] and _norm(ln["text"]) in furniture)]
            text = _render(kept)
            status = OK if text else _empty_page_status(doc.load_page(index))

            if status == UNREADABLE and ocr_available():
                recognised = _ocr_page(doc.load_page(index))
                if recognised:
                    text, status = recognised, OCR

            pages.append(
                {
                    "page": index + 1,
                    "text": text,
                    "status": status,
                    "metadata": {
                        "filename": filename,
                        "page": index + 1,
                        "total_pages": total,
                        "status": status,
                        "table_count": sum(1 for ln in kept if ln["kind"] == "table"),
                    },
                }
            )

        return pages
    finally:
        doc.close()


def parse_text(text: str, title: str = "Pasted Text") -> list[dict]:
    if not text.strip():
        return []

    return [
        {
            "page": 1,
            "text": text.strip(),
            "status": OK,
            "metadata": {
                "source": "text_input",
                "title": title,
                "page": 1,
                "total_pages": 1,
                "status": OK,
            },
        }
    ]


def readable_pages(pages: list[dict]) -> list[dict]:
    return [p for p in pages if (p.get("text") or "").strip()]


def unreadable_page_numbers(pages: list[dict]) -> list[int]:
    return [p["page"] for p in pages if p.get("status") == UNREADABLE]


def describe_pages(numbers: list[int]) -> str:
    if not numbers:
        return ""

    runs: list[list[int]] = []
    for n in sorted(set(numbers)):
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])

    parts = [str(r[0]) if len(r) == 1 else f"{r[0]}–{r[-1]}" for r in runs]
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _empty_page_status(page: fitz.Page) -> str:
    try:
        area = abs(page.rect.get_area()) or 1.0
        covered = 0.0
        for image in page.get_images(full=True):
            for rect in page.get_image_rects(image[0]):
                covered += abs(rect.get_area())
        if covered / area >= _SCAN_COVERAGE:
            return UNREADABLE
        if page.get_images() or page.get_drawings():
            return UNREADABLE
    except Exception:
        return UNREADABLE

    return BLANK


def _ocr_page(page: fitz.Page) -> str:
    try:
        return page.get_text("text", textpage=page.get_textpage_ocr(full=True)).strip()
    except Exception as exc:
        logger.warning("OCR failed on page %d: %s", page.number + 1, exc)
        return ""


def _repeated_furniture(per_page: list[list[dict]]) -> set[str]:
    pages = len(per_page)
    if pages < 3:
        return set()

    counts: dict[str, int] = {}
    for lines in per_page:
        seen = {_norm(ln["text"]) for ln in lines if ln["furniture"] and ln["kind"] != "table"}
        for key in seen:
            counts[key] = counts.get(key, 0) + 1

    threshold = max(3, int(pages * 0.6))
    return {key for key, count in counts.items() if key and count >= threshold}


def _norm(text: str) -> str:
    return re.sub(r"\d+", "#", text.casefold()).strip()


def _render(items: list[dict]) -> str:
    out: list[str] = []
    for item in items:
        if item["kind"] == "heading":
            out.append("#" * item["level"] + " " + item["text"])
        else:
            out.append(item["text"])
    return "\n\n".join(out).strip()
