from __future__ import annotations

import html
import json
import re
from typing import Any
from pathlib import Path


def load_report_data(path: str) -> dict[str, object]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_hero(data: dict[str, object]) -> str:
    manuscript = data["manuscript"]
    bibliography = data["bibliography"]
    return (
        '<section class="cqr-hero">'
        '<div class="cqr-hero-main">'
        f'<h1>{html.escape(str(data["report_title"]))}</h1>'
        '<div class="cqr-meta-list">'
        f'<p><strong>Document:</strong> <a href="{html.escape(str(manuscript["uri"]), quote=True)}">{html.escape(str(manuscript["name"]))}</a></p>'
        f'<p><strong>Bibliography:</strong> <a href="{html.escape(str(bibliography["uri"]), quote=True)}">{html.escape(str(bibliography["name"]))}</a></p>'
        f'<p><strong>Analyzed on:</strong> {html.escape(str(data["analyzed_on"]))}</p>'
        '</div>'
        '</div>'
        '<aside class="cqr-hero-note">'
        '<div class="hero-note-title">This report answers two key questions about your references.</div>'
        '<ol>'
        '<li>Are references legitimate?</li>'
        '<li>Do they fit the rationale?</li>'
        '</ol>'
        '</aside>'
        '</section>'
    )


def render_question_panels(data: dict[str, object]) -> str:
    summary = data["summary"]
    legitimacy = summary["legitimacy"]
    fit = summary["rationale_fit"]
    fit_active = bool(fit["active"])

    legitimacy_center = _panel_center(legitimacy, "legitimate", "Legitimate")
    legitimacy_legend = _legend_html(
        [
            ("legitimate", legitimacy["legitimate"]),
            ("metadata_review", legitimacy["metadata_review"]),
            ("unresolved", legitimacy["unresolved"]),
        ],
        inactive=False,
    )

    if fit_active:
        fit_center = _panel_center(fit, "strong_fit", "Strong Fit")
        fit_chart = _donut_html(
            [
                fit["strong_fit"],
                fit["partial_fit"],
                fit["weak_fit"],
                fit["not_assessed"],
            ],
            fit_center,
        )
        fit_legend = _legend_html(
            [
                ("strong_fit", fit["strong_fit"]),
                ("partial_fit", fit["partial_fit"]),
                ("weak_fit", fit["weak_fit"]),
                ("not_assessed", fit["not_assessed"]),
            ],
            inactive=False,
        )
        fit_note = "Most sources provide some degree of alignment with the claim."
        fit_tone = "info"
    else:
        fit_chart = _inactive_donut_html(total=int(summary["total_citations"]))
        fit_legend = _legend_html(
            [
                ("strong_fit", fit["strong_fit"]),
                ("partial_fit", fit["partial_fit"]),
                ("weak_fit", fit["weak_fit"]),
                ("not_assessed", fit["not_assessed"]),
            ],
            inactive=True,
        )
        fit_note = "Rationale evaluation was not run for this audit. Enable a model-backed rationale step to activate this panel."
        fit_tone = "muted"

    legitimacy_html = (
        '<article class="question-card">'
        '<header class="question-card-header">'
        '<div class="question-icon legitimacy"><img src="icon-legitimacy.svg" alt="Legitimacy icon"></div>'
        '<div>'
        '<h2>Are references legitimate?</h2>'
        '<p>Do the citations point to real, identifiable sources?</p>'
        '</div>'
        '</header>'
        '<div class="question-card-body">'
        + _donut_html(
            [legitimacy["legitimate"], legitimacy["metadata_review"], legitimacy["unresolved"]],
            legitimacy_center,
        )
        + legitimacy_legend
        + '</div>'
        '<footer class="question-card-footer success">Most references were successfully mapped to real sources.</footer>'
        '</article>'
    )

    fit_html = (
        '<article class="question-card">'
        '<header class="question-card-header">'
        '<div class="question-icon fit"><img src="icon-rationale.svg" alt="Rationale icon"></div>'
        '<div>'
        '<h2>Do they fit the rationale?</h2>'
        '<p>Do the sources adequately support the cited claim?</p>'
        '</div>'
        '</header>'
        '<div class="question-card-body">'
        + fit_chart
        + fit_legend
        + '</div>'
        f'<footer class="question-card-footer {fit_tone}">{html.escape(fit_note)}</footer>'
        '</article>'
    )
    return '<section class="question-grid">' + legitimacy_html + fit_html + '</section>'


