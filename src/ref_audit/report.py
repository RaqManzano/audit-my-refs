from __future__ import annotations

import csv
import json
import shutil
import subprocess
from datetime import datetime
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
    "legitimacy_status",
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
    "rationale_fit",
    "notes",
]

LEGITIMACY_META = {
    "legitimate": {"label": "Legitimate", "color": "#31b44b"},
    "metadata_review": {"label": "Metadata review", "color": "#f59e0b"},
    "unresolved": {"label": "Unresolved", "color": "#ef4444"},
}

RATIONALE_FIT_META = {
    "strong_fit": {"label": "Strong fit", "color": "#31b44b"},
    "partial_fit": {"label": "Partial fit", "color": "#facc15"},
    "weak_fit": {"label": "Weak fit", "color": "#ef4444"},
    "not_assessed": {"label": "Not assessed", "color": "#c9ced6"},
}

CONFIDENCE_META = {
    "high": {"label": "High", "color": "#31b44b"},
    "medium": {"label": "Medium", "color": "#facc15"},
    "low": {"label": "Low", "color": "#ef4444"},
    "not_assessed": {"label": "Not assessed", "color": "#c9ced6"},
}


def write_results_csv(rows: list[AuditRow], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_csv_row())


def classify_row_status(row: AuditRow) -> str:
    return row.dashboard_status


