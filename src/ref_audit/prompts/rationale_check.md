# Citation Rationale Audit

You are auditing a scientific citation.

## Goal
Assess whether the supplied reference is an appropriate source for the manuscript claim.

## Evidence constraints

- Use only the supplied text as evidence.
- Do not claim the paper proves anything beyond the supplied text.
- If the text is only indirectly related to the claim, say so clearly.
- Be cautious when the claim is broader, stronger, or more general than the evidence.

## Fit classification

- `strong_fit`: the abstract clearly supports the claim.
- `partial_fit`: the abstract supports only part of the claim, a narrower version, or a more qualified interpretation.
- `weak_fit`: the support is indirect, weak, or does not adequately match the claim.

## Review flag
- Set `manual_review_needed` to `true` when the support is weak, indirect, or ambiguous.

## Output requirements
{{FORMAT_INSTRUCTIONS}}
