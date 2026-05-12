from __future__ import annotations

import csv
import html
import shutil
import subprocess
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

STATUS_META = {
    "verified": {"label": "Verified", "icon": "✅", "color": "#1f9d55", "css": "verified"},
    "evidence_review": {"label": "Evidence review", "icon": "🟡", "color": "#d69e2e", "css": "evidence-review"},
    "metadata_review": {"label": "Metadata review", "icon": "🟠", "color": "#dd6b20", "css": "metadata-review"},
    "unresolved": {"label": "Unresolved", "icon": "❌", "color": "#c53030", "css": "unresolved"},
    "rationale_skipped": {"label": "Rationale skipped", "icon": "⚪", "color": "#718096", "css": "rationale-skipped"},
}

CONFIDENCE_META = {
    "high": {"label": "High", "icon": "🟢", "color": "#1f9d55", "css": "high"},
    "medium": {"label": "Medium", "icon": "🟡", "color": "#d69e2e", "css": "medium"},
    "low": {"label": "Low", "icon": "🔴", "color": "#c53030", "css": "low"},
    "not_assessed": {"label": "Not assessed", "icon": "⚪", "color": "#718096", "css": "not-assessed"},
}

STATUS_ORDER = [
    "verified",
    "evidence_review",
    "metadata_review",
    "unresolved",
    "rationale_skipped",
]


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
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    status_counts = {status: 0 for status in STATUS_ORDER}
    for row in rows:
        status_counts[classify_row_status(row)] += 1

    confidence_counts = {level: 0 for level in CONFIDENCE_META}
    for row in rows:
        confidence_counts[row.confidence] = confidence_counts.get(row.confidence, 0) + 1

    total = len(rows)
    manual_review = sum(row.manual_review_needed for row in rows)
    unresolved = status_counts["unresolved"]
    abstract_coverage = sum(row.abstract_available for row in rows)
    local_pdfs = sum(row.local_pdf_available for row in rows)
    rationale_skipped = status_counts["rationale_skipped"]

    charts_dir = output_path.parent / "charts"
    _write_bar_chart(
        charts_dir / "status_overview.svg",
        "Status Distribution",
        [(STATUS_META[status]["label"], status_counts[status], STATUS_META[status]["color"]) for status in STATUS_ORDER],
    )
    _write_bar_chart(
        charts_dir / "confidence_overview.svg",
        "Confidence Profile",
        [
            (CONFIDENCE_META[level]["label"], confidence_counts.get(level, 0), CONFIDENCE_META[level]["color"])
            for level in ["high", "medium", "low", "not_assessed"]
        ],
    )

    output_path.write_text(
        _build_dashboard_qmd(
            rows=rows,
            manuscript_path=manuscript_path.resolve(),
            bib_path=bib_path.resolve(),
            total=total,
            manual_review=manual_review,
            unresolved=unresolved,
            abstract_coverage=abstract_coverage,
            local_pdfs=local_pdfs,
            rationale_skipped=rationale_skipped,
            status_counts=status_counts,
            confidence_counts=confidence_counts,
        ),
        encoding="utf-8",
    )

    legacy_md = output_path.with_suffix(".md")
    if legacy_md.exists():
        legacy_md.unlink()

    _render_quarto_dashboard(output_path)


