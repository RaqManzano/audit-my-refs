import tempfile
import unittest
from pathlib import Path
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.bibtex import parse_bibtex_file
from ref_audit.models import BibEntry
from ref_audit.resolve import MetadataResolver, PdfMatcher


class FakeCrossref:
    def lookup_doi(self, doi: str) -> dict | None:
        if doi == "10.1000/example-doi":
            return {
                "title": ["Validated clinical biomarkers"],
                "author": [{"given": "Alice", "family": "Smith"}],
                "issued": {"date-parts": [[2020]]},
                "DOI": doi,
                "abstract": "<jats:p>Crossref abstract text.</jats:p>",
            }
        return None

    def search(self, title: str, author: str, year: str, rows: int = 5) -> list[dict]:
        if "Nutrition and health outcomes" in title:
            return [
                {
                    "title": ["Nutrition and health outcomes"],
                    "author": [{"given": "Jamie", "family": "Doe"}],
                    "issued": {"date-parts": [[2021]]},
                    "DOI": "10.2000/nutrition",
                }
            ]
        if "Ambiguous title" in title:
            return [
                {
                    "title": ["Ambiguous title"],
                    "author": [{"given": "A", "family": "Author"}],
                    "issued": {"date-parts": [[2022]]},
                    "DOI": "10.1/a",
                },
                {
                    "title": ["Ambiguous title"],
                    "author": [{"given": "B", "family": "Author"}],
                    "issued": {"date-parts": [[2022]]},
                    "DOI": "10.1/b",
                },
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
            return {"pmid": "222222", "abstractText": ""}
        if doi == "10.3000/fallback":
            return {
                "title": "Fallback biomedical paper",
                "authorString": "Taylor A; Smith B",
                "pubYear": "2022",
                "doi": "10.3000/fallback",
                "pmid": "333333",
                "pmcid": "PMC333333",
                "abstractText": "Fallback abstract text.",
            }
        return None


class ResolveTests(unittest.TestCase):
    def setUp(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "references.bib"
        self.entries = parse_bibtex_file(fixture)

    def test_resolves_by_doi_and_uses_crossref_abstract_without_enrichment(self) -> None:
        resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=PdfMatcher(None))
        resolved = resolver.resolve_entry("smith2020", self.entries["smith2020"])

        self.assertTrue(resolved.reference_exists)
        self.assertTrue(resolved.metadata_match)
        self.assertEqual(resolved.abstract_text, "Crossref abstract text.")
        self.assertEqual(resolved.pmid, "")
        self.assertTrue(resolved.abstract_available)

    def test_resolves_by_search(self) -> None:
        resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=PdfMatcher(None))
        resolved = resolver.resolve_entry("doe2021", self.entries["doe2021"])

        self.assertTrue(resolved.reference_exists)
        self.assertEqual(resolved.doi, "10.2000/nutrition")
        self.assertFalse(resolved.abstract_available)

    def test_flags_ambiguous_match(self) -> None:
        resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=PdfMatcher(None))
        entry = BibEntry(
            entry_type="article",
            citation_key="ambiguous2022",
            fields={"title": "Ambiguous title", "author": "Author, Ann", "year": "2022"},
            raw_text="",
        )
        resolved = resolver.resolve_entry("ambiguous2022", entry)
        self.assertFalse(resolved.reference_exists)
        self.assertIn("ambiguous", resolved.notes[0].lower())

    def test_matches_local_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "smith2020.pdf"
            pdf_path.write_text("placeholder", encoding="utf-8")
            matcher = PdfMatcher(Path(temp_dir))
            resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=matcher)
            resolved = resolver.resolve_entry("smith2020", self.entries["smith2020"])
            self.assertTrue(resolved.local_pdf_available)
            self.assertEqual(Path(resolved.reference_link), pdf_path.resolve())

    def test_discovers_default_zotero_storage_when_no_pdf_dir_is_passed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir)
            pdf_path = home / "Zotero" / "storage" / "ABCD1234" / "smith2020.pdf"
            pdf_path.parent.mkdir(parents=True)
            pdf_path.write_text("placeholder", encoding="utf-8")

            matcher = PdfMatcher(None, home=home)
            resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=matcher)
            resolved = resolver.resolve_entry("smith2020", self.entries["smith2020"])

            self.assertTrue(resolved.local_pdf_available)
            self.assertEqual(Path(resolved.reference_link), pdf_path.resolve())

    def test_falls_back_to_europe_pmc_when_crossref_fails(self) -> None:
        resolver = MetadataResolver(crossref=FakeCrossref(), europe_pmc=FakeEuropePMC(), pdf_matcher=PdfMatcher(None))
        entry = BibEntry(
            entry_type="article",
            citation_key="fallback2022",
            fields={
                "title": "Fallback biomedical paper",
                "author": "Taylor, Alice and Smith, Bob",
                "year": "2022",
                "doi": "10.3000/fallback",
            },
            raw_text="",
        )
        resolved = resolver.resolve_entry("fallback2022", entry)

        self.assertTrue(resolved.reference_exists)
        self.assertTrue(resolved.metadata_match)
        self.assertEqual(resolved.pmid, "333333")
        self.assertEqual(resolved.record_url, "https://europepmc.org/article/PMC/PMC333333")
        self.assertTrue(resolved.abstract_available)


if __name__ == "__main__":
    unittest.main()
