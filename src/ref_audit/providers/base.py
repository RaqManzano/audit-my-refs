from __future__ import annotations

from importlib import resources
from typing import Protocol

from ref_audit.models import RationaleResult, ResolvedReference


class ProviderError(RuntimeError):
    """Raised when a model provider fails."""


class RationaleProvider(Protocol):
    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        """Return a grounded rationale based on the supplied evidence."""


def load_shared_rationale_prompt(format_instructions: str) -> str:
    template = resources.files("ref_audit").joinpath("prompts/rationale_check.md").read_text(encoding="utf-8")
    return template.replace("{{FORMAT_INSTRUCTIONS}}", format_instructions.strip())


class DisabledRationaleProvider:
    def __init__(self, reason: str) -> None:
        self.reason = reason

    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        return RationaleResult(
            support_rationale="",
            evidence_snippet="",
            confidence="not_assessed",
            manual_review_needed=True,
            rationale_fit="not_assessed",
            notes=[self.reason],
        )