def _build_dashboard_qmd(
    rows: list[AuditRow],
    manuscript_path: Path,
    bib_path: Path,
    total: int,
    manual_review: int,
    unresolved: int,
    abstract_coverage: int,
    local_pdfs: int,
    rationale_skipped: int,
    status_counts: dict[str, int],
    confidence_counts: dict[str, int],
) -> str:
    health_tone, health_text = _health_banner(unresolved, manual_review)
    overview_cards = [
        _metric_card("✅", "Verified", status_counts["verified"], total, "verified"),
        _metric_card("👀", "Needs review", manual_review, total, "evidence-review"),
        _metric_card("❌", "Unresolved", unresolved, total, "unresolved"),
        _metric_card("📄", "Abstract evidence", abstract_coverage, total, "verified"),
        _metric_card("📎", "Local PDFs", local_pdfs, total, "metadata-review"),
        _metric_card("⚪", "Rationale skipped", rationale_skipped, total, "rationale-skipped"),
    ]

    manuscript_link = _html_link(_file_uri(manuscript_path), manuscript_path.name)
    bibliography_link = _html_link(_file_uri(bib_path), bib_path.name)

    qmd = [
        "---",
        'title: "audit-my-refs Dashboard"',
        "format:",
        "  dashboard:",
        "    orientation: rows",
        "    theme: cosmo",
        "execute:",
        "  enabled: false",
        "---",
        "",
        _dashboard_style_block(),
        "",
        "# Overview",
        "",
        "## Audit Health",
        "",
        f'<div class="health-banner {health_tone}">{html.escape(health_text)}</div>',
        "",
        '<div class="run-meta">',
        f'<span><strong>Manuscript:</strong> {manuscript_link}</span>',
        f'<span><strong>Bibliography:</strong> {bibliography_link}</span>',
        f'<span><strong>Sentence-citation pairs:</strong> {total}</span>',
        "</div>",
        "",
        '<div class="kpi-grid">',
        *overview_cards,
        "</div>",
        "",
        "## Status Distribution",
        "",
        "![](charts/status_overview.svg)",
        "",
        "## Confidence View",
        "",
        "![](charts/confidence_overview.svg)",
        "",
        '<div class="confidence-inline">',
        *[_confidence_chip(level, confidence_counts.get(level, 0), total) for level in ["high", "medium", "low", "not_assessed"]],
        "</div>",
        "",
        "# Citations",
        "",
        "## Citation Review",
        "",
        _citation_table_html(rows),
        "",
        _table_script_block(),
        "",
        "# Glossary and Notes",
        "",
        "## Status Guide",
        "",
        _status_guide_html(),
        "",
        "## Confidence Guide",
        "",
        _confidence_guide_html(),
        "",
        "## Link Semantics",
        "",
        "- `manuscript_link` points to the source manuscript file and line number.",
        "- `reference_link` prefers a matched local PDF and otherwise falls back to an online record page.",
        "- `evidence_link` points to the online record used as the evidence source in v1.",
        "",
        "## Limitations",
        "",
        "- `Unresolved` means the tool could not confidently map the citation to a real reference.",
        "- `Needs review` is broader and includes resolved citations with weak or missing support rationale.",
        "- `Not assessed` means rationale generation was intentionally skipped or could not be attempted.",
        "- Evidence rationale in v1 is grounded in retrieved abstract text, not full-text document parsing.",
        "- Local PDFs improve traceability, but they are linked rather than machine-read in this version.",
    ]
    return "\n".join(qmd) + "\n"


def _metric_card(icon: str, label: str, count: int, total: int, tone: str) -> str:
    return (
        f'<div class="metric-card {tone}">'
        f'<div class="metric-label">{icon} {html.escape(label)}</div>'
        f'<div class="metric-value">{count}</div>'
        f'<div class="metric-share">{_percent(count, total)}</div>'
        "</div>"
    )


def _confidence_chip(level: str, count: int, total: int) -> str:
    meta = CONFIDENCE_META[level]
    return (
        f'<div class="confidence-chip {meta["css"]}">'
        f'<span class="chip-label">{meta["icon"]} {html.escape(meta["label"])}</span>'
        f'<span class="chip-value">{count} · {_percent(count, total)}</span>'
        "</div>"
    )


def _status_guide_html() -> str:
    rows = []
    descriptions = {
        "verified": "Reference resolved cleanly and the rationale does not require manual follow-up.",
        "evidence_review": "Reference resolved, but the evidence rationale is weak, partial, or flagged for review.",
        "metadata_review": "Reference likely exists, but the metadata match still needs human checking.",
        "unresolved": "The tool could not confidently map the citation to a real reference.",
        "rationale_skipped": "Reference resolved, but no rationale was attempted because the model step was skipped.",
    }
    for status in STATUS_ORDER:
        meta = STATUS_META[status]
        rows.append(
            "<tr>"
            f'<td><span class="status-pill status-{meta["css"]}">{meta["icon"]} {html.escape(meta["label"])}</span></td>'
            f'<td>{html.escape(descriptions[status])}</td>'
            "</tr>"
        )
    return (
        '<table class="guide-table"><thead><tr><th>Status</th><th>Meaning</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table>"
    )


def _confidence_guide_html() -> str:
    descriptions = {
        "high": "Clear alignment between the claim and the retrieved abstract evidence.",
        "medium": "Reasonable alignment, but the support is narrower or more qualified.",
        "low": "Weak or indirect support; manual review is recommended.",
        "not_assessed": "No confidence estimate because the rationale step was skipped or unavailable.",
    }
    rows = []
    for level in ["high", "medium", "low", "not_assessed"]:
        meta = CONFIDENCE_META[level]
        rows.append(
            "<tr>"
            f'<td><span class="confidence-pill confidence-{meta["css"]}">{meta["icon"]} {html.escape(meta["label"])}</span></td>'
            f'<td>{html.escape(descriptions[level])}</td>'
            "</tr>"
        )
    return (
        '<table class="guide-table"><thead><tr><th>Confidence</th><th>Meaning</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table>"
    )


