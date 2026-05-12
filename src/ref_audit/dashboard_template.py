from __future__ import annotations

import html
import json
import re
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
        '<div class="question-icon legitimacy">🛡️</div>'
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
        '<div class="question-icon fit">🧭</div>'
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
    rows_html = []
    for row in data["rows"]:
        clean_claim = _strip_in_text_citations(str(row["claim"]))
        search_blob = html.escape(
            " ".join(
                [
                    str(row["citation_key"]),
                    str(row["headline"]),
                    clean_claim,
                    str(row["support_rationale"]),
                    str(row["notes"]),
                ]
            ).lower(),
            quote=True,
        )
        rows_html.append(
            '<tr '
            f'data-legitimacy="{row["legitimacy_status"]}" '
            f'data-fit="{row["rationale_fit"]}" '
            f'data-review="{str(row["needs_review"]).lower()}" '
            f'data-search="{search_blob}">'
            f'<td class="citation-key"><a href="{html.escape(str(row["location"]["link"]), quote=True)}">{html.escape(str(row["citation_key"]))}</a></td>'
            '<td class="source-cell">'
            f'<a href="{html.escape(str(row["source"]["link"]), quote=True)}">{html.escape(str(row["source"]["label"]))}</a>'
            f'<div class="source-detail">{html.escape(str(row["source"]["detail"]))}</div>'
            '</td>'
            f'<td>{_pill(row["legitimacy_status"], row["legitimacy_label"])}</td>'
            f'<td>{_pill(row["rationale_fit"], row["rationale_fit_label"])}</td>'
            f'<td>{_confidence_marker(row["confidence"], row["confidence_label"])}</td>'
            f'<td class="headline-cell">{_headline_cell(row)}</td>'
            '</tr>'
        )

    return (
        '<section class="details-card">'
        '<div class="details-header">'
        '<h3>Citation Details</h3>'
        '<div class="details-controls">'
        '<div class="filter-strip" data-filter-group="legitimacy">'
        '<button class="filter-btn active" data-value="all">All legitimacy</button>'
        '<button class="filter-btn" data-value="legitimate">Legitimate</button>'
        '<button class="filter-btn" data-value="metadata_review">Metadata review</button>'
        '<button class="filter-btn" data-value="unresolved">Unresolved</button>'
        '</div>'
        '<div class="filter-strip" data-filter-group="fit">'
        '<button class="filter-btn active" data-value="all">All fit</button>'
        '<button class="filter-btn" data-value="strong_fit">Strong fit</button>'
        '<button class="filter-btn" data-value="partial_fit">Partial fit</button>'
        '<button class="filter-btn" data-value="weak_fit">Weak fit</button>'
        '<button class="filter-btn" data-value="not_assessed">Not assessed</button>'
        '</div>'
        '<div class="search-and-toggle">'
        '<input id="citation-search" type="search" placeholder="Search citations...">'
        '<label class="review-toggle"><input id="needs-review-only" type="checkbox"> Needs review only</label>'
        '</div>'
        '</div>'
        '</div>'
        '<div class="table-wrap">'
        '<table class="citation-table">'
        '<thead><tr><th>Citation</th><th>Source</th><th>Legitimacy</th><th>Rationale fit</th><th>Confidence</th><th>Title / Claim (abbreviated)</th></tr></thead>'
        '<tbody id="citation-table-body">'
        + ''.join(rows_html)
        + '</tbody></table>'
        '<div id="citation-empty" class="empty-message" hidden>No citations match the current filters.</div>'
        '</div>'
        '</section>'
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


def _strip_in_text_citations(text: str) -> str:
    cleaned = re.sub(r'@\w[\w:.-]*', '', text)
    cleaned = re.sub(r'\[\s*(?:[;,]?\s*)*\]', '', cleaned)
    cleaned = re.sub(r'\(\s*(?:[;,]?\s*)*\)', '', cleaned)
    cleaned = re.sub(r'\s+([,.;:!?])', r'\1', cleaned)
    cleaned = re.sub(r'\s{2,}', ' ', cleaned)
    return cleaned.strip()


def _headline_cell(row: dict[str, object]) -> str:
    title = str(row['headline'])
    short = title if len(title) <= 70 else title[:67].rstrip() + '...'
    claim = _strip_in_text_citations(str(row['claim']))
    rationale = str(row['support_rationale'] or row['notes'] or 'No rationale available.')
    snippet = str(row['evidence_snippet'])
    evidence_link = str(row['evidence_link'])
    details = [f'<div class="detail-block"><strong>Claim:</strong> {html.escape(claim)}</div>']
    details.append(f'<div class="detail-block"><strong>Rationale:</strong> {html.escape(rationale)}</div>')
    if snippet:
        details.append(f'<div class="detail-block"><strong>Evidence snippet:</strong> {html.escape(snippet)}</div>')
    if evidence_link:
        details.append(f'<div class="detail-block"><a href="{html.escape(evidence_link, quote=True)}">Open evidence link</a></div>')
    return (
        f'<div class="headline-title">{html.escape(short)}</div>'
        '<details class="headline-details">'
        '<summary>View details</summary>'
        + ''.join(details)
        + '</details>'
    )
