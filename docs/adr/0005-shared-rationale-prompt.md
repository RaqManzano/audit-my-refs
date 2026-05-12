# ADR 0005: Shared Rationale Prompt Across Providers

## Status

Accepted

## Decision

The scientific instructions used for rationale generation will live in one shared Markdown prompt file that is loaded by all model providers.

Provider implementations may still add backend-specific output-format instructions, but the core scientific guidance must remain shared.

## Rationale

The project supports multiple model backends, including hosted APIs and local open models. If each provider carries its own copy of the rationale prompt, the behavior will drift over time and prompt edits will become harder to review.

A shared prompt file keeps the scientific instruction set consistent across providers and makes prompt editing more transparent. It also fits the broader design goal of keeping provider-specific code focused on transport, authentication, and structured-output handling rather than embedding domain logic separately in each backend.

Using Markdown as the prompt source also makes the prompt easier to inspect and edit outside the provider code itself.

## Alternatives Considered

- Duplicate the rationale prompt inside each provider implementation. This was effectively the initial state, but it makes prompt drift likely and prompt review harder.
- Store prompts directly as Python string constants. Rejected because a Markdown file is easier to inspect and edit as a first-class artifact.

## Consequences

- OpenAI, Ollama, and future providers share one scientific rationale prompt.
- Prompt changes are easier to review and less likely to diverge across backends.
- Provider code remains narrower and easier to maintain.
- Backend-specific output-format requirements still need to be added locally in provider code.

## References

- OpenAI structured outputs guide: https://platform.openai.com/docs/guides/structured-outputs?api-mode=responses&lang=python
- Ollama API documentation: https://github.com/ollama/ollama/blob/main/docs/api.md
