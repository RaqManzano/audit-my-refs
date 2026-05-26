# ADR 0003: Abstract-First Evidence with Local PDF Links

## Status

Accepted

## Decision

The first version will use abstract text for support rationale generation and will link local PDFs when available, but it will not extract evidence text from PDFs. When abstract text is needed, the resolver will prefer Crossref and only fall back to Europe PMC when Crossref did not provide an abstract or could not resolve the reference.

## Rationale

Abstract-first evidence is a pragmatic starting point. The current resolver already uses Crossref for deterministic metadata checks, so reusing Crossref abstract text when it is available keeps the evidence path simpler and avoids unnecessary extra API calls. Europe PMC remains useful as a fallback source, especially for biomedical references where Crossref metadata is incomplete or where abstract enrichment is still needed. Exact snippet extraction from local PDFs would add a separate text-extraction and alignment layer, which would substantially increase implementation complexity and error modes in v1.

Local PDFs still add value because they improve traceability for the reviewer. When a local PDF can be matched, the output should prefer that path as the `reference_link`. If no local file exists, the output should fall back to an online article record, recognizing that users may encounter a paywall.

## Consequences

- `reference_link` and `evidence_link` have distinct meanings.
- v1 is useful for review without over-promising exact full-text anchoring.
- Future work can add PDF text extraction without changing the rest of the pipeline contract.

## References

- Crossref REST API documentation: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- Europe PMC RESTful API documentation: https://europepmc.org/RestfulWebService
- OpenAI API models/docs: https://developers.openai.com/api/docs/models
