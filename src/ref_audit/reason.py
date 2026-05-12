from __future__ import annotations

from ref_audit.models import RationaleResult, ResolvedReference
from ref_audit.providers.base import ProviderError, RationaleProvider


def build_rationale(
    claim_sentence: str,
    reference: ResolvedReference,
    provider: RationaleProvider | None,
) -> RationaleResult:
    if not reference.reference_exists:
        return RationaleResult(
            support_rationale="",
            evidence_snippet="",
            confidence="low",
            manual_review_needed=True,
            notes=["Reference could not be resolved."],
        )

    if not reference.abstract_available:
        return RationaleResult(
            support_rationale="",
            evidence_snippet="",
            confidence="low",
            manual_review_needed=True,
            notes=["No abstract text was available for rationale generation."],
        )

    if provider is None:
        return RationaleResult(
            support_rationale="",
            evidence_snippet="",
            confidence="low",
            manual_review_needed=True,
            notes=["No model provider was configured."],
        )

    try:
        return provider.generate_rationale(claim_sentence, reference)
    except ProviderError as error:
        return RationaleResult(
            support_rationale="",
            evidence_snippet="",
            confidence="low",
            manual_review_needed=True,
            notes=[str(error)],
        )
