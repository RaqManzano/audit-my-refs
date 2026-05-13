# ADR 0007: ITables for Interactive Citation Table

## Status

Superseded by ADR 0008

## Decision

The default dashboard will use `itables` to render the interactive citation-details table instead of a custom JavaScript filtering implementation.

## Rationale

The project needs an interactive review surface for citation rows, including search, sorting, and filtering. A first implementation used custom JavaScript to manage this behavior directly in the dashboard. While workable, that approach increased the amount of handwritten front-end code and made table behavior a local maintenance responsibility.

`itables` is a Python-native wrapper around DataTables that fits the existing Quarto-plus-Python report architecture well. It provides the required interaction model while reducing custom front-end logic. Since the dashboard is already generated from Python data, using a Python-side table layer is a better fit than maintaining a separate custom filtering script.

This decision keeps the visual layout in Quarto and CSS, but delegates the table interaction model to a purpose-built table library.

## Alternatives Considered

- Keep a fully custom JavaScript filtering layer for the citation table. This was the first implementation and gave more control over the exact UI, but it increased maintenance burden for behavior that a table library already provides.
- Use a static Quarto table with no interactivity. Rejected because citation review benefits materially from search, sorting, and filtering.

## Consequences

- The default dashboard no longer needs custom JavaScript for citation-table filtering.
- The citation table depends on `pandas` and `itables` at report-render time.
- The report remains modular because the surrounding dashboard structure stays template-driven.
- Future templates may still choose a different table layer if needed.

## References

- ITables documentation: https://mwouts.github.io/itables/
- ITables column filters: https://mwouts.github.io/itables/options/column_filters.html
- ITables HTML export: https://mwouts.github.io/itables/apps/html.html
