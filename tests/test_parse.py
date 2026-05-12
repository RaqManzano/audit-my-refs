import unittest
from pathlib import Path
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.parse import parse_manuscript


class ParseManuscriptTests(unittest.TestCase):
    def test_parses_qmd_and_ignores_front_matter_and_code(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "sample.qmd"
        mentions = parse_manuscript(fixture)

        self.assertEqual([mention.citation_key for mention in mentions], ["smith2020", "doe2021", "smith2020", "missing2024"])
        self.assertEqual(mentions[0].section_heading, "Introduction")
        self.assertEqual(mentions[0].source_line, 8)
        self.assertEqual(mentions[2].section_heading, "Results")
        self.assertEqual(mentions[2].source_line, 17)
        self.assertTrue(all("chunk_key" not in mention.sentence_text for mention in mentions))


if __name__ == "__main__":
    unittest.main()
