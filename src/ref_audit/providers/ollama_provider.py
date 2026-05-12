from __future__ import annotations

import json
import os
from typing import Any

from ref_audit.http import JsonHttpClient
from ref_audit.models import RationaleResult, ResolvedReference
from ref_audit.providers.base import ProviderError


class OllamaProvider:
    def __init__(
        self,
        model_name: str,
        base_url: str | None = None,
        http_client: JsonHttpClient | None = None,
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/api/chat")
        self.http_client = http_client or JsonHttpClient()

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
        schema_text = json.dumps(schema, separators=(",", ":"))
        system_prompt = (
            "You are auditing a scientific citation. "
            "Use only the supplied abstract text as evidence. "
            "Do not claim the paper proves anything beyond the supplied abstract. "
            "If the connection is weak or indirect, say so and set manual_review_needed to true. "
            f"Return only JSON matching this schema: {schema_text}"
        )
        user_prompt = (
            f"Claim sentence:\n{claim_sentence}\n\n"
            f"Reference title:\n{reference.resolved_title}\n\n"
            f"Reference authors:\n{'; '.join(reference.resolved_authors)}\n\n"
            f"Reference year:\n{reference.resolved_year}\n\n"
            f"Abstract text:\n{reference.abstract_text}\n"
        )
        body = {
            "model": self.model_name,
            "stream": False,
            "format": schema,
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            payload = self.http_client.post_json(self.base_url, body)
            message = payload.get("message", {})
            content = message.get("content", "")
            parsed = json.loads(content)
        except Exception as error:  # pragma: no cover - exercised through provider error path
            raise ProviderError(f"Ollama provider failed: {error}") from error

        return RationaleResult(
            support_rationale=parsed["support_rationale"].strip(),
            evidence_snippet=parsed["evidence_snippet"].strip(),
            confidence=parsed["confidence"],
            manual_review_needed=bool(parsed["manual_review_needed"]),
        )
