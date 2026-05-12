from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ref_audit.models import CitationMention

HEADING_RE = re.compile(r"^\s*#{1,6}\s+(?P<heading>.+?)\s*$")
CITATION_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9:._/-]+)")


@dataclass(slots=True)
class _VisibleLine:
    line_number: int
    text: str
    heading: str


def parse_manuscript(path: Path) -> list[CitationMention]:
    lines = path.read_text(encoding="utf-8").splitlines()
    visible_lines = _visible_lines(lines)
    return _extract_mentions(path, visible_lines)


def _visible_lines(lines: list[str]) -> list[_VisibleLine]:
    visible: list[_VisibleLine] = []
    current_heading = "Front Matter"
    in_front_matter = bool(lines and lines[0].strip() == "---")
    in_code_block = False
    front_matter_closed = not in_front_matter

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if in_front_matter and not front_matter_closed:
            if line_number != 1 and stripped == "---":
                front_matter_closed = True
            continue

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        heading_match = HEADING_RE.match(line)
        if heading_match:
            current_heading = heading_match.group("heading").strip()
            continue

        visible.append(_VisibleLine(line_number=line_number, text=line, heading=current_heading))
    return visible


def _extract_mentions(path: Path, visible_lines: list[_VisibleLine]) -> list[CitationMention]:
    mentions: list[CitationMention] = []
    sentence_counter = 0
    paragraph: list[_VisibleLine] = []

    def flush_paragraph() -> None:
        nonlocal sentence_counter
        if not paragraph:
            return
        paragraph_text, line_offsets = _join_paragraph(paragraph)
        cursor = 0
        for sentence in _split_sentences(paragraph_text):
            if not sentence:
                continue
            start = paragraph_text.find(sentence, cursor)
            cursor = start + len(sentence)
            line_number = _line_for_offset(start, line_offsets)
            heading = paragraph[0].heading
            sentence_counter += 1
            sentence_id = f"s{sentence_counter:04d}"
            seen_keys: set[str] = set()
            for match in CITATION_RE.finditer(sentence):
                citation_key = match.group(1).rstrip(".,;:")
                if citation_key in seen_keys:
                    continue
                seen_keys.add(citation_key)
                mentions.append(
                    CitationMention(
                        sentence_id=sentence_id,
                        sentence_text=sentence.strip(),
                        citation_key=citation_key,
                        manuscript_path=path,
                        section_heading=heading,
                        source_line=line_number,
                    )
                )
        paragraph.clear()

    for visible_line in visible_lines:
        if not visible_line.text.strip():
            flush_paragraph()
            continue
        paragraph.append(visible_line)
    flush_paragraph()
    return mentions


def _join_paragraph(paragraph: list[_VisibleLine]) -> tuple[str, list[tuple[int, int]]]:
    chunks: list[str] = []
    line_offsets: list[tuple[int, int]] = []
    cursor = 0
    for visible_line in paragraph:
        text = visible_line.text.strip()
        if not text:
            continue
        if chunks:
            cursor += 1
        line_offsets.append((cursor, visible_line.line_number))
        chunks.append(text)
        cursor += len(text)
    return " ".join(chunks), line_offsets


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def _line_for_offset(offset: int, line_offsets: list[tuple[int, int]]) -> int:
    current_line = line_offsets[0][1]
    for line_offset, line_number in line_offsets:
        if line_offset > offset:
            break
        current_line = line_number
    return current_line
