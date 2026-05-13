import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.models import AuditRow
from ref_audit.dashboard_template import render_hero, render_citation_table
from ref_audit.report import build_report_data, classify_row_status, write_report


class ReportTests(unittest.TestCase):
    def make_row(
        self,
        *,
        citation_key: str,
        legitimacy_status: str,
        rationale_fit: str,
        confidence: str,
        manual_review_needed: bool,
        reference_exists: bool = True,
        metadata_match: bool = True,
        support_rationale: str = "Rationale text.",
        notes: str = "",
    ) -> AuditRow:
        return AuditRow(
            sentence_id=f"s-{citation_key}",
            sentence_text="Example sentence.",
            citation_key=citation_key,
            section_heading="Section",
            source_line=3,
            manuscript_link="/tmp/example.qmd:3",
            bib_reference_text="Example reference",
            reference_exists=reference_exists,
            metadata_match=metadata_match,
            legitimacy_status=legitimacy_status,
            resolved_title="Example title",
            resolved_authors="Alice Smith",
            resolved_year="2024",
            doi="10.1000/example",
            pmid="123456",
            abstract_available=True,
            local_pdf_available=False,
            reference_link="https://example.org/reference",
            support_rationale=support_rationale,
            evidence_snippet="Example evidence.",
            evidence_link="https://example.org/evidence",
            confidence=confidence,
            manual_review_needed=manual_review_needed,
            rationale_fit=rationale_fit,
            notes=notes,
        )

    def test_classifies_dashboard_statuses(self) -> None:
        verified = self.make_row(
            citation_key="verified",
            legitimacy_status="legitimate",
            rationale_fit="strong_fit",
            confidence="high",
            manual_review_needed=False,
        )
        evidence_review = self.make_row(
            citation_key="evidence",
            legitimacy_status="legitimate",
            rationale_fit="weak_fit",
            confidence="low",
            manual_review_needed=True,
        )
        metadata_review = self.make_row(
            citation_key="metadata",
            legitimacy_status="metadata_review",
            rationale_fit="partial_fit",
            confidence="medium",
            manual_review_needed=True,
            metadata_match=False,
        )
        unresolved = self.make_row(
            citation_key="unresolved",
            legitimacy_status="unresolved",
            rationale_fit="not_assessed",
            confidence="not_assessed",
            manual_review_needed=True,
            reference_exists=False,
            metadata_match=False,
        )
        rationale_skipped = self.make_row(
            citation_key="skipped",
            legitimacy_status="legitimate",
            rationale_fit="not_assessed",
            confidence="not_assessed",
            manual_review_needed=True,
            support_rationale="",
            notes="Rationale generation was skipped.",
        )

        self.assertEqual(classify_row_status(verified), "verified")
        self.assertEqual(classify_row_status(evidence_review), "evidence_review")
        self.assertEqual(classify_row_status(metadata_review), "metadata_review")
        self.assertEqual(classify_row_status(unresolved), "unresolved")
        self.assertEqual(classify_row_status(rationale_skipped), "rationale_skipped")

    def test_citation_table_strips_other_in_text_keys_from_claim_details_and_search(self) -> None:
        data = {
            "rows": [
                {
                    "citation_key": "alpha2020",
                    "headline": "Example headline",
                    "claim": "This claim is supported [@alpha2020; @beta2021].",
                    "support_rationale": "",
                    "notes": "Rationale generation was skipped.",
                    "legitimacy_status": "legitimate",
                    "rationale_fit": "not_assessed",
                    "needs_review": True,
                    "location": {"link": "file:///tmp/draft.qmd"},
                    "source": {"label": "Crossref", "detail": "DOI: 10.1000/x", "link": "https://example.org"},
                    "legitimacy_label": "Legitimate",
                    "rationale_fit_label": "Strong fit",
                    "confidence": "high",
                    "confidence_label": "High",
                    "evidence_snippet": "Evidence snippet.",
                    "evidence_link": "https://example.org/evidence",
                    "reference_link": "file:///tmp/reference.pdf",
                    "doi": "10.1000/x",
                    "pmid": "123456",
                    "local_pdf_available": True,
                }
            ]
        }

        rendered = render_citation_table(data)

        self.assertIn("This claim is supported.", rendered)
        self.assertNotIn("@beta2021", rendered)
        self.assertNotIn("@alpha2020", rendered)
        self.assertIn("PMID 123456", rendered)
        self.assertIn("PDF", rendered)
        self.assertIn("Clear", rendered)
        self.assertIn("View details", rendered)
        self.assertIn("citation-row", rendered)
        self.assertIn("citation-detail-row", rendered)

    def test_render_question_panels_uses_all_when_legitimacy_is_100_percent(self) -> None:
        data = {
            "summary": {
                "total_citations": 2,
                "avg_confidence": {"label": "High"},
                "legitimacy": {
                    "legitimate": {"count": 2, "share": 100, "label": "Legitimate", "color": "#31b44b"},
                    "metadata_review": {"count": 0, "share": 0, "label": "Metadata review", "color": "#f59e0b"},
                    "unresolved": {"count": 0, "share": 0, "label": "Unresolved", "color": "#ef4444"},
                },
                "rationale_fit": {
                    "active": False,
                    "strong_fit": {"count": 0, "share": 0, "label": "Strong fit", "color": "#31b44b"},
                    "partial_fit": {"count": 0, "share": 0, "label": "Partial fit", "color": "#facc15"},
                    "weak_fit": {"count": 0, "share": 0, "label": "Weak fit", "color": "#ef4444"},
                    "not_assessed": {"count": 2, "share": 100, "label": "Not assessed", "color": "#c9ced6"},
                },
                "with_local_pdf": {"count": 2, "share": 100},
                "needs_review": {"count": 0, "share": 0},
                "manual_review_required": {"count": 0, "share": 0},
            }
        }
        from ref_audit.dashboard_template import render_question_panels
        rendered = render_question_panels(data)
        self.assertIn("All references were successfully mapped to real sources.", rendered)
        self.assertNotIn("Most references were successfully mapped to real sources.", rendered)

    def test_render_hero_includes_bibliography_and_document_links(self) -> None:
        data = {
            "tool_name": "audit-my-refs",
            "report_title": "Citation Quality Report",
            "analyzed_on": "May 12, 2026",
            "manuscript": {"name": "draft.qmd", "uri": "file:///tmp/draft.qmd"},
            "bibliography": {"name": "refs.bib", "uri": "file:///tmp/refs.bib"},
            "rationale_model": {"label": "none"},
        }
        hero = render_hero(data)
        self.assertIn("audit-my-refs", hero)
        self.assertIn("Document:", hero)
        self.assertIn("draft.qmd", hero)
        self.assertIn("Bibliography:", hero)
        self.assertIn("refs.bib", hero)
        self.assertIn("Rationale model:", hero)
        self.assertIn("none", hero)
        self.assertNotIn("This report answers two key questions", hero)
        self.assertNotIn("Compact audit summary for this run.", hero)

    def test_builds_report_data_with_active_flag(self) -> None:
        rows = [
            self.make_row(
                citation_key="one",
                legitimacy_status="legitimate",
                rationale_fit="strong_fit",
                confidence="high",
                manual_review_needed=False,
            ),
            self.make_row(
                citation_key="two",
                legitimacy_status="metadata_review",
                rationale_fit="not_assessed",
                confidence="not_assessed",
                manual_review_needed=True,
                metadata_match=False,
            ),
        ]
        data = build_report_data(
            rows,
            manuscript_path=Path("/tmp/example.qmd"),
            bib_path=Path("/tmp/references.bib"),
            rationale_evaluation_active=False,
            model_provider="none",
            model_name="gemma3:4b",
        )

        self.assertEqual(data["summary"]["total_citations"], 2)
        self.assertFalse(data["summary"]["rationale_fit"]["active"])
        self.assertEqual(data["summary"]["legitimacy"]["legitimate"]["count"], 1)
        self.assertEqual(data["summary"]["rationale_fit"]["not_assessed"]["count"], 1)
        self.assertEqual(data["rationale_model"]["label"], "none")
        self.assertIn("rows", data)
        self.assertEqual(data["rows"][0]["source"]["label"], "Crossref")

    def test_writes_report_data_and_supports_custom_template(self) -> None:
        rows = [
            self.make_row(
                citation_key="verified",
                legitimacy_status="legitimate",
                rationale_fit="strong_fit",
                confidence="high",
                manual_review_needed=False,
            ),
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "output"
            out_dir.mkdir()
            custom_template = Path(temp_dir) / "custom_template.qmd"
            custom_template.write_text("---\ntitle: Custom\n---\n\n```{python}\nfrom pathlib import Path\nprint(Path(\"__REPORT_DATA_PATH__\").name)\n```\n", encoding="utf-8")
            report_qmd = out_dir / "report.qmd"
            legacy_md = out_dir / "report.md"
            legacy_md.write_text("old report", encoding="utf-8")

            def fake_render(*, template_source: Path, output_dir: Path, output_html_name: str, report_data_path: Path) -> None:
                self.assertEqual(template_source.resolve(), report_qmd.resolve())
                payload = json.loads(report_data_path.read_text(encoding="utf-8"))
                self.assertTrue("summary" in payload)
                rendered_qmd = template_source.read_text(encoding="utf-8")
                self.assertIn(str(report_data_path.resolve()), rendered_qmd)
                self.assertNotIn("__REPORT_DATA_PATH__", rendered_qmd)
                (output_dir / output_html_name).write_text("<html>dashboard</html>", encoding="utf-8")

            with patch("ref_audit.report._render_quarto_template", side_effect=fake_render):
                write_report(
                    rows,
                    Path("/tmp/example.qmd"),
                    Path("/tmp/references.bib"),
                    report_qmd,
                    template_path=custom_template,
                    rationale_evaluation_active=True,
                    model_provider="ollama",
                    model_name="gemma3:4b",
                )

            self.assertTrue(report_qmd.exists())
            self.assertTrue((out_dir / "report.html").exists())
            self.assertTrue((out_dir / "report_data.json").exists())
            self.assertFalse(legacy_md.exists())
            self.assertIn(str((out_dir / "report_data.json").resolve()), report_qmd.read_text(encoding="utf-8"))

    def test_default_template_omits_reading_guide_block(self) -> None:
        template = (Path(__file__).resolve().parents[1] / "src" / "ref_audit" / "templates" / "default_report.qmd").read_text(encoding="utf-8")
        self.assertNotIn("render_reading_guide", template)

    def test_copies_template_assets_for_default_dashboard(self) -> None:
        rows = [
            self.make_row(
                citation_key="verified",
                legitimacy_status="legitimate",
                rationale_fit="strong_fit",
                confidence="high",
                manual_review_needed=False,
            ),
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "output"
            out_dir.mkdir()
            report_qmd = out_dir / "report.qmd"

            def fake_render(*, template_source: Path, output_dir: Path, output_html_name: str, report_data_path: Path) -> None:
                (output_dir / output_html_name).write_text("<html>dashboard</html>", encoding="utf-8")

            with patch("ref_audit.report._render_quarto_template", side_effect=fake_render):
                write_report(
                    rows,
                    Path("/tmp/example.qmd"),
                    Path("/tmp/references.bib"),
                    report_qmd,
                    rationale_evaluation_active=True,
                    model_provider="ollama",
                    model_name="gemma3:4b",
                )

            self.assertTrue((out_dir / "report_dashboard.css").exists())
            self.assertTrue((out_dir / "report_dashboard.js").exists())
            self.assertTrue((out_dir / "icon-legitimacy.svg").exists())
            self.assertTrue((out_dir / "icon-rationale.svg").exists())
            self.assertTrue((out_dir / "icon-key-metrics.svg").exists())


if __name__ == "__main__":
    unittest.main()
