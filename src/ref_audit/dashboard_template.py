from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any


def load_report_data(path: str) -> dict[str, object]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_hero(data: dict[str, object]) -> str:
    manuscript = data["manuscript"]
    bibliography = data["bibliography"]
    rationale_model = data["rationale_model"]
    return (
        '<section class="cqr-hero">'
        '<div class="cqr-hero-main">'
        '<div class="cqr-hero-bar">'
        '<div class="cqr-brand">'
        f'<div class="cqr-tool-name">{html.escape(str(data["tool_name"]))}</div>'
        f'<h1>{html.escape(str(data["report_title"]))}</h1>'
        '</div>'
        '<div class="cqr-meta-inline">'
        f'<p><strong>Document:</strong> <a href="{html.escape(str(manuscript["uri"]), quote=True)}">{html.escape(str(manuscript["name"]))}</a></p>'
        f'<p><strong>Bibliography:</strong> <a href="{html.escape(str(bibliography["uri"]), quote=True)}">{html.escape(str(bibliography["name"]))}</a></p>'
        f'<p><strong>Rationale model:</strong> {html.escape(str(rationale_model["label"]))}</p>'
        f'<p><strong>Analyzed on:</strong> {html.escape(str(data["analyzed_on"]))}</p>'
        '</div>'
        '</div>'
        '</div>'
        '</section>'
    )


def render_question_panels(data: dict[str, object]) -> str:
    summary = data["summary"]
    legitimacy = summary["legitimacy"]
    fit = summary["rationale_fit"]
    confidence = summary["avg_confidence"]
    fit_active = bool(fit["active"])
    legitimacy_note = (
        "All references were successfully mapped to real sources."
        if int(summary["total_citations"]) > 0 and int(legitimacy["legitimate"]["count"]) == int(summary["total_citations"])
        else "Most references were successfully mapped to real sources."
    )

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
        fit_chart = _donut_html(
            [
                fit["strong_fit"],
                fit["partial_fit"],
                fit["weak_fit"],
                fit["not_assessed"],
            ],
            _panel_center(fit, "strong_fit", "Strong Fit"),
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
        + f'<footer class="question-card-footer success">{html.escape(legitimacy_note)}</footer>'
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
        + f'<footer class="question-card-footer {fit_tone}">{html.escape(fit_note)}</footer>'
        '</article>'
    )

    metrics_html = (
        '<article class="question-card metrics-card">'
        '<header class="question-card-header metrics-header">'
        '<div class="question-icon keymetrics"><img src="icon-key-metrics.svg" alt="Key metrics icon"></div>'
        '<div>'
        '<h2>Key Metrics</h2>'
        '<p>Track key numbers from the report</p>'
        '</div>'
        '</header>'
        '<div class="metrics-card-body">'
        '<ul class="metric-list">'
        f'<li><span>Total citations</span><strong>{summary["total_citations"]}</strong></li>'
        f'<li><span>With local PDF</span><strong>{summary["with_local_pdf"]["count"]} ({summary["with_local_pdf"]["share"]}%)</strong></li>'
        f'<li><span>Needs review</span><strong>{summary["needs_review"]["count"]} ({summary["needs_review"]["share"]}%)</strong></li>'
        f'<li><span>Avg. confidence (fit)</span><strong>{html.escape(str(confidence["label"]))}</strong></li>'
        f'<li><span>Manual review required</span><strong>{summary["manual_review_required"]["count"]} ({summary["manual_review_required"]["share"]}%)</strong></li>'
        '</ul>'
        '</div>'
        '</article>'
    )

    return '<section class="question-grid">' + legitimacy_html + fit_html + metrics_html + '</section>'


def render_overview_and_metrics(data: dict[str, object]) -> str:
    return ""


