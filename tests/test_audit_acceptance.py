import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.audit import AuditConfig, AuditPipeline
from ref_audit.models import RationaleResult, ResolvedReference
from ref_audit.resolve import MetadataResolver, PdfMatcher


class FakeCrossref:
    def lookup_doi(self, doi: str) -> dict | None:
        if doi == "10.1000/example-doi":
            return {
                "title": ["Validated clinical biomarkers"],
                "author": [{"given": "Alice", "family": "Smith"}],
                "issued": {"date-parts": [[2020]]},
                "DOI": doi,
            }
        return None

    def search(self, title: str, author: str, year: str, rows: int = 5) -> list[dict]:
        if title == "Nutrition and health outcomes":
            return [
                {
                    "title": ["Nutrition and health outcomes"],
                    "author": [{"given": "Jamie", "family": "Doe"}],
                    "issued": {"date-parts": [[2021]]},
                    "DOI": "10.2000/nutrition",
                }
            ]
        return []


class FakeEuropePMC:
    def enrich(self, doi: str = "", pmid: str = "", title: str = "") -> dict | None:
        if doi == "10.1000/example-doi":
            return {
                "pmid": "111111",
                "abstractText": "Validated clinical biomarkers were associated with improved diagnosis.",
            }
        if doi == "10.2000/nutrition":
            return {
                "pmid": "222222",
                "abstractText": "Nutrition interventions were associated with improved outcomes.",
            }
        return None


class FakeProvider:
    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        return RationaleResult(
            support_rationale=f"The abstract for {reference.citation_key} is relevant to the claim.",
            evidence_snippet=reference.abstract_text.split(".")[0] + ".",
            confidence="medium",
            manual_review_needed=False,
            rationale_fit="partial_fit",
        )


class AuditAcceptanceTests(unittest.TestCase):
    def test_end_to_end_audit_outputs_expected_files_and_rows(self) -> None:
        manuscript = Path(__file__).parent / "fixtures" / "sample.qmd"
        bibliography = Path(__file__).parent / "fixtures" / "references.bib"

        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "output"
            pdf_dir = Path(temp_dir) / "pdfs"
            pdf_dir.mkdir()
            (pdf_dir / "smith2020.pdf").write_text("placeholder", encoding="utf-8")

            resolver = MetadataResolver(
                crossref=FakeCrossref(),
                europe_pmc=FakeEuropePMC(),
                pdf_matcher=PdfMatcher(pdf_dir),
            )
            pipeline = AuditPipeline(
                AuditConfig(
                    manuscript_path=manuscript,
                    bib_path=bibliography,
                    out_dir=out_dir,
                    pdf_dir=pdf_dir,
                    model_provider="none",
                ),
                resolver=resolver,
                provider=FakeProvider(),
            )

            def fake_render(*, template_source: Path, output_dir: Path, output_html_name: str, report_data_path: Path) -> None:
                self.assertTrue(report_data_path.exists())
                (output_dir / output_html_name).write_text("<html>dashboard</html>", encoding="utf-8")

            with patch("ref_audit.report._render_quarto_template", side_effect=fake_render):
                rows = pipeline.run()

            self.assertEqual(len(rows), 4)
            self.assertTrue((out_dir / "results.csv").exists())
            self.assertTrue((out_dir / "report.qmd").exists())
            self.assertTrue((out_dir / "report.html").exists())
            self.assertTrue((out_dir / "report_data.json").exists())
            self.assertFalse((out_dir / "report.md").exists())
            self.assertTrue(rows[0].reference_link.endswith("smith2020.pdf"))
            self.assertTrue(rows[-1].manual_review_needed)

            with (out_dir / "results.csv").open(encoding="utf-8") as handle:
                csv_rows = list(csv.DictReader(handle))
            self.assertEqual(len(csv_rows), 4)
            self.assertTrue(csv_rows[0]["manuscript_link"].endswith(":8"))
            self.assertEqual(csv_rows[2]["confidence"], "medium")
            self.assertEqual(csv_rows[0]["legitimacy_status"], "legitimate")
            self.assertEqual(csv_rows[2]["rationale_fit"], "partial_fit")


if __name__ == "__main__":
    unittest.main()
