"""
Section-aware contextual chunker for high-accuracy RAG.

Instead of blind character splits, this chunker:
1. Detects section headers (numbered, markdown, ALL-CAPS)
2. Keeps each section as a complete unit
3. Prepends parent header chain for context
4. Preserves table data as unified chunks
5. Merges tiny sections, splits oversized ones
"""

import re


# ═══ Header Detection ═══

# Patterns that indicate a section header
HEADER_PATTERNS = [
    # Numbered: "1.", "2.1", "2.1.", "3.2.1"
    re.compile(r"^(\d+\.)+\s*\d*\.?\s+\S"),
    # Markdown: "# Title", "## Subtitle"
    re.compile(r"^#{1,4}\s+\S"),
    # Numbered with text: "1. Company Overview", "2.2 NF-Move Pro"
    re.compile(r"^\d+(\.\d+)*\.?\s+[A-Z]"),
]

# Table row detection (tab-separated or pipe-separated)
TABLE_ROW = re.compile(r"^.+\t.+$|^\|.+\|$")


def is_header(line: str) -> bool:
    """Check if a line is a section header."""
    stripped = line.strip()
    if not stripped:
        return False
    return any(p.match(stripped) for p in HEADER_PATTERNS)


def get_header_level(line: str) -> int:
    """
    Get the nesting depth of a header.
    "1. Title" → 1, "2.1 Subtitle" → 2, "2.1.3 Deep" → 3
    """
    stripped = line.strip()

    # Markdown headers
    md_match = re.match(r"^(#{1,4})\s", stripped)
    if md_match:
        return len(md_match.group(1))

    # Numbered headers: count dots
    num_match = re.match(r"^(\d+(?:\.\d+)*)", stripped)
    if num_match:
        return num_match.group(1).count(".") + 1

    return 1


def extract_header_text(line: str) -> str:
    """Extract clean header text from a header line."""
    stripped = line.strip()
    # Remove markdown #
    stripped = re.sub(r"^#{1,4}\s+", "", stripped)
    # Remove leading numbers like "2.1 " or "2.1. "
    stripped = re.sub(r"^\d+(\.\d+)*\.?\s+", "", stripped)
    return stripped.strip()


# ═══ Section Parsing ═══

def parse_sections(text: str) -> list[dict]:
    """
    Parse text into sections based on headers.

    Returns list of:
    {
        "header": "2.2 NF-Move Pro – Autonomous Mobile Robot (AMR)",
        "header_clean": "NF-Move Pro – Autonomous Mobile Robot (AMR)",
        "level": 2,
        "body": "Max speed: 2.5 m/s\nLoad capacity: 500 kg\n...",
        "line_start": 49,
    }
    """
    lines = text.split("\n")
    sections = []
    current_header = ""
    current_header_clean = ""
    current_level = 0
    current_body_lines = []
    current_line_start = 0

    for i, line in enumerate(lines):
        if is_header(line):
            # Save previous section
            if current_body_lines or current_header:
                body = "\n".join(current_body_lines).strip()
                sections.append({
                    "header": current_header,
                    "header_clean": current_header_clean,
                    "level": current_level,
                    "body": body,
                    "line_start": current_line_start,
                })

            # Start new section
            current_header = line.strip()
            current_header_clean = extract_header_text(line)
            current_level = get_header_level(line)
            current_body_lines = []
            current_line_start = i
        else:
            current_body_lines.append(line)

    # Don't forget last section
    if current_body_lines or current_header:
        body = "\n".join(current_body_lines).strip()
        sections.append({
            "header": current_header,
            "header_clean": current_header_clean,
            "level": current_level,
            "body": body,
            "line_start": current_line_start,
        })

    return sections


# ═══ Context Chain Builder ═══

def build_context_chain(sections: list[dict], index: int) -> str:
    """
    Build parent header chain for a section.

    For section at index with level=2, find the nearest parent with level=1.
    Returns: "Core Products > NF-Move Pro – AMR"
    """
    current = sections[index]
    chain = [current["header_clean"]] if current["header_clean"] else []
    target_level = current["level"] - 1

    # Walk backwards to find parent headers
    for i in range(index - 1, -1, -1):
        if sections[i]["level"] <= target_level and sections[i]["header_clean"]:
            chain.insert(0, sections[i]["header_clean"])
            target_level = sections[i]["level"] - 1
            if target_level < 1:
                break

    return " > ".join(chain) if chain else ""


# ═══ Main Chunker ═══

