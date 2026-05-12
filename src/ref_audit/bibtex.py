from __future__ import annotations

import re
from pathlib import Path

from ref_audit.models import BibEntry


def parse_bibtex_file(path: Path) -> dict[str, BibEntry]:
    text = path.read_text(encoding="utf-8")
    entries: dict[str, BibEntry] = {}
    for raw_entry in _split_entries(text):
        parsed = _parse_entry(raw_entry)
        if parsed is not None:
            entries[parsed.citation_key] = parsed
    return entries


def format_bib_reference(entry: BibEntry) -> str:
    author = entry.get("author", "Unknown author")
    year = entry.get("year", "n.d.")
    title = entry.get("title", "Untitled")
    journal = entry.get("journal") or entry.get("booktitle")
    parts = [author, f"({year})", title]
    if journal:
        parts.append(journal)
    return ". ".join(part.strip().rstrip(".") for part in parts if part).strip()


def _split_entries(text: str) -> list[str]:
    entries: list[str] = []
    index = 0
    while True:
        start = text.find("@", index)
        if start == -1:
            break
        brace_open = text.find("{", start)
        if brace_open == -1:
            break
        depth = 1
        cursor = brace_open + 1
        while cursor < len(text) and depth > 0:
            char = text[cursor]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            cursor += 1
        if depth == 0:
            entries.append(text[start:cursor])
        index = cursor
    return entries


def _parse_entry(raw_entry: str) -> BibEntry | None:
    match = re.match(r"@(?P<entry_type>[A-Za-z]+)\s*\{\s*(?P<key>[^,]+)\s*,", raw_entry, re.DOTALL)
    if not match:
        return None

    entry_type = match.group("entry_type").lower()
    citation_key = match.group("key").strip()
    body = raw_entry[match.end() :].rstrip().rstrip("}")
    fields = _parse_fields(body)
    return BibEntry(
        entry_type=entry_type,
        citation_key=citation_key,
        fields=fields,
        raw_text=raw_entry.strip(),
    )


def _parse_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    index = 0
    while index < len(body):
        while index < len(body) and body[index] in " \t\r\n,":
            index += 1
        if index >= len(body):
            break

        key_start = index
        while index < len(body) and re.match(r"[A-Za-z0-9_-]", body[index]):
            index += 1
        key = body[key_start:index].lower()

        while index < len(body) and body[index] in " \t\r\n":
            index += 1
        if index >= len(body) or body[index] != "=":
            break
        index += 1
        while index < len(body) and body[index] in " \t\r\n":
            index += 1
        if index >= len(body):
            break

        value, index = _parse_value(body, index)
        fields[key] = _clean_value(value)
    return fields


def _parse_value(body: str, index: int) -> tuple[str, int]:
    if body[index] == "{":
        depth = 1
        cursor = index + 1
        while cursor < len(body) and depth > 0:
            char = body[cursor]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            cursor += 1
        return body[index:cursor], cursor

    if body[index] == '"':
        cursor = index + 1
        escaped = False
        while cursor < len(body):
            char = body[cursor]
            if char == '"' and not escaped:
                cursor += 1
                break
            escaped = char == "\\" and not escaped
            if char != "\\":
                escaped = False
            cursor += 1
        return body[index:cursor], cursor

    cursor = index
    while cursor < len(body) and body[cursor] not in ",\n":
        cursor += 1
    return body[index:cursor], cursor


def _clean_value(value: str) -> str:
    cleaned = value.strip().strip(",").strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        cleaned = cleaned[1:-1]
    elif cleaned.startswith('"') and cleaned.endswith('"'):
        cleaned = cleaned[1:-1]
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()
