from __future__ import annotations

from typing import Protocol

from ref_audit.models import RationaleResult, ResolvedReference


class ProviderError(RuntimeError):
    """Raised when a model provider fails."""


class RationaleProvider(Protocol):
    def generate_rationale(self, claim_sentence: str, reference: ResolvedReference) -> RationaleResult:
        """Return a grounded rationale based on the supplied evidence."""