def chunk_text(
    text: str,
    metadata: dict | None = None,
    max_chunk_size: int = 2000,
    min_chunk_size: int = 150,
    overlap_chars: int = 200,
) -> list[dict]:
    """
    Section-aware contextual chunking.

    1. Parse text into sections by detecting headers
    2. Build context chain (parent headers) for each section
    3. Merge tiny sections with neighbors
    4. Split oversized sections with overlap

    Returns: [{text, chunk_index, metadata: {context, header, ...}}]
    """
    if not text.strip():
        return []

    sections = parse_sections(text)

    if not sections:
        return []

    # Build chunks with context
    raw_chunks = []
    for i, section in enumerate(sections):
        context_chain = build_context_chain(sections, i)

        # Combine context prefix + header + body
        parts = []
        if context_chain:
            parts.append(f"[Context: {context_chain}]")
        if section["header"]:
            parts.append(section["header"])
        if section["body"]:
            parts.append(section["body"])

        chunk_text_content = "\n".join(parts)

        raw_chunks.append({
            "text": chunk_text_content.strip(),
            "header": section["header"],
            "context": context_chain,
            "level": section["level"],
        })

    # Merge tiny sections with next sibling
    merged = _merge_small_chunks(raw_chunks, min_chunk_size)

    # Split oversized chunks
    final_chunks = []
    for chunk in merged:
        if len(chunk["text"]) > max_chunk_size:
            splits = _split_large_chunk(chunk, max_chunk_size, overlap_chars)
            final_chunks.extend(splits)
        else:
            final_chunks.append(chunk)

    # Build output format
    result = []
    for i, chunk in enumerate(final_chunks):
        result.append({
            "text": chunk["text"],
            "chunk_index": i,
            "metadata": {
                **(metadata or {}),
                "chunk_index": i,
                "context": chunk.get("context", ""),
                "header": chunk.get("header", ""),
            }
        })

    return result


def _merge_small_chunks(chunks: list[dict], min_size: int) -> list[dict]:
    """Merge chunks smaller than min_size with the next chunk."""
    if not chunks:
        return []

    merged = []
    i = 0
    while i < len(chunks):
        current = dict(chunks[i])

        # If current chunk is too small and there's a next chunk at same/higher level
        while (
            len(current["text"]) < min_size
            and i + 1 < len(chunks)
        ):
            i += 1
            next_chunk = chunks[i]
            current["text"] = current["text"] + "\n\n" + next_chunk["text"]
            # Update context to include both
            if next_chunk.get("context") and next_chunk["context"] != current.get("context"):
                current["context"] = next_chunk["context"]
            if next_chunk.get("header"):
                current["header"] = current.get("header", "") + " | " + next_chunk["header"]

        merged.append(current)
        i += 1

    return merged


def _split_large_chunk(chunk: dict, max_size: int, overlap: int) -> list[dict]:
    """Split a large chunk by paragraphs with overlap."""
    text = chunk["text"]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    # If can't split by paragraphs, split by lines
    if len(paragraphs) <= 1:
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]

    splits = []
    current_text = ""

    for para in paragraphs:
        if len(current_text) + len(para) + 2 > max_size and current_text:
            splits.append({
                "text": current_text.strip(),
                "context": chunk.get("context", ""),
                "header": chunk.get("header", ""),
                "level": chunk.get("level", 1),
            })
            # Overlap: keep last N chars
            if overlap > 0 and len(current_text) > overlap:
                current_text = current_text[-overlap:] + "\n\n" + para
            else:
                current_text = para
        else:
            current_text = current_text + "\n\n" + para if current_text else para

    # Last piece
    if current_text.strip():
        splits.append({
            "text": current_text.strip(),
            "context": chunk.get("context", ""),
            "header": chunk.get("header", ""),
            "level": chunk.get("level", 1),
        })

    return splits


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 2000,
    chunk_overlap: int = 200,
) -> list[dict]:
    """
    Chunk a list of pages into section-aware pieces.

    For multi-page documents (PDFs), combines all pages first
    then chunks as one unit to avoid splitting sections across pages.
    """
    # Combine all page text
    full_text = "\n\n".join(page["text"] for page in pages if page.get("text"))

    # Combine metadata from first page
    base_metadata = {}
    if pages:
        base_metadata = pages[0].get("metadata", {})

    chunks = chunk_text(
        text=full_text,
        metadata=base_metadata,
        max_chunk_size=chunk_size,
        min_chunk_size=150,
        overlap_chars=chunk_overlap,
    )

    return chunks
