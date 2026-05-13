# ADR 0008: Built-In JavaScript Citation Review Table

## Status

Accepted

## Decision

The default dashboard will use a built-in JavaScript citation review table instead of `itables`.

The surrounding report remains Quarto-based and template-driven, but the citation table itself is treated as a maintained dashboard component rather than a generic interchangeable widget.

## Rationale

The citation audit workflow is closer to a focused review interface than to a generic dataframe exploration task. In practice, the `itables` approach delivered convenient filtering and sorting, but it pushed the interface toward a conventional data-table presentation that was visually weaker for this report.

A built-in table gives tighter control over column layout, dashboard styling, and review-oriented behaviors such as compact status columns and expandable details. That better matches the intended workflow of checking citations quickly and safely rather than browsing tabular data in the abstract.

This also simplifies the dependency surface by removing `pandas` and `itables` from the default report-render path.

## Alternatives Considered

- Keep `itables` as the citation table engine and add a small custom JavaScript layer on top for row expansion. Rejected because it would still keep the UI anchored to a generic datatable while reintroducing custom JavaScript anyway.
- Return to a fully Python-rendered static table with no interaction. Rejected because the review workflow benefits materially from search, filtering, and expandable detail rows.
- Keep the earlier fully custom JavaScript table with more ambitious custom controls. Partly accepted in spirit, but the current implementation aims to keep the behavior focused and maintainable rather than rebuilding a complex mini front-end.

## Consequences

- The default dashboard now owns its citation review interaction model directly.
- The dependency surface for report rendering is smaller.
- Template customization remains available, but the default citation table should be treated as a built-in component rather than a generic swappable table engine.
- Future table features such as detail expansion or richer row annotations can be added without working around a third-party table widget.
