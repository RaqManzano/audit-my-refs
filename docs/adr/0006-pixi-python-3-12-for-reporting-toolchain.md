# ADR 0006: Pixi Python 3.12 for Reporting Toolchain Stability

## Status

Accepted

## Decision

The Pixi environment for this project will be pinned to Python 3.12.

This environment will include the reporting toolchain needed by the default workflow, including Quarto and Jupyter.

## Rationale

The report-rendering workflow depends on a Jupyter-backed execution path in Quarto. In practice, notebook-related tooling tends to be more fragile on the newest Python releases than the core audit pipeline itself.

Allowing a broad Python range inside Pixi increased the risk of solver failures and incompatible combinations in the reporting stack, especially on `osx-arm64`. Pinning to Python 3.12 is a pragmatic choice that favors reproducibility and environment stability over chasing the newest interpreter release.

This is not a scientific design decision in the same category as the citation-audit architecture, but it is still important enough to record because it affects reproducibility, onboarding, and future maintenance.

## Alternatives Considered

- Allow a broad Python range inside Pixi and rely on the solver to choose a workable environment. This was attempted first, but it increased the chance of solver failures and unstable notebook-stack combinations.
- Keep Quarto/Jupyter outside Pixi and depend on system installs only. Rejected for the default workflow because it weakens reproducibility and onboarding.

## Consequences

- Pixi environments should solve more reliably across supported platforms.
- The Quarto and Jupyter reporting path is less likely to break due to early adoption of a new Python release.
- Python upgrades inside Pixi should be treated as deliberate maintenance work rather than incidental drift.
- The packaging metadata may still allow broader Python compatibility than the Pixi environment used for local development.

## References

- Pixi documentation: https://pixi.sh/latest/
- Quarto documentation: https://quarto.org/
- Jupyter documentation: https://jupyter.org/
