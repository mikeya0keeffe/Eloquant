import re
from pathlib import Path

HEADING_PATTERN = re.compile(r"^(#{1,3})\s+(.+)$")
WORD_PATTERN = re.compile(r"\S+")


def word_count(text: str) -> int:
    return len(WORD_PATTERN.findall(text))


def _split_paragraph(paragraph: str, max_words: int) -> list[str]:
    words = paragraph.split()
    if len(words) <= max_words:
        return [paragraph]

    chunks: list[str] = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i : i + max_words]))
    return chunks


def _split_section_by_words(
    heading_line: str,
    section_title: str,
    body_text: str,
    max_words: int,
    min_words: int,
) -> list[dict]:
    body_text = body_text.strip()
    if not body_text:
        return [{"section_title": section_title, "part_index": 0, "text": heading_line}]

    heading_words = max(1, word_count(heading_line))
    max_body_words = max(40, max_words - heading_words)
    min_body_words = max(20, min_words - heading_words)

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body_text) if p.strip()]
    normalized_paragraphs: list[str] = []
    for paragraph in paragraphs:
        normalized_paragraphs.extend(_split_paragraph(paragraph, max_body_words))

    body_chunks: list[str] = []
    current_parts: list[str] = []
    current_words = 0

    for paragraph in normalized_paragraphs:
        p_words = word_count(paragraph)
        would_exceed = current_parts and (current_words + p_words > max_body_words)
        if would_exceed:
            body_chunks.append("\n\n".join(current_parts))
            current_parts = []
            current_words = 0

        current_parts.append(paragraph)
        current_words += p_words

    if current_parts:
        body_chunks.append("\n\n".join(current_parts))

    if len(body_chunks) > 1 and word_count(body_chunks[-1]) < min_body_words:
        body_chunks[-2] = f"{body_chunks[-2]}\n\n{body_chunks[-1]}"
        body_chunks.pop()

    chunks: list[dict] = []
    multi_part = len(body_chunks) > 1
    for part_index, body_chunk in enumerate(body_chunks):
        part_heading = heading_line
        if multi_part and part_index > 0:
            part_heading = f"{heading_line} (part {part_index + 1})"
        chunks.append(
            {
                "section_title": section_title,
                "part_index": part_index,
                "text": f"{part_heading}\n\n{body_chunk}".strip(),
            }
        )
    return chunks


def parse_markdown_chunks_from_text(
    text: str,
    max_words: int = 500,
    min_words: int = 90,
) -> list[dict]:
    lines = text.splitlines()
    sections: list[dict] = []

    current_heading_line: str | None = None
    current_section_title: str | None = None
    current_body_lines: list[str] = []

    def flush_current():
        if not current_heading_line or not current_section_title:
            return
        body_text = "\n".join(current_body_lines).strip()
        sections.extend(
            _split_section_by_words(
                heading_line=current_heading_line,
                section_title=current_section_title,
                body_text=body_text,
                max_words=max_words,
                min_words=min_words,
            )
        )

    for raw_line in lines:
        line = raw_line.rstrip("\n")
        match = HEADING_PATTERN.match(line.strip())
        if match:
            flush_current()
            current_heading_line = line.strip()
            current_section_title = match.group(2).strip()
            current_body_lines = []
            continue

        if current_heading_line is None:
            continue
        current_body_lines.append(line)

    flush_current()
    return sections


def parse_markdown_chunks(
    path: Path,
    max_words: int = 500,
    min_words: int = 90,
) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    return parse_markdown_chunks_from_text(
        text=text,
        max_words=max_words,
        min_words=min_words,
    )