def render_overview_and_metrics(data: dict[str, object]) -> str:
    summary = data["summary"]
    total = int(summary["total_citations"])
    legitimacy = summary["legitimacy"]
    fit = summary["rationale_fit"]
    confidence = summary["avg_confidence"]
    fit_active = bool(fit["active"])

    legitimacy_bar = _stacked_bar_html(
        [legitimacy["legitimate"], legitimacy["metadata_review"], legitimacy["unresolved"]],
        inactive=False,
    )
    if fit_active:
        fit_bar = _stacked_bar_html(
            [fit["strong_fit"], fit["partial_fit"], fit["weak_fit"], fit["not_assessed"]],
            inactive=False,
        )
    else:
        fit_bar = _stacked_bar_html([fit["not_assessed"]], inactive=True)

    legitimacy_legend = _mini_legend_html(
        [
            ("legitimate", legitimacy["legitimate"]),
            ("metadata_review", legitimacy["metadata_review"]),
            ("unresolved", legitimacy["unresolved"]),
        ],
        inactive=False,
    )
    fit_legend = _mini_legend_html(
        [
            ("strong_fit", fit["strong_fit"]),
            ("partial_fit", fit["partial_fit"]),
            ("weak_fit", fit["weak_fit"]),
            ("not_assessed", fit["not_assessed"]),
        ],
        inactive=not fit_active,
    )

    metrics = (
        '<article class="overview-card key-metrics">'
        '<h3>Key Metrics</h3>'
        '<ul class="metric-list">'
        f'<li><span>Total citations</span><strong>{total}</strong></li>'
        f'<li><span>With local PDF</span><strong>{summary["with_local_pdf"]["count"]} ({summary["with_local_pdf"]["share"]}%)</strong></li>'
        f'<li><span>Needs review</span><strong>{summary["needs_review"]["count"]} ({summary["needs_review"]["share"]}%)</strong></li>'
        f'<li><span>Avg. confidence (fit)</span><strong>{html.escape(str(confidence["label"]))}</strong></li>'
        f'<li><span>Manual review required</span><strong>{summary["manual_review_required"]["count"]} ({summary["manual_review_required"]["share"]}%)</strong></li>'
        '</ul>'
        '</article>'
    )

    return (
        '<section class="overview-grid">'
        '<article class="overview-card wide">'
        f'<h3>Overview of All Citations ({total} total)</h3>'
        '<div class="overview-bars">'
        '<div class="overview-block">'
        '<h4>Legitimacy <span>Are they legitimate?</span></h4>'
        + legitimacy_bar
        + legitimacy_legend
        + '</div>'
        '<div class="overview-block">'
        '<h4>Rationale Fit <span>Do they fit the rationale?</span></h4>'
        + fit_bar
        + fit_legend
        + '</div>'
        '</div>'
        '</article>'
        + metrics
        + '</section>'
    )


