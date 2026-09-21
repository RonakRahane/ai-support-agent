from __future__ import annotations

import asyncio
import re
import zlib

from fastapi import HTTPException, UploadFile

from app.rag import pdf_thread


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
READ_CHUNK_BYTES = 1024 * 1024

MAX_TEXT_CHARS = 500_000


MAX_PDF_PAGES = 1500

MAX_PDF_EXPANSION_RATIO = 200
MAX_PDF_DECOMPRESSED_BYTES = 300 * 1024 * 1024
MIN_PDF_DECOMPRESSION_BUDGET = 50 * 1024 * 1024

TEXT_SNIFF_BYTES = 8192

_INFLATE_CHUNK = 256 * 1024

_BINARY_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"PK\x03\x04", "a ZIP archive (or .docx/.xlsx/.pptx)"),
    (b"PK\x05\x06", "an empty ZIP archive"),
    (b"PK\x07\x08", "a spanned ZIP archive"),
    (b"MZ", "a Windows executable"),
    (b"\x7fELF", "a Linux executable"),
    (b"\xca\xfe\xba\xbe", "a Java class or Mach-O binary"),
    (b"\xcf\xfa\xed\xfe", "a macOS executable"),
    (b"\xfe\xed\xfa\xce", "a macOS executable"),
    (b"\x1f\x8b", "a gzip archive"),
    (b"BZh", "a bzip2 archive"),
    (b"\xfd7zXZ", "an xz archive"),
    (b"7z\xbc\xaf\x27\x1c", "a 7-Zip archive"),
    (b"Rar!", "a RAR archive"),
    (b"\x89PNG", "a PNG image"),
    (b"\xff\xd8\xff", "a JPEG image"),
    (b"GIF8", "a GIF image"),
    (b"%PDF-", "a PDF"),
    (b"\xd0\xcf\x11\xe0", "a legacy Office document"),
    (b"{\\rtf", "an RTF document"),
    (b"SQLite format 3\x00", "a SQLite database"),
)

_PAGE_OBJECT = re.compile(rb"/Type\s*/Page(?![a-zA-Z])")


async def read_within_limit(file: UploadFile) -> bytes:
    buffer = bytearray()

    while True:
        chunk = await file.read(READ_CHUNK_BYTES)
        if not chunk:
            break

        buffer.extend(chunk)
        if len(buffer) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)}MB upload limit.",
            )

    if not buffer:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    return bytes(buffer)


async def validate_upload_content(file_ext: str, data: bytes) -> None:
    """PyMuPDF work goes to pdf_thread, never to_thread: two threads inside MuPDF can crash the process."""
    if file_ext == ".pdf":
        _reject_unless_pdf(data)
        inflated = await asyncio.to_thread(
            _inflated_size, data, _decompression_budget(data)
        )
        await pdf_thread.run(_reject_oversized_pdf, data, inflated=inflated)
        return

    _reject_unless_text(data, file_ext)


def _reject_unless_pdf(data: bytes) -> None:
    leading = _describe_bytes(data)
    if leading is not None and not data.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail=(
                f"That file is named .pdf but its contents are {leading}. "
                "Upload the original PDF."
            ),
        )

    if b"%PDF-" in data[:1024]:
        return

    raise HTTPException(
        status_code=400,
        detail=(
            f"That file is named .pdf but its contents are "
            f"{_describe_bytes(data)}. Upload the original PDF."
        ),
    )


def _reject_unless_text(data: bytes, file_ext: str = ".txt") -> None:
    sample = data[:TEXT_SNIFF_BYTES]

    described = _describe_bytes(data, text_safe_only=True)
    if described is not None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"That file is named {file_ext} but its contents are {described}. "
                "Upload a plain-text file."
            ),
        )

    if b"\x00" in sample:
        raise HTTPException(
            status_code=400,
            detail=f"That file is named {file_ext} but contains binary data.",
        )

    stripped = sample.lstrip(b"\xef\xbb\xbf")
    try:
        stripped.decode("utf-8")
    except UnicodeDecodeError as exc:
        if exc.start < len(stripped) - 4:
            raise HTTPException(
                status_code=400,
                detail="That file is not valid UTF-8 text. Save it as UTF-8 and retry.",
            ) from exc


def _describe_bytes(data: bytes, *, text_safe_only: bool = False) -> str | None:
    for signature, description in _BINARY_SIGNATURES:
        if text_safe_only and signature.isascii() and signature != b"%PDF-":
            if all(0x20 <= byte < 0x7F for byte in signature):
                continue
        if data.startswith(signature):
            return description
    return None


def _decompression_budget(data: bytes) -> int:
    return min(
        MAX_PDF_DECOMPRESSED_BYTES,
        max(len(data) * MAX_PDF_EXPANSION_RATIO, MIN_PDF_DECOMPRESSION_BUDGET),
    )


def _reject_oversized_pdf(data: bytes, *, inflated: int | None = None) -> None:
    """Checks the inflation budget first, because opening a PDF parses its streams and would inflate a bomb."""
    budget = _decompression_budget(data)
    if inflated is None:
        inflated = _inflated_size(data, budget)
    if inflated > budget:
        raise HTTPException(
            status_code=413,
            detail=(
                "That PDF expands to far more data than its size suggests and "
                "was not accepted. Re-export it from the original document."
            ),
        )

    pages = _pdf_page_count(data)
    if pages > MAX_PDF_PAGES:
        raise HTTPException(
            status_code=413,
            detail=(
                f"That PDF has {pages} pages, over the {MAX_PDF_PAGES}-page "
                "limit. Split it and upload the parts."
            ),
        )


def _pdf_page_count(data: bytes) -> int:
    """The larger of PyMuPDF's count and a raw scan, so an unparseable file is not unlimited."""
    scanned = len(_PAGE_OBJECT.findall(data))

    try:
        return max(pdf_thread.call(_pymupdf_page_count, data), scanned)
    except Exception:
        return scanned


def _pymupdf_page_count(data: bytes) -> int:
    import fitz

    with fitz.open(stream=data, filetype="pdf") as doc:
        return doc.page_count


def _inflated_size(data: bytes, budget: int) -> int:
    total = 0
    position = 0

    while total <= budget:
        start = data.find(b"stream", position)
        if start == -1:
            break

        cursor = start + len(b"stream")
        if data[cursor:cursor + 2] == b"\r\n":
            cursor += 2
        elif data[cursor:cursor + 1] in (b"\n", b"\r"):
            cursor += 1

        end = data.find(b"endstream", cursor)
        if end == -1:
            end = len(data)
        position = end + len(b"endstream")

        total += _inflated_stream_size(data[cursor:end], budget - total)

    return total


def _inflated_stream_size(raw: bytes, budget: int) -> int:
    decompressor = zlib.decompressobj()
    pending = raw
    total = 0

    try:
        while True:
            out = decompressor.decompress(pending, _INFLATE_CHUNK)
            total += len(out)
            if total > budget:
                return total
            if decompressor.eof:
                break
            pending = decompressor.unconsumed_tail
            if not pending and not out:
                break
    except zlib.error:
        return len(raw)

    return total
