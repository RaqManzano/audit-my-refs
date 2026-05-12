from __future__ import annotations

import json
import os
from typing import Any

from ref_audit.http import JsonHttpClient
from ref_audit.models import RationaleResult, ResolvedReference
from ref_audit.providers.base import ProviderError


class OpenAIResponsesProvider:
    def __init__(
        self,
        model_name: str,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1/responses",
        http_client: JsonHttpClient | None = None,
    ) -> None:
        self.model_name = model_name
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url
        self.http_client = http_client or JsonHttpClient()
        if not self.api_key:
            raise ProviderError("OPENAI_API_KEY is required for the OpenAI provider.")

    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        schema = {
            "type": "object",
            "properties": {
                "support_rationale": {"type": "string"},
                "evidence_snippet": {"type": "string"},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                "manual_review_needed": {"type": "boolean"},
            },
            "required": [
                "support_rationale",
                "evidence_snippet",
                "confidence",
                "manual_review_needed",
            ],
            "additionalProperties": False,
        }

        instructions = (
            "You are auditing a scientific citation. Respond in JSON only. "
            "Use only the supplied abstract text as evidence. "
            "Do not claim the paper proves anything beyond the supplied abstract. "
            "If the connection is weak or indirect, say so and set manual_review_needed to true."
        )
        input_payload = (
            f"Claim sentence:\n{claim_sentence}\n\n"
            f"Reference title:\n{reference.resolved_title}\n\n"
            f"Reference authors:\n{'; '.join(reference.resolved_authors)}\n\n"
            f"Reference year:\n{reference.resolved_year}\n\n"
            f"Abstract text:\n{reference.abstract_text}\n"
        )
        body = {
            "model": self.model_name,
            "instructions": instructions,
            "input": input_payload,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "citation_rationale",
                    "schema": schema,
                    "strict": True,
                }
            },
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            payload = self.http_client.post_json(self.base_url, body, headers=headers)
            parsed = self._extract_json_payload(payload)
        except Exception as error:  # pragma: no cover - exercised through provider error path
            raise ProviderError(f"OpenAI provider failed: {error}") from error
        return RationaleResult(
            support_rationale=parsed["support_rationale"].strip(),
            evidence_snippet=parsed["evidence_snippet"].strip(),
            confidence=parsed["confidence"],
            manual_review_needed=bool(parsed["manual_review_needed"]),
        )

    def _extract_json_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        if isinstance(payload.get("output_text"), str):
            return json.loads(payload["output_text"])

        for item in payload.get("output", []):
            if item.get("type") != "message":
                continue
            for content in item.get("content", []):
                if content.get("type") == "output_text" and content.get("text"):
                    return json.loads(content["text"])

        raise ProviderError("OpenAI response did not contain structured output text.")