def render_citation_table(data: dict[str, object]) -> str:
    records = []
    for row in data["rows"]:
        clean_claim = _strip_in_text_citations(str(row["claim"]))
        title = str(row["headline"])
        title_short = title if len(title) <= 88 else title[:85].rstrip() + "..."
        rationale = str(row["support_rationale"] or row["notes"] or "No rationale available.")
        rationale_short = rationale if len(rationale) <= 160 else rationale[:157].rstrip() + "..."
        records.append({
            "Citation": f'<a href="{html.escape(str(row["location"]["link"]), quote=True)}">{html.escape(str(row["citation_key"]))}</a>',
            "Title": f'<div class="cell-title">{html.escape(title_short)}</div>',
            "Legitimacy": _pill(str(row["legitimacy_status"]), str(row["legitimacy_label"])),
            "Rationale fit": _pill(str(row["rationale_fit"]), str(row["rationale_fit_label"])),
            "Needs review": _review_pill(str(row["legitimacy_status"]), str(row["rationale_fit"]), bool(row["needs_review"])),
            "Claim": f'<div class="cell-claim">{html.escape(clean_claim)}</div>',
            "Rationale": f'<div class="cell-rationale">{html.escape(rationale_short)}</div>',
            "Links": _link_bundle(row),
        })

    table_html = _interactive_table_html(records)
    return (
        '<section class="details-card">'
        '<div class="details-header simple">'
        '<div>'
        '<h3>Citation Details</h3>'
        '<p>Search, sort, and filter the interactive table below. Column filters are available in the table header.</p>'
        '</div>'
        '</div>'
        '<div class="table-wrap itables-wrap refined-table">'
        + table_html
        + '</div>'
        '</section>'
    )


def _interactive_table_html(records: list[dict[str, str]]) -> str:
    try:
        import pandas as pd
        from itables import to_html_datatable
    except ImportError as error:  # pragma: no cover - exercised in runtime environments
        raise RuntimeError(
            "The interactive report table requires pandas and itables. "
            "Install the project dependencies or refresh the Pixi environment."
        ) from error

    df = pd.DataFrame(records)
    return str(
        to_html_datatable(
            df,
            index=False,
            allow_html=True,
            connected=True,
            column_filters="header",
            classes=["display", "compact", "stripe", "hover", "cell-border"],
            paging=False,
            scrollX=True,
            info=True,
            order=[],
            autoWidth=False,
            pageLength=200,
            columnDefs=[
                {"targets": 2, "width": "9%"},
                {"targets": 3, "width": "10%"},
                {"targets": 4, "width": "8%"},
            ],
            layout={"topStart": "search", "topEnd": None, "bottomStart": "info", "bottomEnd": None},
            style={"width": "100%"},
        )
    )


def render_reading_guide(data: dict[str, object]) -> str:
    items = []
    for entry in data["how_to_read"]:
        items.append(
            '<div class="guide-item">'
            f'<h4>{html.escape(str(entry["title"]))}</h4>'
            f'<p>{html.escape(str(entry["description"]))}</p>'
            '</div>'
        )
    return (
        '<section class="reading-guide">'
        '<h3>How to read this report</h3>'
        '<div class="guide-grid">'
        + ''.join(items)
        + '</div>'
        '</section>'
    )


def _panel_center(summary: dict[str, object], key: str, label: str) -> str:
    share = int(summary[key]["share"])
    count = int(summary[key]["count"])
    total = sum(int(summary[item]["count"]) for item in summary if isinstance(summary[item], dict) and "count" in summary[item])
    return (
        '<div class="donut-center">'
        f'<div class="donut-value">{share}%</div>'
        f'<div class="donut-label">{html.escape(label)}</div>'
        f'<div class="donut-sub">({count} / {total})</div>'
        '</div>'
    )


def _donut_html(segments: list[dict[str, object]], center_html: str) -> str:
    gradient = _gradient(segments)
    return f'<div class="donut-chart" style="background:{gradient}">{center_html}</div>'


def _inactive_donut_html(total: int) -> str:
    center_html = (
        '<div class="donut-center">'
        '<div class="donut-value">Inactive</div>'
        '<div class="donut-label">Rationale fit</div>'
        f'<div class="donut-sub">({total} citation(s))</div>'
        '</div>'
    )
    return f'<div class="donut-chart inactive" style="background:conic-gradient(#d9dee5 0 100%)">{center_html}</div>'


def _gradient(segments: list[dict[str, object]]) -> str:
    start = 0.0
    stops = []
    for segment in segments:
        share = float(segment["share"])
        end = start + share
        color = str(segment["color"])
        stops.append(f'{color} {start:.2f}% {end:.2f}%')
        start = end
    if start < 100:
        stops.append(f'#eef2f7 {start:.2f}% 100%')
    return 'conic-gradient(' + ', '.join(stops) + ')'


