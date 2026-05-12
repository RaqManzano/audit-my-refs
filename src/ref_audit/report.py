from __future__ import annotations

import csv
from pathlib import Path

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
    low_confidence = [row for row in rows if row.confidence == "low"]
    unresolved_rows = [row for row in rows if not row.reference_exists]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        handle.write("# Citation Audit Report\n\n")
        handle.write(f"- Manuscript: `{manuscript_path.resolve()}`\n")
        handle.write(f"- Bibliography: `{bib_path.resolve()}`\n")
        handle.write(f"- Total sentence-citation pairs: {total}\n")
        handle.write(f"- Resolved references: {resolved}\n")
        handle.write(f"- Unresolved references: {unresolved}\n")
        handle.write(f"- Rows with abstract evidence: {abstract_coverage}\n")
        handle.write(f"- Rows with matched local PDFs: {local_pdfs}\n")
        handle.write(f"- Rows flagged for manual review: {manual_review}\n\n")

        handle.write("## Link Semantics\n\n")
        handle.write("- `manuscript_link` points to the source manuscript file and line number.\n")
        handle.write("- `reference_link` prefers a matched local PDF, otherwise it falls back to an online record page.\n")
        handle.write("- `evidence_link` points to the online record used as the evidence source in v1.\n\n")

        handle.write("## Unresolved References\n\n")
        if not unresolved_rows:
            handle.write("None.\n\n")
        else:
            for row in unresolved_rows:
                handle.write(
                    f"- `{row.citation_key}` at {row.manuscript_link}: {row.notes or 'Unresolved reference.'}\n"
                )
            handle.write("\n")

        handle.write("## Low-Confidence or Manual-Review Rows\n\n")
        flagged = [row for row in low_confidence if row.manual_review_needed]
        if not flagged:
            handle.write("None.\n")
        else:
            for row in flagged:
                handle.write(
                    f"- `{row.citation_key}` in `{row.section_heading}` line {row.source_line}: "
                    f"{row.notes or row.support_rationale or 'Manual review required.'}\n"
                )
