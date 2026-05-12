import json
import unittest
from pathlib import Path
import sys

SRC_PATH = Path(__file__).resolve().parents[1] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from ref_audit.models import ResolvedReference
from ref_audit.providers.base import ProviderError, load_shared_rationale_prompt
from ref_audit.providers.ollama_provider import OllamaProvider


class FakeHttpClient:
    def __init__(self) -> None:
        self.last_url = ""
        self.last_body = None

    def post_json(self, url: str, body: dict, headers: dict | None = None) -> dict:
        self.last_url = url
        self.last_body = body
        return {
            "message": {
                "content": json.dumps(
                    {
                        "support_rationale": "The abstract supports a cautious version of the claim.",
                        "evidence_snippet": "The abstract supports a cautious version of the claim.",
                        "confidence": "medium",
                        "manual_review_needed": False,
                        "rationale_fit": "partial_fit",
                    }
                )
            }
        }


class FailingHttpClient:
    def post_json(self, url: str, body: dict, headers: dict | None = None) -> dict:
        raise RuntimeError("connection refused")


class OllamaProviderTests(unittest.TestCase):
    def test_generates_structured_rationale(self) -> None:
        client = FakeHttpClient()
        provider = OllamaProvider(model_name="gemma3:4b", http_client=client)
        reference = ResolvedReference(
            citation_key="x",
            reference_exists=True,
            metadata_match=True,
            resolved_title="Example title",
            resolved_authors=["Alice Smith"],
            resolved_year="2024",
            abstract_text="Example abstract text.",
        )

        result = provider.generate_rationale("Example claim.", reference)

        self.assertEqual(result.confidence, "medium")
        self.assertFalse(result.manual_review_needed)
        self.assertEqual(result.rationale_fit, "partial_fit")
        self.assertEqual(client.last_url, "http://localhost:11434/api/chat")
        self.assertEqual(client.last_body["model"], "gemma3:4b")
        self.assertFalse(client.last_body["stream"])
        self.assertEqual(client.last_body["options"]["temperature"], 0)
        self.assertIn("rationale_fit", client.last_body["format"]["properties"])
        self.assertIn("Citation Rationale Audit", client.last_body["messages"][0]["content"])
        self.assertIn("Return only JSON matching this schema:", client.last_body["messages"][0]["content"])

    def test_loads_shared_markdown_prompt(self) -> None:
        prompt = load_shared_rationale_prompt("Respond in JSON only.")
        self.assertIn("Citation Rationale Audit", prompt)
        self.assertIn("Respond in JSON only.", prompt)
        self.assertNotIn("{{FORMAT_INSTRUCTIONS}}", prompt)

    def test_wraps_http_failures(self) -> None:
        provider = OllamaProvider(model_name="gemma3:4b", http_client=FailingHttpClient())
        reference = ResolvedReference(
            citation_key="x",
            reference_exists=True,
            metadata_match=True,
            resolved_title="Example title",
            resolved_authors=["Alice Smith"],
            resolved_year="2024",
            abstract_text="Example abstract text.",
        )

        with self.assertRaises(ProviderError):
            provider.generate_rationale("Example claim.", reference)


if __name__ == "__main__":
    unittest.main()
