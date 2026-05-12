from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlparse

from ref_audit.models import AuditRow

RESULT_COLUMNS = [
    "sentence_id",
    "sentence_text",
    "citation_key",
    "section_heading",
    "source_line",
    "manuscript_link",
    "bib_reference_text",
    "reference_exists",
    "metadata_match",
    "resolved_title",
    "resolved_authors",
    "resolved_year",
    "doi",
    "pmid",
    "abstract_available",
    "local_pdf_available",
    "reference_link",
    "support_rationale",
    "evidence_snippet",
    "evidence_link",
    "confidence",
    "manual_review_needed",
    "notes",
]


def write_results_csv(rows: list[AuditRow], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_csv_row())


def write_report(
    rows: list[AuditRow],
    manuscript_path: Path,
    bib_path: Path,
    output_path: Path,
) -> None:
    total = len(rows)
    resolved = sum(row.reference_exists for row in rows)
    unresolved = total - resolved
    abstract_coverage = sum(row.abstract_available for row in rows)
    local_pdfs = sum(row.local_pdf_available for row in rows)
    manual_review = sum(row.manual_review_needed for row in rows)
    unresolved_rows = [row for row in rows if not row.reference_exists]
    medium_confidence = sum(row.confidence == "medium" for row in rows)
    high_confidence = sum(row.confidence == "high" for row in rows)
    low_confidence_count = sum(row.confidence == "low" for row in rows)
    not_assessed_count = sum(row.confidence == "not_assessed" for row in rows)
    verified = sum(row.reference_exists and row.metadata_match for row in rows)
    resolved_needs_check = sum(row.reference_exists and not row.metadata_match for row in rows)
    evidence_missing = sum(row.reference_exists and not row.abstract_available for row in rows)
    rationale_missing = sum(
        row.reference_exists and row.abstract_available and not row.support_rationale for row in rows
    )
    status_icon = "⚠️" if manual_review else "✅"
    status_text = (
        f"{status_icon} {manual_review} row(s) need manual review."
        if manual_review
        else "✅ No rows were flagged for manual review."
    )
    charts_dir = output_path.parent / "charts"
    _write_bar_chart(
        charts_dir / "overview.svg",
        "Audit Overview",
        [
            ("Verified", verified, "#2f855a"),
            ("Unresolved", unresolved, "#c53030"),
            ("Abstracts", abstract_coverage, "#2b6cb0"),
            ("Manual review", manual_review, "#d69e2e"),
        ],
    )
    _write_bar_chart(
        charts_dir / "confidence.svg",
        "Confidence Profile",
        [
            ("High", high_confidence, "#2f855a"),
            ("Medium", medium_confidence, "#d69e2e"),
            ("Low", low_confidence_count, "#c53030"),
            ("Not assessed", not_assessed_count, "#718096"),
        ],
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        handle.write("# audit-my-refs Report\n\n")
        handle.write(f"> {status_text}\n\n")

        handle.write("## Inputs\n\n")
        handle.write("| Item | Value |\n")
        handle.write("| --- | --- |\n")
        handle.write(
            f"| Manuscript | {_markdown_file_link(manuscript_path.resolve(), 'source manuscript')} |\n"
        )
        handle.write(
            f"| Bibliography | {_markdown_file_link(bib_path.resolve(), 'bibliography file')} |\n"
        )
        handle.write(f"| Sentence-citation pairs | {total} |\n\n")

        handle.write("## Snapshot\n\n")
        handle.write("| Metric | Count | Share | Plot |\n")
        handle.write("| --- | ---: | ---: | --- |\n")
        for label, count, icon in [
            ("Verified references", verified, "✅"),
            ("Resolved but metadata needs review", resolved_needs_check, "🟠"),
            ("Unresolved references", unresolved, "❌"),
            ("Abstract evidence available", abstract_coverage, "📄"),
            ("Resolved with no abstract evidence", evidence_missing, "🧪"),
            ("Resolved with no rationale text", rationale_missing, "🤖"),
            ("Local PDFs matched", local_pdfs, "📎"),
            ("Manual review needed", manual_review, "👀"),
        ]:
            handle.write(
                f"| {icon} {label} | {count} | {_percent(count, total)} | {_mini_bar(count, total)} |\n"
            )
        handle.write("\n")
        handle.write("![Audit overview](charts/overview.svg)\n\n")

        handle.write("## Confidence Profile\n\n")
        handle.write("| Level | Count | Share | Plot |\n")
        handle.write("| --- | ---: | ---: | --- |\n")
        for label, count, icon in [
            ("High", high_confidence, "🟢"),
            ("Medium", medium_confidence, "🟡"),
            ("Low", low_confidence_count, "🔴"),
            ("Not assessed", not_assessed_count, "⚪"),
        ]:
            handle.write(
                f"| {icon} {label} | {count} | {_percent(count, total)} | {_mini_bar(count, total)} |\n"
            )
        handle.write("\n")
        handle.write("![Confidence profile](charts/confidence.svg)\n\n")

        handle.write("## Link Semantics\n\n")
        handle.write("- `manuscript_link` points to the source manuscript file and line number.\n")
        handle.write("- `reference_link` prefers a matched local PDF, otherwise it falls back to an online record page.\n")
        handle.write("- `evidence_link` points to the online record used as the evidence source in v1.\n\n")

        handle.write("## Interpretation Notes\n\n")
        handle.write("- `Unresolved` means the tool could not confidently map the citation to a real reference.\n")
        handle.write("- `Manual review needed` is broader: it also includes resolved citations with weak or missing evidence.\n")
        handle.write("- `Not assessed` means rationale generation was intentionally skipped or could not be attempted.\n")
        handle.write("- If a fully online run shows mostly unresolved citations, common causes are API/network problems or genuinely ambiguous metadata.\n\n")

        handle.write("## Unresolved References\n\n")
        if not unresolved_rows:
            handle.write("✅ None.\n\n")
        else:
            handle.write("| Citation | Location | Issue |\n")
            handle.write("| --- | --- | --- |\n")
            for row in unresolved_rows:
                handle.write(
                    f"| `{row.citation_key}` | {_location_link(row)} | {row.notes or 'Unresolved reference.'} |\n"
                )
            handle.write("\n")

        handle.write("## Attention Needed\n\n")
        flagged = [row for row in rows if row.manual_review_needed]
        if not flagged:
            handle.write("✅ None.\n")
        else:
            handle.write("| Citation | Location | Confidence | Evidence | Note |\n")
            handle.write("| --- | --- | --- | --- | --- |\n")
            for row in flagged:
                handle.write(
                    f"| `{row.citation_key}` | {_location_link(row)} | {row.confidence} | "
                    f"{_external_or_file_link(row.evidence_link, 'evidence')} | "
                    f"{row.notes or row.support_rationale or 'Manual review required.'} |\n"
                )
            handle.write("\n")

        handle.write("## Citation Details\n\n")
        handle.write("| Citation | Location | Status | Rationale |\n")
        handle.write("| --- | --- | --- | --- |\n")
        for row in rows:
            if row.reference_exists and row.metadata_match and row.confidence == "not_assessed":
                status = "⚪ rationale skipped"
            elif row.reference_exists and row.metadata_match and not row.manual_review_needed:
                status = "✅ verified"
            elif row.reference_exists and row.metadata_match:
                status = "🟡 evidence review"
            elif row.reference_exists:
                status = "🟠 metadata review"
            else:
                status = "❌ unresolved"
            rationale = row.support_rationale or row.notes or "No rationale available."
            handle.write(
                f"| `{row.citation_key}` | {_location_link(row)} | {status} | {rationale} |\n"
            )


def _percent(count: int, total: int) -> str:
    if total == 0:
        return "0%"
    return f"{round((count / total) * 100)}%"


def _mini_bar(count: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "░" * width
    filled = round((count / total) * width)
    filled = min(width, max(0, filled))
    return ("█" * filled) + ("░" * (width - filled))


def _location_link(row: AuditRow) -> str:
    target = _file_uri(Path(row.manuscript_link.split(":", 1)[0]))
    label = f"{row.section_heading} L{row.source_line}"
    return f"[{label}]({target})"


def _markdown_file_link(path: Path, label: str) -> str:
    return f"[{label}]({_file_uri(path)})"


def _external_or_file_link(target: str, label: str) -> str:
    if not target:
        return "n/a"
    parsed = urlparse(target)
    if parsed.scheme in {"http", "https"}:
        return f"[{label}]({target})"
    return f"[{label}]({_file_uri(Path(target))})"


def _file_uri(path: Path) -> str:
    return path.resolve().as_uri()


def _write_bar_chart(path: Path, title: str, series: list[tuple[str, int, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    max_value = max((value for _, value, _ in series), default=1)
    bar_left = 140
    bar_width = 280
    row_height = 34
    top = 46
    height = top + (len(series) * row_height) + 24
    width = 460

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<style>",
        'text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #1a202c; }',
        ".title { font-size: 18px; font-weight: 700; }",
        ".label { font-size: 13px; }",
        ".value { font-size: 12px; fill: #4a5568; }",
        "</style>",
        '<rect width="100%" height="100%" fill="#ffffff" rx="12" ry="12"/>',
        f'<text x="20" y="28" class="title">{_escape_svg(title)}</text>',
    ]

    for index, (label, value, color) in enumerate(series):
        y = top + (index * row_height)
        scaled_width = 0 if max_value == 0 else round((value / max_value) * bar_width)
        parts.extend(
            [
                f'<text x="20" y="{y + 16}" class="label">{_escape_svg(label)}</text>',
                f'<rect x="{bar_left}" y="{y}" width="{bar_width}" height="16" fill="#edf2f7" rx="8" ry="8"/>',
                f'<rect x="{bar_left}" y="{y}" width="{scaled_width}" height="16" fill="{color}" rx="8" ry="8"/>',
                f'<text x="{bar_left + bar_width + 12}" y="{y + 13}" class="value">{value}</text>',
            ]
        )

    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def _escape_svg(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )
