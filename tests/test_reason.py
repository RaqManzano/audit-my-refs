import unittest
from pathlib import Path
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.models import RationaleResult, ResolvedReference
from ref_audit.providers.base import ProviderError
from ref_audit.reason import build_rationale


class FakeProvider:
    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        return RationaleResult(
            support_rationale="The abstract reports an association relevant to the claim.",
            evidence_snippet="Association relevant to the claim.",
            confidence="medium",
            manual_review_needed=False,
            rationale_fit="partial_fit",
        )


class FailingProvider:
    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        raise ProviderError("Provider failed.")


class ReasonTests(unittest.TestCase):
    def test_returns_manual_review_when_no_abstract(self) -> None:
        resolved = ResolvedReference(citation_key="x", reference_exists=True, metadata_match=True)
        result = build_rationale("Claim.", resolved, FakeProvider())
        self.assertTrue(result.manual_review_needed)
        self.assertEqual(result.rationale_fit, "not_assessed")

    def test_uses_provider_when_abstract_exists(self) -> None:
        resolved = ResolvedReference(
            citation_key="x",
            reference_exists=True,
            metadata_match=True,
            abstract_text="Useful abstract.",
        )
        result = build_rationale("Claim.", resolved, FakeProvider())
        self.assertEqual(result.confidence, "medium")
        self.assertFalse(result.manual_review_needed)
        self.assertEqual(result.rationale_fit, "partial_fit")

    def test_converts_provider_failures_to_manual_review(self) -> None:
        resolved = ResolvedReference(
            citation_key="x",
            reference_exists=True,
            metadata_match=True,
            abstract_text="Useful abstract.",
        )
        result = build_rationale("Claim.", resolved, FailingProvider())
        self.assertTrue(result.manual_review_needed)
        self.assertEqual(result.rationale_fit, "not_assessed")
        self.assertIn("Provider failed", result.notes[0])


if __name__ == "__main__":
    unittest.main()
