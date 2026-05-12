# ADR 0003: Abstract-First Evidence with Local PDF Links

## Status

Accepted

## Decision

The first version will use abstract text for support rationale generation and will link local PDFs when available, but it will not extract evidence text from PDFs.

## Rationale

Abstract-first evidence is a pragmatic starting point. Abstracts are more consistently available through biomedical APIs such as Europe PMC and PubMed than full text is through publisher pages. Exact snippet extraction from local PDFs would add a separate text-extraction and alignment layer, which would substantially increase implementation complexity and error modes in v1.

Local PDFs still add value because they improve traceability for the reviewer. When a local PDF can be matched, the output should prefer that path as the `reference_link`. If no local file exists, the output should fall back to an online article record, recognizing that users may encounter a paywall.

## Consequences

- `reference_link` and `evidence_link` have distinct meanings.
- v1 is useful for review without over-promising exact full-text anchoring.
- Future work can add PDF text extraction without changing the rest of the pipeline contract.

## References

- Europe PMC RESTful API documentation: https://europepmc.org/RestfulWebService
- OpenAI API models/docs: https://developers.openai.com/api/docs/models