def render_citation_table(data: dict[str, object]) -> str:
    rows_html: list[str] = []
    for index, row in enumerate(data["rows"]):
        clean_claim = _strip_in_text_citations(str(row["claim"]))
        title = str(row["headline"])
        title_short = title if len(title) <= 88 else title[:85].rstrip() + "..."
        rationale = str(row["support_rationale"] or row["notes"] or "No rationale available.")
        rationale_short = rationale if len(rationale) <= 180 else rationale[:177].rstrip() + "..."
        detail_id = f"citation-detail-{index}"
        review_state = _review_state(
            str(row["legitimacy_status"]),
            str(row["rationale_fit"]),
            bool(row["needs_review"]),
        )
        data_search = " ".join(
            filter(
                None,
                [
                    str(row["citation_key"]),
                    title,
                    clean_claim,
                    rationale,
                    str(row.get("doi") or ""),
                    str(row.get("pmid") or ""),
                ],
            )
        ).lower()
        rows_html.append(
            '<tr class="citation-row" '
            f'data-legitimacy="{html.escape(str(row["legitimacy_status"]), quote=True)}" '
            f'data-fit="{html.escape(str(row["rationale_fit"]), quote=True)}" '
            f'data-review="{html.escape(review_state, quote=True)}" '
            f'data-search="{html.escape(data_search, quote=True)}">'
            f'<td class="citation-key"><a href="{html.escape(str(row["location"]["link"]), quote=True)}">{html.escape(str(row["citation_key"]))}</a></td>'
            '<td>'
            f'<div class="cell-title">{html.escape(title_short)}</div>'
            f'<button class="row-toggle" type="button" aria-expanded="false" aria-controls="{html.escape(detail_id, quote=True)}">View details</button>'
            '</td>'
            f'<td>{_pill(str(row["legitimacy_status"]), str(row["legitimacy_label"]))}</td>'
            f'<td>{_pill(str(row["rationale_fit"]), str(row["rationale_fit_label"]))}</td>'
            f'<td>{_review_pill(str(row["legitimacy_status"]), str(row["rationale_fit"]), bool(row["needs_review"]))}</td>'
            f'<td><div class="cell-claim">{html.escape(clean_claim)}</div></td>'
            f'<td><div class="cell-rationale">{html.escape(rationale_short)}</div></td>'
            f'<td>{_link_bundle(row)}</td>'
            '</tr>'
            f'<tr class="citation-detail-row" id="{html.escape(detail_id, quote=True)}" hidden>'
            f'<td colspan="8">{_detail_panel_html(row, title=title, claim=clean_claim, rationale=rationale)}</td>'
            '</tr>'
        )

    return (
        '<section class="details-card">'
        '<div class="details-header simple">'
        '<div>'
        '<h3>Citation Details</h3>'
        '<p>Filter the built-in review table and expand rows for full claim, rationale, and evidence details.</p>'
        '</div>'
        '</div>'
        '<div class="details-controls">'
        '<div class="filter-strip" data-filter-group="legitimacy">'
        '<button class="filter-btn active" type="button" data-value="all">All legitimacy</button>'
        '<button class="filter-btn" type="button" data-value="legitimate">Legitimate</button>'
        '<button class="filter-btn" type="button" data-value="metadata_review">Metadata review</button>'
        '<button class="filter-btn" type="button" data-value="unresolved">Unresolved</button>'
        '</div>'
        '<div class="filter-strip" data-filter-group="fit">'
        '<button class="filter-btn active" type="button" data-value="all">All fit</button>'
        '<button class="filter-btn" type="button" data-value="strong_fit">Strong fit</button>'
        '<button class="filter-btn" type="button" data-value="partial_fit">Partial fit</button>'
        '<button class="filter-btn" type="button" data-value="weak_fit">Weak fit</button>'
        '<button class="filter-btn" type="button" data-value="not_assessed">Not assessed</button>'
        '</div>'
        '<div class="search-and-toggle">'
        '<input id="citation-search" type="search" placeholder="Search citations...">'
        '<label class="review-toggle"><input id="needs-review-only" type="checkbox"> Needs review only</label>'
        '</div>'
        '</div>'
        '<div class="table-wrap refined-table">'
        '<table class="citation-table" id="citation-review-table">'
        '<thead>'
        '<tr>'
        '<th>Citation</th>'
        '<th>Title</th>'
        '<th>Legitimacy</th>'
        '<th>Rationale fit</th>'
        '<th>Needs review</th>'
        '<th>Claim</th>'
        '<th>Rationale</th>'
        '<th>Links</th>'
        '</tr>'
        '</thead>'
        '<tbody>'
        + ''.join(rows_html)
        + '</tbody>'
        '</table>'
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
    for _, item in items:
        tone = ' muted' if inactive else ''
        rows.append(
            '<div class="legend-row">'
            f'<span class="legend-dot{tone}" style="--legend-color:{html.escape(str(item["color"]))}"></span>'
            f'<span>{html.escape(str(item["label"]))}</span>'
            f'<span>{item["count"]} ({item["share"]}%)</span>'
            '</div>'
        )
    return '<div class="question-legend">' + ''.join(rows) + '</div>'


def _pill(kind: str, label: str) -> str:
    return f'<span class="status-pill {html.escape(kind)}">{html.escape(label)}</span>'


def _review_pill(legitimacy_status: str, rationale_fit: str, needs_review: bool) -> str:
    kind, label = _review_state_and_label(legitimacy_status, rationale_fit, needs_review)
    return f'<span class="status-pill {kind}">{label}</span>'


def _review_state(legitimacy_status: str, rationale_fit: str, needs_review: bool) -> str:
    kind, _ = _review_state_and_label(legitimacy_status, rationale_fit, needs_review)
    return 'review' if kind == 'review-needed' else 'clear'


def _review_state_and_label(legitimacy_status: str, rationale_fit: str, needs_review: bool) -> tuple[str, str]:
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
    return kind, label


def _detail_panel_html(row: dict[str, Any], *, title: str, claim: str, rationale: str) -> str:
    parts = [
        '<div class="detail-panel">',
        f'<div class="detail-section"><strong>Title</strong><p>{html.escape(title)}</p></div>',
        f'<div class="detail-section"><strong>Claim</strong><p>{html.escape(claim)}</p></div>',
        f'<div class="detail-section"><strong>Rationale</strong><p>{html.escape(rationale)}</p></div>',
    ]
    evidence = str(row.get("evidence_snippet") or "")
    if evidence:
        parts.append(f'<div class="detail-section"><strong>Evidence snippet</strong><p>{html.escape(evidence)}</p></div>')
    notes = str(row.get("notes") or "")
    if notes:
        parts.append(f'<div class="detail-section"><strong>Notes</strong><p>{html.escape(notes)}</p></div>')
    links = _link_bundle(row)
    if links:
        parts.append(f'<div class="detail-section"><strong>Links</strong>{links}</div>')
    parts.append('</div>')
    return ''.join(parts)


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
