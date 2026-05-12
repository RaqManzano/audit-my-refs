# audit-my-refs

`audit-my-refs` is a semi-automated citation audit tool for `.qmd` and `.Rmd` manuscripts. It checks whether cited references are real, links citations back to the manuscript source, and generates a grounded support rationale from retrieved abstract text when evidence is available.

This tool assists review. It does not certify that a scientific claim is true, and it does not replace human judgment.

## Why this design

- Reference existence and metadata matching are deterministic and API-backed.
- Support is represented as a rationale, not a binary verdict.
- The model backend is provider-agnostic by design, with local open models through Ollama as the default example path.
- Local PDFs improve traceability, but v1 does not extract evidence text from them.

## Installation with pixi

```bash
pixi install
```

If the manual checks previously showed every live reference as unresolved inside Pixi, that was caused by missing certificate trust configuration in the Pixi Python environment. After pulling the latest changes, rerun `pixi install` once so the CA bundle dependencies are present.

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

## Input conventions

- Manuscript files must be `.qmd` or `.Rmd`.
- In-text citations are expected in `@key` form, including clusters such as `[@key1; @key2]`.
- The bibliography file must be BibTeX.

## Outputs

The tool writes:

- `results.csv`: one row per sentence-citation pair
- `report.qmd`: generated Quarto dashboard source
- `report.html`: the primary interactive review report

Important output columns:

- `manuscript_link`: source manuscript path and line number
- `reference_link`: local PDF path when matched, otherwise an online article record
- `evidence_link`: the online record used as the evidence source in v1
- `support_rationale`: grounded explanation produced only from supplied abstract text

## Limitations

- v1 uses abstract text only for rationale generation.
- Paywalled and unavailable full text limit evidence quality.
- Local PDFs are linked when available, but they are not machine-read in v1.
- Ambiguous metadata matches are flagged for manual review rather than forced into a guess.
- If you run with `--model-provider none`, rationale fields are intentionally skipped and the report will say so explicitly.
- In skipped-model runs, the report should show `not_assessed` rather than treating skipped rationale generation as `low` confidence.
- If `--pdf-dir` is omitted, PDF discovery relies on common Zotero and Mendeley folder conventions and may miss custom library locations.

## Project structure

- `src/ref_audit/parse.py`: manuscript parsing and citation extraction
- `src/ref_audit/bibtex.py`: BibTeX parsing and formatting
- `src/ref_audit/resolve.py`: Crossref, Europe PMC, and local PDF resolution
- `src/ref_audit/providers/`: provider interface plus Ollama and OpenAI backends
- `src/ref_audit/audit.py`: end-to-end orchestration
- `docs/adr/`: design notes and rationale

## Testing

```bash
pixi run test
```

## Manual test

There are now six manual smoke-test modes:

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
- `pixi run manual-test` now uses `examples/readme_demo.qmd` and `examples/readme_demo.bib`, which contain literature references used by the project documentation.
- The repository includes `examples/reference_pdfs/` as a dedicated local-PDF drop folder for smoke tests.
- The dashboard is now HTML-first: `report.qmd` is generated as source and rendered to `report.html` via Quarto.
- If you previously ran an older demo, remove the corresponding `manual_test_output*` directory before rerunning so stale cached API responses do not confuse the results.
- The `manual-test-llm*` tasks now use a running local Ollama instance and a pulled model such as `gemma3:4b`.
- The `manual-test-openai*` tasks require `OPENAI_API_KEY` to be set.
- The `manual-test-ollama*` tasks remain available as explicit aliases for the same local open-model path.