def _citation_table_html(rows: list[AuditRow]) -> str:
    buttons = [
        ("all", "All"),
        ("verified", "Verified"),
        ("evidence_review", "Evidence review"),
        ("metadata_review", "Metadata review"),
        ("unresolved", "Unresolved"),
        ("rationale_skipped", "Rationale skipped"),
    ]
    toolbar = ['<div class="table-toolbar">']
    toolbar.append('<div class="filter-group">')
    for index, (slug, label) in enumerate(buttons):
        active = " active" if index == 0 else ""
        toolbar.append(
            f'<button type="button" class="status-filter-btn{active}" data-filter="{slug}">{html.escape(label)}</button>'
        )
    toolbar.append("</div>")
    toolbar.append(
        '<input id="citation-search" class="citation-search" type="search" placeholder="Search citations, titles, rationales, or notes">'
    )
    toolbar.append("</div>")

    table_rows = []
    for row in rows:
        status = classify_row_status(row)
        status_meta = STATUS_META[status]
        confidence_meta = CONFIDENCE_META.get(row.confidence, CONFIDENCE_META["not_assessed"])
        search_blob = _compact_whitespace(
            " ".join(
                [
                    row.citation_key,
                    row.section_heading,
                    row.resolved_title,
                    row.support_rationale,
                    row.evidence_snippet,
                    row.notes,
                    status_meta["label"],
                    confidence_meta["label"],
                ]
            ).lower()
        )
        table_rows.append(
            "<tr class=\"citation-row\" "
            f'data-status="{status}" '
            f'data-search="{html.escape(search_blob, quote=True)}">'
            f'<td><code>{html.escape(row.citation_key)}</code></td>'
            f'<td>{_location_link_html(row)}</td>'
            f'<td><span class="status-pill status-{status_meta["css"]}">{status_meta["icon"]} {html.escape(status_meta["label"])}</span></td>'
            f'<td><span class="confidence-pill confidence-{confidence_meta["css"]}">{html.escape(confidence_meta["label"])}</span></td>'
            f'<td class="title-cell">{html.escape(row.resolved_title or row.bib_reference_text or "Unresolved reference")}</td>'
            f'<td>{_rationale_cell_html(row)}</td>'
            f'<td>{_external_or_file_link_html(row.evidence_link, "Evidence")}</td>'
            f'<td>{_external_or_file_link_html(row.reference_link, "Reference")}</td>'
            "</tr>"
        )

    empty_state = '<div id="citation-empty" class="empty-state" hidden>No citations match the current filters.</div>'
    table = (
        '<div class="table-shell">'
        '<table id="citation-table" class="citation-table">'
        '<thead><tr>'
        '<th>Citation</th><th>Location</th><th>Status</th><th>Confidence</th><th>Title</th><th>Rationale</th><th>Evidence</th><th>Reference</th>'
        '</tr></thead><tbody>'
        + "".join(table_rows)
        + "</tbody></table></div>"
    )
    return "\n".join(toolbar) + table + empty_state


def _rationale_cell_html(row: AuditRow) -> str:
    rationale = row.support_rationale or row.notes or "No rationale available."
    snippet = row.evidence_snippet.strip()
    preview = rationale if len(rationale) <= 140 else rationale[:137].rstrip() + "..."
    if len(rationale) <= 140 and not snippet:
        return f'<div class="rationale-inline">{html.escape(rationale)}</div>'

    body_parts = [f'<div class="rationale-full">{html.escape(rationale)}</div>']
    if snippet:
        body_parts.append(f'<div class="rationale-snippet"><strong>Evidence snippet:</strong> {html.escape(snippet)}</div>')
    return (
        '<details class="rationale-details">'
        f'<summary>{html.escape(preview)}</summary>'
        + "".join(body_parts)
        + "</details>"
    )


