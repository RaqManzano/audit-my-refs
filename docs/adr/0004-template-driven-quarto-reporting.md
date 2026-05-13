# ADR 0004: Template-Driven Quarto Reporting

## Status

Accepted

## Decision

The reporting layer will be split into two parts:

1. Python will produce structured audit outputs such as `results.csv` and `report_data.json`.
2. Quarto templates will consume that structured data to render the human-facing report.

The default report will be bundled with the project, but users may supply their own Quarto template. The default dashboard includes a maintained built-in citation review table component, and template customization is therefore strongest at the page/layout level rather than at the table-engine level.

## Rationale

The original report generation path mixed presentation decisions directly into Python. That made the output harder to redesign, harder for users to customize, and more tightly coupled to the audit pipeline than necessary.

A template-driven approach keeps the audit logic responsible for data production and classification, while leaving layout, styling, and interaction to Quarto, CSS, and JavaScript. This separation is more modular and better aligned with the project goal of allowing future customization without destabilizing core citation-audit logic.

It also supports a more realistic workflow for users who want to adapt the report to different contexts, such as thesis review, manuscript screening, or institute-specific branding.

## Alternatives Considered

- Keep report generation fully inside Python with hardcoded HTML assembly. Rejected because it couples presentation changes too tightly to pipeline code.
- Keep a Quarto template but rely on more notebook-style parameter passing and execution state. Rejected because the resulting path was more brittle than direct template substitution for this project.

## Consequences

- Report generation is more modular and easier to maintain.
- Users can provide their own Quarto templates without changing the audit pipeline, but the built-in citation review table remains the primary maintained interaction model.
- The default dashboard can evolve visually without forcing changes to the underlying audit logic.
- Bundled visual assets should be documented transparently when they come from third-party open-source sources; the default question-card SVG icons are taken from Tabler Icons under the MIT license.
- The output contract now includes a structured intermediate artifact, `report_data.json`, in addition to the final `report.html`.

## References

- Quarto documentation: https://quarto.org/