def _legend_html(items: list[tuple[str, dict[str, object]]], inactive: bool) -> str:
    rows = []
    for key, item in items:
        tone = ' muted' if inactive else ''
        rows.append(
            '<div class="legend-row">'
            f'<span class="legend-dot{tone}" style="--legend-color:{html.escape(str(item["color"]))}"></span>'
            f'<span>{html.escape(str(item["label"]))}</span>'
            f'<span>{item["count"]} ({item["share"]}%)</span>'
            '</div>'
        )
    return '<div class="question-legend">' + ''.join(rows) + '</div>'


def _stacked_bar_html(segments: list[dict[str, object]], inactive: bool) -> str:
    parts = []
    for segment in segments:
        width = int(segment["share"])
        color = '#d9dee5' if inactive else str(segment["color"])
        parts.append(f'<span class="stack-segment" style="width:{width}%;background:{color}"></span>')
    return '<div class="stacked-bar">' + ''.join(parts) + '</div>'


def _mini_legend_html(items: list[tuple[str, dict[str, object]]], inactive: bool) -> str:
    rows = []
    for _, item in items:
        color = '#d9dee5' if inactive else str(item['color'])
        rows.append(
            '<div class="mini-legend-row">'
            f'<span class="legend-dot" style="--legend-color:{html.escape(color)}"></span>'
            f'<span>{html.escape(str(item["label"]))}</span>'
            f'<strong>{item["count"]} ({item["share"]}%)</strong>'
            '</div>'
        )
    return '<div class="mini-legend">' + ''.join(rows) + '</div>'


def _pill(kind: str, label: str) -> str:
    return f'<span class="status-pill {html.escape(kind)}">{html.escape(label)}</span>'


def _confidence_marker(kind: str, label: str) -> str:
    return (
        '<span class="confidence-marker">'
        f'<span class="confidence-dot {html.escape(kind)}"></span>'
        f'{html.escape(label)}'
        '</span>'
    )


def _review_pill(legitimacy_status: str, rationale_fit: str, needs_review: bool) -> str:
    if legitimacy_status in {"unresolved", "metadata_review"}:
        kind = "review-needed"
        label = "Review"
    elif rationale_fit == "not_assessed":
        kind = "review-clear"
        label = "Clear"
    elif needs_review:
        kind = "review-needed"
        label = "Review"
    else:
        kind = "review-clear"
        label = "Clear"
    return f'<span class="status-pill {kind}">{label}</span>'


def _link_bundle(row: dict[str, Any]) -> str:
    parts = []
    pmid = str(row.get("pmid") or "")
    doi = str(row.get("doi") or "")
    evidence_link = str(row.get("evidence_link") or row.get("reference_link") or "")
    reference_link = str(row.get("reference_link") or "")
    if pmid and evidence_link:
        parts.append(f'<a href="{html.escape(evidence_link, quote=True)}">PMID {html.escape(pmid)}</a>')
    elif doi and evidence_link:
        parts.append(f'<a href="{html.escape(evidence_link, quote=True)}">DOI {html.escape(doi)}</a>')
    elif evidence_link:
        parts.append(f'<a href="{html.escape(evidence_link, quote=True)}">Source</a>')
    if bool(row.get("local_pdf_available")) and reference_link:
        parts.append(f'<a href="{html.escape(reference_link, quote=True)}">PDF</a>')
    if not parts:
        return ""
    return '<div class="link-stack">' + ''.join(f'<span>{part}</span>' for part in parts) + '</div>'


def _strip_in_text_citations(text: str) -> str:
    cleaned = re.sub(r'@\w[\w:.-]*', '', text)
    cleaned = re.sub(r'\[\s*(?:[;,]?\s*)*\]', '', cleaned)
    cleaned = re.sub(r'\(\s*(?:[;,]?\s*)*\)', '', cleaned)
    cleaned = re.sub(r'\s+([,.;:!?])', r'\1', cleaned)
    cleaned = re.sub(r'\s{2,}', ' ', cleaned)
    return cleaned.strip()


