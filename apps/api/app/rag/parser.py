"""PDF and text parsing utilities."""

import io
import fitz  # PyMuPDF


def parse_pdf(file_bytes: bytes, filename: str) -> list[dict]:
    """
    Extract text from a PDF file, page by page.

    Returns a list of dicts: [{page: int, text: str, metadata: {filename, page}}]
    """
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text").strip()

        if text:  # Skip blank pages
            pages.append(
                {
                    "page": page_num + 1,
                    "text": text,
                    "metadata": {
                        "filename": filename,
                        "page": page_num + 1,
                        "total_pages": len(doc),
                    },
                }
            )

    doc.close()
    return pages


def parse_text(text: str, title: str = "Pasted Text") -> list[dict]:
    """
    Wrap raw text input into the same format as PDF parsing.

    Returns a list with a single dict.
    """
    if not text.strip():
        return []

    return [
        {
            "page": 1,
            "text": text.strip(),
            "metadata": {"source": "text_input", "title": title},
        }
    ]