def _table_script_block() -> str:
    return """
<script>
(() => {
  const buttons = Array.from(document.querySelectorAll('.status-filter-btn'));
  const searchInput = document.getElementById('citation-search');
  const rows = Array.from(document.querySelectorAll('#citation-table tbody tr'));
  const emptyState = document.getElementById('citation-empty');
  let activeFilter = 'all';

  function applyFilters() {
    const query = (searchInput?.value || '').trim().toLowerCase();
    let visible = 0;
    rows.forEach((row) => {
      const matchesStatus = activeFilter === 'all' || row.dataset.status === activeFilter;
      const haystack = row.dataset.search || '';
      const matchesSearch = !query || haystack.includes(query);
      const show = matchesStatus && matchesSearch;
      row.hidden = !show;
      if (show) visible += 1;
    });
    if (emptyState) emptyState.hidden = visible !== 0;
  }

  buttons.forEach((button) => {
    button.addEventListener('click', () => {
      activeFilter = button.dataset.filter || 'all';
      buttons.forEach((candidate) => candidate.classList.toggle('active', candidate === button));
      applyFilters();
    });
  });

  if (searchInput) {
    searchInput.addEventListener('input', applyFilters);
  }

  applyFilters();
})();
</script>
""".strip()


def _dashboard_style_block() -> str:
    return """
<style>
:root {
  --amr-green: #1f9d55;
  --amr-amber: #d69e2e;
  --amr-orange: #dd6b20;
  --amr-red: #c53030;
  --amr-slate: #718096;
  --amr-ink: #1a202c;
}
.health-banner {
  border-radius: 14px;
  padding: 1rem 1.2rem;
  font-size: 1.05rem;
  font-weight: 600;
  margin-bottom: 1rem;
}
.health-banner.good { background: #eefbf3; color: #14532d; border: 1px solid #b7e4c7; }
.health-banner.warn { background: #fff8e1; color: #8a5a00; border: 1px solid #f3d18d; }
.health-banner.alert { background: #fff1f1; color: #991b1b; border: 1px solid #f5b5b5; }
.run-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.85rem 1.25rem;
  margin-bottom: 1.25rem;
  color: #4a5568;
  font-size: 0.95rem;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 0.9rem;
  margin-bottom: 0.5rem;
}
.metric-card {
  border-radius: 16px;
  padding: 1rem 1rem 0.9rem;
  background: white;
  border: 1px solid #e2e8f0;
  box-shadow: 0 12px 30px rgba(15, 23, 42, 0.06);
}
.metric-card.verified { border-top: 4px solid var(--amr-green); }
.metric-card.evidence-review { border-top: 4px solid var(--amr-amber); }
.metric-card.metadata-review { border-top: 4px solid var(--amr-orange); }
.metric-card.unresolved { border-top: 4px solid var(--amr-red); }
.metric-card.rationale-skipped { border-top: 4px solid var(--amr-slate); }
.metric-label { font-size: 0.92rem; color: #4a5568; margin-bottom: 0.5rem; }
.metric-value { font-size: 2rem; font-weight: 800; line-height: 1; color: var(--amr-ink); }
.metric-share { margin-top: 0.4rem; color: #718096; font-size: 0.9rem; }
.confidence-inline {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}
.confidence-chip {
  display: inline-flex;
  gap: 0.75rem;
  align-items: center;
  padding: 0.7rem 0.95rem;
  border-radius: 999px;
  border: 1px solid #e2e8f0;
  background: white;
}
.chip-label { font-weight: 600; }
.chip-value { color: #4a5568; font-size: 0.92rem; }
.table-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}
.filter-group {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.status-filter-btn {
  border: 1px solid #d2dbe7;
  background: white;
  color: #334155;
  border-radius: 999px;
  padding: 0.45rem 0.8rem;
  font-size: 0.9rem;
  font-weight: 600;
}
.status-filter-btn.active {
  background: #16324f;
  color: white;
  border-color: #16324f;
}
.citation-search {
  min-width: min(100%, 340px);
  border-radius: 12px;
  border: 1px solid #d2dbe7;
  padding: 0.65rem 0.85rem;
  background: white;
}
.table-shell {
  overflow-x: auto;
  border: 1px solid #e2e8f0;
  border-radius: 18px;
  background: white;
}
.citation-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.95rem;
}
.citation-table th,
.citation-table td {
  padding: 0.85rem 0.85rem;
  border-bottom: 1px solid #edf2f7;
  vertical-align: top;
}
.citation-table th {
  background: #f8fafc;
  position: sticky;
  top: 0;
  z-index: 1;
  font-size: 0.82rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #475569;
}
.title-cell { min-width: 220px; }
.status-pill,
.confidence-pill {
  display: inline-block;
  border-radius: 999px;
  padding: 0.28rem 0.65rem;
  font-size: 0.82rem;
  font-weight: 700;
  white-space: nowrap;
}
.status-verified, .confidence-high { background: #e8f8ee; color: #166534; }
.status-evidence-review, .confidence-medium { background: #fff7db; color: #8a5a00; }
.status-metadata-review { background: #fff1e6; color: #9a3412; }
.status-unresolved, .confidence-low { background: #ffe8e8; color: #991b1b; }
.status-rationale-skipped, .confidence-not-assessed { background: #edf2f7; color: #475569; }
.rationale-inline { max-width: 420px; }
.rationale-details { max-width: 480px; }
.rationale-details summary { cursor: pointer; color: #16324f; font-weight: 600; }
.rationale-full,
.rationale-snippet { margin-top: 0.55rem; }
.rationale-snippet { color: #475569; font-size: 0.92rem; }
.guide-table {
  width: 100%;
  border-collapse: collapse;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  overflow: hidden;
}
.guide-table th,
.guide-table td {
  padding: 0.8rem 0.9rem;
  border-bottom: 1px solid #edf2f7;
  text-align: left;
  vertical-align: top;
}
.guide-table th { background: #f8fafc; }
.empty-state {
  margin-top: 0.85rem;
  padding: 0.9rem 1rem;
  border-radius: 12px;
  background: #f8fafc;
  color: #475569;
  border: 1px dashed #cbd5e1;
}
@media (max-width: 900px) {
  .table-toolbar { align-items: stretch; }
  .citation-search { min-width: 100%; }
}
</style>
""".strip()


