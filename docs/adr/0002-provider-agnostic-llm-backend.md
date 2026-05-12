# ADR 0002: Provider-Agnostic LLM Backend

## Status

Accepted

## Decision

Model-generated support rationales will be implemented behind a narrow provider interface. The first backend will call the OpenAI Responses API, but the audit pipeline will depend only on a `generate_rationale(claim_sentence, reference)` contract.

## Rationale

The citation-audit workflow should not be tightly coupled to a single hosted model vendor. A provider abstraction keeps the parsing, resolution, and reporting pipeline stable while allowing future backends such as Anthropic, OpenAI-compatible local servers, or local open-weight inference stacks.

This is especially useful because official SDK support differs across ecosystems. The OpenAI API itself is accessible over standard HTTP, while other providers may be used through their own APIs or through compatible gateways. By making the provider boundary explicit, backend substitution does not require redesigning the rest of the tool.

## Consequences

- The provider boundary can be mocked in tests.
- Backend-specific credentials and request formats stay isolated.
- Future expansion to other hosted or local models becomes a local change rather than a system-wide rewrite.

## References

- OpenAI API reference: https://platform.openai.com/docs/api-reference?lang=curl
- OpenAI Responses API reference: https://platform.openai.com/docs/api-reference/responses/retrieve
- OpenAI structured outputs guide: https://platform.openai.com/docs/guides/structured-outputs?api-mode=responses&lang=python
