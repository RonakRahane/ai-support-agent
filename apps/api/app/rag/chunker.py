from app.rag.sections import build_context_chain, parse_sections


def chunk_text(
    text: str,
    metadata: dict | None = None,
    max_chunk_size: int = 2000,
    min_chunk_size: int = 150,
    overlap_chars: int = 200,
) -> list[dict]:
    if not text.strip():
        return []

    sections = parse_sections(text)

    if not sections:
        return []

    raw_chunks = []
    for i, section in enumerate(sections):
        context_chain = build_context_chain(sections, i)

        parts = []
        if context_chain:
            parts.append(f"[Context: {context_chain}]")
        if section["header"]:
            parts.append(section["header"])

        prefix = "\n".join(parts)
        body_offset = len(prefix) + 1 if prefix else 0
        chunk_text_content = f"{prefix}\n{section['body']}" if prefix else section["body"]

        offset_map = []
        if prefix:
            offset_map.append((0, body_offset, section["char_start"]))
        offset_map.append((body_offset, len(chunk_text_content), section["body_start"]))

        raw_chunks.append({
            # rstrip, not strip: trimming the start would move position 0 and break the offset map.
            "text": chunk_text_content.rstrip(),
            "header": section["header"],
            "context": context_chain,
            "level": section["level"],
            "map": offset_map,
            "char_start": section["char_start"],
            "char_end": section["char_end"],
        })

    merged = _merge_small_chunks(raw_chunks, min_chunk_size)

    final_chunks = []
    for chunk in merged:
        if len(chunk["text"]) > max_chunk_size:
            splits = _split_large_chunk(chunk, max_chunk_size, overlap_chars)
            final_chunks.extend(splits)
        else:
            final_chunks.append(chunk)

    result = []
    for i, chunk in enumerate(final_chunks):
        context = chunk.get("context", "")
        result.append({
            "text": chunk["text"],
            "chunk_index": i,
            "char_start": chunk.get("char_start", 0),
            "char_end": chunk.get("char_end", 0),
            "metadata": {
                **(metadata or {}),
                "chunk_index": i,
                "context": context,
                "heading_path": context,
                "header": chunk.get("header", ""),
            }
        })

    return result


def split_text(text: str, max_chunk_size: int, overlap_chars: int = 200) -> list[str]:
    if len(text) <= max_chunk_size:
        return [text]
    whole = {"text": text, "map": [(0, len(text), 0)], "char_start": 0}
    return [piece["text"] for piece in _split_large_chunk(whole, max_chunk_size, overlap_chars)]


def _resolve(chunk: dict, local: int) -> int:
    for local_start, local_end, source in chunk.get("map", []):
        if local_start <= local < local_end:
            return source + (local - local_start)
    return chunk.get("char_start", 0)


def _merge_small_chunks(chunks: list[dict], min_size: int) -> list[dict]:
    if not chunks:
        return []

    merged = []
    i = 0
    while i < len(chunks):
        current = dict(chunks[i])
        current["map"] = list(current.get("map", []))

        while (
            len(current["text"]) < min_size
            and i + 1 < len(chunks)
        ):
            i += 1
            next_chunk = chunks[i]
            shift = len(current["text"]) + 2
            current["text"] = current["text"] + "\n\n" + next_chunk["text"]
            current["map"].extend(
                (ls + shift, le + shift, src) for ls, le, src in next_chunk.get("map", [])
            )
            current["char_end"] = next_chunk.get("char_end", current.get("char_end", 0))
            if next_chunk.get("context") and next_chunk["context"] != current.get("context"):
                current["context"] = next_chunk["context"]
            if next_chunk.get("header"):
                current["header"] = current.get("header", "") + " | " + next_chunk["header"]

        merged.append(current)
        i += 1

    return merged


def _paragraphs_with_positions(text: str) -> list[tuple[str, int]]:
    parts = _scan(text, "\n\n")
    if len(parts) <= 1:
        parts = _scan(text, "\n")
    return parts


def _scan(text: str, separator: str) -> list[tuple[str, int]]:
    out = []
    cursor = 0
    for piece in text.split(separator):
        stripped = piece.strip()
        if stripped:
            out.append((stripped, cursor + piece.index(stripped)))
        cursor += len(piece) + len(separator)
    return out


def _split_large_chunk(chunk: dict, max_size: int, overlap: int) -> list[dict]:
    paragraphs = _paragraphs_with_positions(chunk["text"])

    splits = []
    current_text = ""
    piece_start_local: int | None = None
    piece_end_local = 0

    def emit() -> None:
        splits.append({
            "text": current_text.strip(),
            "context": chunk.get("context", ""),
            "header": chunk.get("header", ""),
            "level": chunk.get("level", 1),
            "char_start": _resolve(chunk, piece_start_local or 0),
            "char_end": _resolve(chunk, max(0, piece_end_local - 1)) + 1,
        })

    for para, local in paragraphs:
        if len(current_text) + len(para) + 2 > max_size and current_text:
            emit()
            if overlap > 0 and len(current_text) > overlap:
                carried = current_text[-overlap:]
                current_text = carried + "\n\n" + para
                # An overlapping piece starts where its carried text starts, so all of it lies in page..page_end.
                piece_start_local = max(0, piece_end_local - len(carried))
            else:
                current_text = para
                piece_start_local = local
        else:
            current_text = current_text + "\n\n" + para if current_text else para
            if piece_start_local is None:
                piece_start_local = local
        piece_end_local = local + len(para)

    if current_text.strip():
        emit()

    return splits


_PER_PAGE_KEYS = frozenset({"page", "status", "table_count", "extraction"})

_PAGE_SEPARATOR = "\n\n"


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 2000,
    chunk_overlap: int = 200,
    source_id: str | None = None,
) -> list[dict]:
    joined_parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    cursor = 0

    for page in pages:
        text = (page.get("text") or "").strip()
        if not text:
            continue
        if joined_parts:
            cursor += len(_PAGE_SEPARATOR)
        joined_parts.append(text)
        spans.append((cursor, cursor + len(text), page.get("page", len(spans) + 1)))
        cursor += len(text)

    if not spans:
        return []

    full_text = _PAGE_SEPARATOR.join(joined_parts)

    base_metadata = {
        key: value
        for key, value in (pages[0].get("metadata") or {}).items()
        if key not in _PER_PAGE_KEYS
    }

    chunks = chunk_text(
        text=full_text,
        metadata=base_metadata,
        max_chunk_size=chunk_size,
        min_chunk_size=150,
        overlap_chars=chunk_overlap,
    )

    for chunk in chunks:
        first = page_at(spans, chunk.get("char_start", 0))
        last = page_at(spans, max(chunk.get("char_start", 0), chunk.get("char_end", 1) - 1))
        chunk["metadata"]["page"] = first
        chunk["metadata"]["page_end"] = last
        if source_id is not None:
            chunk["metadata"]["source_id"] = source_id

    return chunks


def page_at(spans: list[tuple[int, int, int]], offset: int) -> int:
    page = spans[0][2]
    for start, end, number in spans:
        if offset < start:
            return page
        page = number
        if offset < end:
            return number
    return page