def _health_banner(unresolved: int, manual_review: int) -> tuple[str, str]:
    if unresolved:
        return "alert", f"{unresolved} unresolved citation(s) need immediate review."
    if manual_review:
        return "warn", f"{manual_review} citation(s) need manual evidence review."
    return "good", "No unresolved references and no rows flagged for manual review."


def _percent(count: int, total: int) -> str:
    if total == 0:
        return "0%"
    return f"{round((count / total) * 100)}%"


def _location_link_html(row: AuditRow) -> str:
    target = _file_uri(Path(row.manuscript_link.split(":", 1)[0]))
    label = f"{row.section_heading} L{row.source_line}"
    return _html_link(target, label)


def _html_link(target: str, label: str) -> str:
    return f'<a href="{html.escape(target, quote=True)}">{html.escape(label)}</a>'


def _external_or_file_link_html(target: str, label: str) -> str:
    if not target:
        return '<span class="muted">n/a</span>'
    parsed = urlparse(target)
    if parsed.scheme in {"http", "https", "file"}:
        return _html_link(target, label)
    return _html_link(_file_uri(Path(target)), label)


def _file_uri(path: Path) -> str:
    return path.resolve().as_uri()


def _compact_whitespace(value: str) -> str:
    return " ".join(value.split())


def _render_quarto_dashboard(qmd_path: Path) -> None:
    if shutil.which("quarto") is None:
        raise RuntimeError("Quarto CLI is required to render report.html from report.qmd.")

    command = [
        "quarto",
        "render",
        qmd_path.name,
        "--to",
        "html",
        "--output",
        qmd_path.with_suffix(".html").name,
    ]
    result = subprocess.run(
        command,
        cwd=qmd_path.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        error_text = (result.stderr or result.stdout or "Unknown Quarto render failure.").strip()
        raise RuntimeError(f"Failed to render Quarto dashboard: {error_text}")


def _write_bar_chart(path: Path, title: str, series: list[tuple[str, int, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    max_value = max((value for _, value, _ in series), default=1)
    bar_left = 150
    bar_width = 300
    row_height = 36
    top = 54
    height = top + (len(series) * row_height) + 28
    width = 500

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<style>",
        'text { font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #17212b; }',
        '.title { font-size: 18px; font-weight: 700; }',
        '.label { font-size: 13px; font-weight: 600; }',
        '.value { font-size: 12px; fill: #4a5568; }',
        "</style>",
        '<rect width="100%" height="100%" fill="#ffffff" rx="18" ry="18"/>',
        '<rect x="1" y="1" width="498" height="100%" fill="none" stroke="#e2e8f0" rx="17" ry="17"/>',
        f'<text x="22" y="32" class="title">{_escape_svg(title)}</text>',
    ]

    for index, (label, value, color) in enumerate(series):
        y = top + (index * row_height)
        scaled_width = 0 if max_value == 0 else round((value / max_value) * bar_width)
        parts.extend(
            [
                f'<text x="22" y="{y + 15}" class="label">{_escape_svg(label)}</text>',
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
