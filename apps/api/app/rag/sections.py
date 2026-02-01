import re

_MARKDOWN_HEADER = re.compile(r"^#{1,4}\s+\S")
_NUMBERED_HEADER = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")
_NUMBER_PREFIX = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
# A numbered line reads as a heading ("12. IDENTITY AND ACCESS"), not as a step ("4. Pick a region. New ...").
MAX_NUMBERED_HEADER_CHARS = 80
_SENTENCE_PUNCTUATION = re.compile(r"[.!?;:,](?:\s|$)")


def is_header(line: str, *, numbered: bool = True) -> bool:
    """A markdown heading always; a numbered line only where numbered headings are allowed and it reads as one."""
    stripped = line.strip()
    if not stripped:
        return False
    if _MARKDOWN_HEADER.match(stripped):
        return True
    if not numbered or not _NUMBERED_HEADER.match(stripped):
        return False
    title = _NUMBER_PREFIX.sub("", stripped)
    return len(title) <= MAX_NUMBERED_HEADER_CHARS and not _SENTENCE_PUNCTUATION.search(title)


def get_header_level(line: str) -> int:
    stripped = line.strip()

    md_match = re.match(r"^(#{1,4})\s", stripped)
    if md_match:
        return len(md_match.group(1))

    num_match = re.match(r"^(\d+(?:\.\d+)*)", stripped)
    if num_match:
        return num_match.group(1).count(".") + 1

    return 1


def extract_header_text(line: str) -> str:
    stripped = line.strip()
    stripped = re.sub(r"^#{1,4}\s+", "", stripped)
    stripped = re.sub(r"^\d+(\.\d+)*\.?\s+", "", stripped)
    return stripped.strip()


def parse_sections(text: str) -> list[dict]:
    lines = text.split("\n")
    # A document with markdown headings numbers its steps, not its sections.
    numbered = not any(_MARKDOWN_HEADER.match(line.strip()) for line in lines)

    offsets = []
    cursor = 0
    for line in lines:
        offsets.append(cursor)
        cursor += len(line) + 1

    sections = []
    current_header = ""
    current_header_clean = ""
    current_level = 0
    current_body_lines: list[str] = []
    current_body_first = 0
    current_line_start = 0
    current_char_start = 0

    def flush() -> None:
        raw_body = "\n".join(current_body_lines)
        body = raw_body.strip()
        lead = len(raw_body) - len(raw_body.lstrip())
        body_start = current_body_first + lead
        sections.append({
            "header": current_header,
            "header_clean": current_header_clean,
            "level": current_level,
            "body": body,
            "line_start": current_line_start,
            "char_start": current_char_start,
            "body_start": body_start,
            "char_end": body_start + len(body),
        })

    for i, line in enumerate(lines):
        if is_header(line, numbered=numbered):
            if current_body_lines or current_header:
                flush()

            current_header = line.strip()
            current_header_clean = extract_header_text(line)
            current_level = get_header_level(line)
            current_body_lines = []
            current_body_first = offsets[i] + len(line) + 1
            current_line_start = i
            current_char_start = offsets[i]
        else:
            if not current_body_lines:
                current_body_first = offsets[i]
                if not current_header:
                    current_char_start = offsets[i]
            current_body_lines.append(line)

    if current_body_lines or current_header:
        flush()

    return sections


def build_context_chain(sections: list[dict], index: int) -> str:
    current = sections[index]
    chain = [current["header_clean"]] if current["header_clean"] else []
    target_level = current["level"] - 1

    for i in range(index - 1, -1, -1):
        if sections[i]["level"] <= target_level and sections[i]["header_clean"]:
            chain.insert(0, sections[i]["header_clean"])
            target_level = sections[i]["level"] - 1
            if target_level < 1:
                break

    return " > ".join(chain) if chain else ""
