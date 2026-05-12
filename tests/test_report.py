import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.models import AuditRow
from ref_audit.report import classify_row_status, write_report


class ReportTests(unittest.TestCase):
    def make_row(
        self,
        *,
        citation_key: str,
        reference_exists: bool,
        metadata_match: bool,
        confidence: str,
        manual_review_needed: bool,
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
            notes=notes,
        )

    def test_classifies_dashboard_statuses(self) -> None:
        verified = self.make_row(
            citation_key="verified",
            reference_exists=True,
            metadata_match=True,
            confidence="high",
            manual_review_needed=False,
        )
        evidence_review = self.make_row(
            citation_key="evidence",
            reference_exists=True,
            metadata_match=True,
            confidence="low",
            manual_review_needed=True,
        )
        metadata_review = self.make_row(
            citation_key="metadata",
            reference_exists=True,
            metadata_match=False,
            confidence="medium",
            manual_review_needed=True,
        )
        unresolved = self.make_row(
            citation_key="unresolved",
            reference_exists=False,
            metadata_match=False,
            confidence="low",
            manual_review_needed=True,
        )
        rationale_skipped = self.make_row(
            citation_key="skipped",
            reference_exists=True,
            metadata_match=True,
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

    def test_writes_qmd_dashboard_and_removes_legacy_markdown(self) -> None:
        rows = [
            self.make_row(
                citation_key="verified",
                reference_exists=True,
                metadata_match=True,
                confidence="high",
                manual_review_needed=False,
            ),
            self.make_row(
                citation_key="unresolved",
                reference_exists=False,
                metadata_match=False,
                confidence="low",
                manual_review_needed=True,
                notes="No Crossref match found.",
            ),
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir)
            report_qmd = out_dir / "report.qmd"
            legacy_md = out_dir / "report.md"
            legacy_md.write_text("old report", encoding="utf-8")

            def fake_render(qmd_path: Path) -> None:
                qmd_path.with_suffix(".html").write_text("<html>dashboard</html>", encoding="utf-8")

            with patch("ref_audit.report._render_quarto_dashboard", side_effect=fake_render):
                write_report(rows, Path("/tmp/example.qmd"), Path("/tmp/references.bib"), report_qmd)

            self.assertTrue(report_qmd.exists())
            self.assertTrue((out_dir / "report.html").exists())
            self.assertFalse(legacy_md.exists())
            self.assertTrue((out_dir / "charts" / "status_overview.svg").exists())
            self.assertTrue((out_dir / "charts" / "confidence_overview.svg").exists())

            content = report_qmd.read_text(encoding="utf-8")
            self.assertIn("# Overview", content)
            self.assertIn("# Citations", content)
            self.assertIn("# Glossary and Notes", content)
            self.assertIn("status-filter-btn", content)
            self.assertIn("Link Semantics", content)
            self.assertNotIn("Attention Needed", content)


if __name__ == "__main__":
    unittest.main()
