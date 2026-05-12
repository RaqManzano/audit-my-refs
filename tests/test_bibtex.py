import unittest
from pathlib import Path
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.bibtex import format_bib_reference, parse_bibtex_file


class BibtexTests(unittest.TestCase):
    def test_parses_common_fields(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "references.bib"
        entries = parse_bibtex_file(fixture)

        self.assertIn("smith2020", entries)
        self.assertEqual(entries["smith2020"].doi, "10.1000/example-doi")
        self.assertEqual(entries["doe2021"].get("title"), "Nutrition and health outcomes")
        self.assertIn("Journal of Testing", format_bib_reference(entries["smith2020"]))


if __name__ == "__main__":
    unittest.main()
