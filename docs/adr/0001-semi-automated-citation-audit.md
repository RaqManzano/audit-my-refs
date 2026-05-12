# ADR 0001: Semi-Automated Citation Audit

## Status

Accepted

## Decision

The tool will verify reference existence and metadata deterministically against external scholarly APIs, then use a language model only to write a grounded support rationale from retrieved evidence text.

## Rationale

This design separates two different problems:

1. `Does the reference exist and match the citation metadata?`
2. `How does the supplied evidence relate to the manuscript sentence?`

The first problem is well suited to deterministic API-backed resolution. The second problem is useful for model assistance, but should remain constrained to explicit evidence text and human review.

This choice is supported by the literature. Bhattacharyya et al. reported high rates of fabricated and inaccurate references in ChatGPT-generated medical content, which makes unsupported citation verification unsafe to automate purely through an LLM. Chelli et al. similarly found substantial hallucination and reference-accuracy issues in systematic review tasks. These results support a conservative architecture in which models assist review rather than certify correctness.

## Consequences

- Reference verification is API-backed and conservative.
- Ambiguous matches are flagged for manual review.
- The tool explains evidence with a rationale instead of returning a simple true or false label.

## References

- Crossref REST API documentation: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- Europe PMC RESTful API documentation: https://europepmc.org/RestfulWebService
- Bhattacharyya M, Ellis L, Subbian V. High Rates of Fabricated and Inaccurate References in ChatGPT-Generated Medical Content. 2023. https://pmc.ncbi.nlm.nih.gov/articles/PMC10277170/
- Chelli M, et al. Hallucination Rates and Reference Accuracy of ChatGPT and Bard for Systematic Reviews. JMIR. 2024. https://www.jmir.org/2024/1/e53164/