def write_report(
    rows: list[AuditRow],
    manuscript_path: Path,
    bib_path: Path,
    output_path: Path,
    *,
    template_path: Path | None = None,
    rationale_evaluation_active: bool,
    model_provider: str,
    model_name: str,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_data_path = output_path.parent / "report_data.json"
    report_data = build_report_data(
        rows,
        manuscript_path=manuscript_path.resolve(),
        bib_path=bib_path.resolve(),
        rationale_evaluation_active=rationale_evaluation_active,
        model_provider=model_provider,
        model_name=model_name,
    )
    report_data_path.write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    template_source = _resolve_template_path(template_path)
    _copy_template_assets(template_source.parent, output_path.parent)
    rendered_template = _prepare_template_source(
        template_source.read_text(encoding="utf-8"),
        report_data_path=report_data_path,
    )
    output_path.write_text(rendered_template, encoding="utf-8")

    legacy_md = output_path.with_suffix(".md")
    if legacy_md.exists():
        legacy_md.unlink()

    _render_quarto_template(
        template_source=output_path,
        output_dir=output_path.parent,
        output_html_name=output_path.with_suffix(".html").name,
        report_data_path=report_data_path,
    )


def build_report_data(
    rows: list[AuditRow],
    *,
    manuscript_path: Path,
    bib_path: Path,
    rationale_evaluation_active: bool,
    model_provider: str,
    model_name: str,
) -> dict[str, object]:
    total = len(rows)
    legitimacy_counts = _count_by(rows, "legitimacy_status", LEGITIMACY_META)
    fit_counts = _count_by(rows, "rationale_fit", RATIONALE_FIT_META)
    confidence_counts = _count_by(rows, "confidence", CONFIDENCE_META)
    local_pdfs = sum(row.local_pdf_available for row in rows)
    needs_review = sum(row.manual_review_needed for row in rows)

    model_summary = _model_summary(
        rationale_evaluation_active=rationale_evaluation_active,
        model_provider=model_provider,
        model_name=model_name,
    )

    summary = {
        "total_citations": total,
        "with_local_pdf": _metric(local_pdfs, total),
        "needs_review": _metric(needs_review, total),
        "manual_review_required": _metric(needs_review, total),
        "avg_confidence": _average_confidence(rows),
        "rationale_evaluation_active": rationale_evaluation_active,
        "legitimacy": _decorate_counts(legitimacy_counts, LEGITIMACY_META, total),
        "rationale_fit": {
            "active": rationale_evaluation_active,
            **_decorate_counts(fit_counts, RATIONALE_FIT_META, total),
        },
        "confidence": _decorate_counts(confidence_counts, CONFIDENCE_META, total),
    }

    return {
        "tool_name": "audit-my-refs",
        "report_title": "Citation Quality Report",
        "document_name": manuscript_path.name,
        "analyzed_on": _format_date(datetime.now()),
        "rationale_model": model_summary,
        "manuscript": {
            "name": manuscript_path.name,
            "path": str(manuscript_path),
            "uri": manuscript_path.as_uri(),
        },
        "bibliography": {
            "name": bib_path.name,
            "path": str(bib_path),
            "uri": bib_path.as_uri(),
        },
        "summary": summary,
        "rows": [_serialize_row(row) for row in rows],
        "how_to_read": [
            {
                "title": "Legitimacy",
                "description": "Did we find a real, identifiable source for the citation?",
                "tone": "legitimacy",
            },
            {
                "title": "Rationale Fit",
                "description": "Does the source content support the stated claim?",
                "tone": "fit",
            },
            {
                "title": "Confidence",
                "description": "How strong is the alignment between the source and the claim?",
                "tone": "confidence",
            },
            {
                "title": "Needs Review",
                "description": "Citations that may require manual verification or a closer read.",
                "tone": "review",
            },
        ],
    }


def _resolve_template_path(template_path: Path | None) -> Path:
    if template_path is not None:
        return template_path.expanduser().resolve()
    return (Path(__file__).resolve().parent / "templates" / "default_report.qmd").resolve()


def _prepare_template_source(template_text: str, *, report_data_path: Path) -> str:
    return template_text.replace("__REPORT_DATA_PATH__", str(report_data_path.resolve()))


def _copy_template_assets(template_dir: Path, output_dir: Path) -> None:
    for pattern in ("*.css", "*.js", "*.html", "*.svg"):
        for asset in template_dir.glob(pattern):
            shutil.copy2(asset, output_dir / asset.name)


def _render_quarto_template(
    *,
    template_source: Path,
    output_dir: Path,
    output_html_name: str,
    report_data_path: Path,
) -> None:
    if shutil.which("quarto") is None:
        raise RuntimeError("Quarto CLI is required to render report.html from report.qmd.")

    command = [
        "quarto",
        "render",
        str(template_source),
        "--to",
        "html",
        "--output",
        output_html_name,
        "--output-dir",
        str(output_dir),
    ]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        error_text = (result.stderr or result.stdout or "Unknown Quarto render failure.").strip()
        raise RuntimeError(f"Failed to render Quarto dashboard: {error_text}")


def _count_by(rows: list[AuditRow], field_name: str, meta: dict[str, dict[str, str]]) -> dict[str, int]:
    counts = {key: 0 for key in meta}
    for row in rows:
        value = getattr(row, field_name)
        counts[value] = counts.get(value, 0) + 1
    return counts


def _decorate_counts(
    counts: dict[str, int],
    meta: dict[str, dict[str, str]],
    total: int,
) -> dict[str, dict[str, object]]:
    decorated: dict[str, dict[str, object]] = {}
    for key, item in meta.items():
        count = counts.get(key, 0)
        decorated[key] = {
            "count": count,
            "share": _share(count, total),
            "label": item["label"],
            "color": item["color"],
        }
    return decorated


def _metric(count: int, total: int) -> dict[str, object]:
    return {"count": count, "share": _share(count, total)}


def _model_summary(*, rationale_evaluation_active: bool, model_provider: str, model_name: str) -> dict[str, str]:
    if not rationale_evaluation_active:
        return {"provider": "none", "name": "none", "label": "none"}

    provider = model_provider.strip().lower() or "unknown"
    name = model_name.strip() or "unknown"
    return {
        "provider": provider,
        "name": name,
        "label": f"{name} ({provider})",
    }


def _share(count: int, total: int) -> int:
    if total == 0:
        return 0
    return round((count / total) * 100)


def _average_confidence(rows: list[AuditRow]) -> dict[str, str]:
    values = {"low": 1, "medium": 2, "high": 3}
    scored = [values[row.confidence] for row in rows if row.confidence in values]
    if not scored:
        return {"value": "not_assessed", "label": CONFIDENCE_META["not_assessed"]["label"]}
    average = sum(scored) / len(scored)
    if average >= 2.5:
        level = "high"
    elif average >= 1.5:
        level = "medium"
    else:
        level = "low"
    return {"value": level, "label": CONFIDENCE_META[level]["label"]}


def _serialize_row(row: AuditRow) -> dict[str, object]:
    return {
        "citation_key": row.citation_key,
        "source": _source_descriptor(row),
        "location": {
            "label": f"{row.section_heading} L{row.source_line}",
            "link": _file_uri(Path(row.manuscript_link.split(":", 1)[0])),
        },
        "legitimacy_status": row.legitimacy_status,
        "legitimacy_label": LEGITIMACY_META[row.legitimacy_status]["label"],
        "rationale_fit": row.rationale_fit,
        "rationale_fit_label": RATIONALE_FIT_META[row.rationale_fit]["label"],
        "confidence": row.confidence,
        "confidence_label": CONFIDENCE_META[row.confidence]["label"],
        "needs_review": row.manual_review_needed,
        "title": row.resolved_title,
        "claim": row.sentence_text,
        "support_rationale": row.support_rationale,
        "evidence_snippet": row.evidence_snippet,
        "notes": row.notes,
        "reference_link": _link_value(row.reference_link),
        "evidence_link": _link_value(row.evidence_link),
        "doi": row.doi,
        "pmid": row.pmid,
        "local_pdf_available": row.local_pdf_available,
        "abstract_available": row.abstract_available,
        "headline": row.resolved_title or row.sentence_text,
    }


def _source_descriptor(row: AuditRow) -> dict[str, str]:
    if row.local_pdf_available:
        detail = f"Line {row.source_line}"
        return {"label": "Local PDF", "detail": detail, "link": _link_value(row.reference_link)}
    if row.doi:
        return {"label": "Crossref", "detail": f"DOI: {row.doi}", "link": _link_value(row.reference_link)}
    if row.pmid:
        return {"label": "Europe PMC", "detail": f"PMID: {row.pmid}", "link": _link_value(row.reference_link)}
    return {"label": "Reference", "detail": f"Line {row.source_line}", "link": _link_value(row.reference_link)}


def _link_value(target: str) -> str:
    if not target:
        return ""
    parsed = urlparse(target)
    if parsed.scheme in {"http", "https", "file"}:
        return target
    return _file_uri(Path(target))


def _file_uri(path: Path) -> str:
    return path.resolve().as_uri()


def _format_date(moment: datetime) -> str:
    return moment.strftime("%B %d, %Y").replace(" 0", " ")
