# audit-my-refs

[![tests](https://github.com/RaqManzano/audit-my-refs/actions/workflows/tests.yml/badge.svg)](https://github.com/RaqManzano/audit-my-refs/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT) [![Pixi](https://img.shields.io/badge/managed%20with-pixi-6D28D9)](https://pixi.sh)

Citation checking is often tedious and skipped, even though nowadays it is one of the clearest places where weak or AI-assisted misuse of references can show up in writing.`audit-my-refs` is an AI-assisted citation-audit tool for `.qmd` and `.Rmd` manuscripts. It was built to check whether references in scientific writing are appropriate for the claims they support (and if they are actually real).

It links claims from a machine-readable manuscript (markdown-style) to entries in a `.bib` file, verifies references against scholarly databases such as `Crossref`, checks for local PDFs in common citation-manager folders, and otherwise retrieves abstracts from `Crossref` or `Europe PMC`. It then sends the relevant evidence to the chosen LLM, currently tested with `Ollama` and `gemma3:4b`, and produces a report auditing the manuscript’s references.

**The tool is meant to support review, not replace it.** Authors still should still perform their role and check their job is up to standards.

Developed with the help of OpenAI Codex.


## Installation with pixi

```bash
pixi install
```

If the manual checks previously showed every live reference as unresolved inside Pixi, that was caused by missing certificate trust configuration in the Pixi Python environment. After pulling the latest changes, rerun `pixi install` once so the CA bundle dependencies are present.

The Pixi environment now also includes `quarto` and `jupyter`, so the bundled dashboard template can be rendered without relying on separate system installs.

Pixi is pinned to `Python 3.12` for environment stability, mainly because the Jupyter-backed report rendering stack is more reliable there than on very new Python releases.

## Runtime dependencies

- `OpenAI` is not a system-installed runtime for this project; the tool talks to the OpenAI API over HTTP and requires network access plus `OPENAI_API_KEY`.
- `Ollama` is an external local runtime. The audit tool can call a running Ollama server from the Pixi-managed Python environment, but Ollama itself and the model weights are not installed or managed by Pixi.
- `Quarto` and `Jupyter` are included in the Pixi environment for report rendering.

For a local no-API-cost model backend, install Ollama and pull a model such as:

```bash
ollama pull gemma3:4b
```

## Usage

```bash
audit-my-refs audit \
  --manuscript draft.qmd \
  --bib references.bib \
  --out-dir output/ \
  --model-provider ollama \
  --model-name gemma3:4b \
  --model-timeout 180
```

To use your own Quarto report template:

```bash
audit-my-refs audit \
  --manuscript draft.qmd \
  --bib references.bib \
  --out-dir output/ \
  --report-template path/to/custom_report.qmd
```

Custom report templates can read the generated JSON by including the placeholder `__REPORT_DATA_PATH__` in the template source. The tool replaces that placeholder with the concrete `report_data.json` path before rendering. In practice, the built-in interactive citation review table is maintained as part of the default dashboard rather than a generic swappable widget layer.

If `--pdf-dir` is omitted, the tool will try common local-library roots first:

- `$HOME/Zotero/storage`
- `$HOME/Documents/Zotero/storage`
- `$HOME/Mendeley Desktop`
- `$HOME/Documents/Mendeley Desktop`

To skip rationale generation and only run deterministic verification:

```bash
audit-my-refs audit \
  --manuscript draft.qmd \
  --bib references.bib \
  --out-dir output/ \
  --model-provider none
```

The CLI prints timed progress messages for the main audit stages, including manuscript parsing, bibliography loading, metadata resolution, rationale generation, CSV writing, and report rendering.

## Input conventions

- Manuscript files must be `.qmd` or `.Rmd`.
- In-text citations are expected in `@key` form, including clusters such as `[@key1; @key2]`.
- The bibliography file must be BibTeX.

## Outputs

The tool writes:

- `results.csv`: one row per sentence-citation pair
- `report_data.json`: structured data for Quarto templates
- `report.qmd`: generated report template source used for the run
- `report.html`: the primary interactive review report, with the default dashboard surfacing run metadata such as the manuscript, bibliography, rationale model, and analysis date in the header

Important output columns now include:

- `legitimacy_status`: `legitimate`, `metadata_review`, or `unresolved`
- `rationale_fit`: `strong_fit`, `partial_fit`, `weak_fit`, or `not_assessed`
- `manuscript_link`: source manuscript path and line number
- `reference_link`: local PDF path when matched, otherwise an online article record
- `evidence_link`: the online record used as the evidence source in v1
- `support_rationale`: grounded explanation produced only from supplied abstract text

## Limitations

- v1 uses abstract text only for rationale generation, preferring Crossref abstracts and falling back to Europe PMC when needed.
- The tool helps shortlist citations for review; it does not certify that a claim is correct or that a source has been interpreted properly.
- Paywalled and unavailable full text limit evidence quality.
- Local PDFs are linked when available, but they are not machine-read in v1.
- Ambiguous metadata matches are flagged for manual review rather than forced into a guess.
- If you run with `--model-provider none`, fit-related report panels should appear inactive rather than implying a poor result.
- If `--pdf-dir` is omitted, PDF discovery relies on common Zotero and Mendeley folder conventions and may miss custom library locations.

## Project structure

- `src/ref_audit/parse.py`: manuscript parsing and citation extraction
- `src/ref_audit/bibtex.py`: BibTeX parsing and formatting
- `src/ref_audit/resolve.py`: Crossref, Europe PMC, and local PDF resolution
- `src/ref_audit/providers/`: provider interface plus Ollama and OpenAI backends
- `src/ref_audit/dashboard_template.py`: helper functions used by the bundled Quarto template
- `src/ref_audit/templates/`: bundled default Quarto template and its dashboard assets, including the built-in table script

## Bundled dashboard assets

- The default dashboard includes bundled SVG icons for the top question cards.
- These icons were taken from `Tabler Icons`, which are open source and distributed under the `MIT` license.
- The current bundled files are `src/ref_audit/templates/icon-legitimacy.svg`, `src/ref_audit/templates/icon-rationale.svg`, and `src/ref_audit/templates/icon-key-metrics.svg`.
- This is documented explicitly to keep the report assets transparent and attributable.

## Testing

Run the unit test suite locally with:

```bash
pixi run test
```

A GitHub Actions workflow is also included at `.github/workflows/tests.yml`. It uses Pixi in CI and currently runs:

- `pixi run test`
- `pixi run manual-test-pdf`


## Manual test

There are now eight manual smoke-test modes:

- `pixi run manual-test`: deterministic reference resolution only
- `pixi run manual-test-pdf`: deterministic resolution plus local PDF linking
- `pixi run manual-test-llm`: resolution plus local Ollama rationale generation using an open model
- `pixi run manual-test-llm-pdf`: resolution, local Ollama rationale generation, and local PDF linking
- `pixi run manual-test-openai`: resolution plus OpenAI rationale generation
- `pixi run manual-test-openai-pdf`: resolution, OpenAI rationale generation, and local PDF linking
- `pixi run manual-test-ollama`: resolution plus local Ollama rationale generation
- `pixi run manual-test-ollama-pdf`: resolution, local Ollama rationale generation, and local PDF linking

Run the built-in deterministic sample:

```bash
pixi run manual-test
```

This writes:

- `manual_test_output/results.csv`
- `manual_test_output/report_data.json`
- `manual_test_output/report.qmd`
- `manual_test_output/report.html`

To test local PDF matching, place PDFs in [examples/reference_pdfs/README.md](examples/reference_pdfs/README.md):

```bash
touch examples/reference_pdfs/bhattacharyya2023.pdf
pixi run manual-test-pdf
```

To test the default LLM-backed rationale path with a local open model:

```bash
ollama pull gemma3:4b
pixi run manual-test-llm
```

If Ollama is slow on the first run, retry with a longer timeout:

```bash
audit-my-refs audit --manuscript examples/readme_demo.qmd --bib examples/readme_demo.bib --out-dir manual_test_output_llm --model-provider ollama --model-name gemma3:4b --model-timeout 300
```

To test LLM plus local PDF linking together:

```bash
touch examples/reference_pdfs/bhattacharyya2023.pdf
ollama pull gemma3:4b
pixi run manual-test-llm-pdf
```

To test the explicit OpenAI-backed path instead:

```bash
export OPENAI_API_KEY="your_api_key_here"
pixi run manual-test-openai
```

To test OpenAI plus local PDF linking together:

```bash
export OPENAI_API_KEY="your_api_key_here"
pixi run manual-test-openai-pdf
```

The older Ollama-specific aliases still work if you prefer the explicit provider name:

```bash
pixi run manual-test-ollama
pixi run manual-test-ollama-pdf
```

Expected output directories:

- `manual_test_output/`
- `manual_test_output_pdf/`
- `manual_test_output_llm/`
- `manual_test_output_llm_pdf/`
- `manual_test_output_openai/`
- `manual_test_output_openai_pdf/`
- `manual_test_output_ollama/`
- `manual_test_output_ollama_pdf/`

Important note:

- `tests/fixtures/` contains mocked-test data and is not meant to be a realistic live API demo.
- `pixi run manual-test` uses `examples/readme_demo.qmd` and `examples/readme_demo.bib`, which contain literature references used by the project documentation.
- The demo manuscript intentionally includes one over-claimed sentence for `@chelli2024`, so LLM-backed runs should surface at least one weak or review-needed rationale-fit example.
- The repository includes `examples/reference_pdfs/` as a dedicated local-PDF drop folder for smoke tests.
- The dashboard is now template-driven: Python writes `report_data.json`, and Quarto renders the HTML from a bundled or custom template.
- The default citation review table is a built-in JavaScript component rather than an external table widget, so the default dashboard behavior is intentionally more opinionated than a generic data table.
- If you previously ran an older demo, remove the corresponding `manual_test_output*` directory before rerunning so stale cached API responses do not confuse the results.
- The `manual-test-llm*` tasks now use a running local Ollama instance and a pulled model such as `gemma3:4b`.
- The `manual-test-openai*` tasks require `OPENAI_API_KEY` to be set.
- The `manual-test-ollama*` tasks remain available as explicit aliases for the same local open-model path.
