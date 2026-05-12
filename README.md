# audit-my-refs

`audit-my-refs` is a semi-automated citation audit tool for `.qmd` and `.Rmd` manuscripts. It checks whether cited references are real, links citations back to the manuscript source, and generates a grounded support rationale from retrieved abstract text when evidence is available.

This tool assists review. It does not certify that a scientific claim is true, and it does not replace human judgment.

## Why this design

- Reference existence and metadata matching are deterministic and API-backed.
- Support is represented as a rationale, not a binary verdict.
- The model backend is provider-agnostic by design, even though the first implementation targets the OpenAI Responses API.
- Local PDFs improve traceability, but v1 does not extract evidence text from them.

## Installation with pixi

```bash
pixi install
```

If you want model-generated rationales with the OpenAI backend, set:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

## Usage

```bash
audit-my-refs audit \
  --manuscript draft.qmd \
  --bib references.bib \
  --pdf-dir refs_pdfs/ \
  --out-dir output/ \
  --model-provider openai \
  --model-name gpt-5.4-mini
```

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
- `report.md`: a readable summary of unresolved references, evidence availability, and manual-review flags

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

## Project structure

- `src/ref_audit/parse.py`: manuscript parsing and citation extraction
- `src/ref_audit/bibtex.py`: BibTeX parsing and formatting
- `src/ref_audit/resolve.py`: Crossref, Europe PMC, and local PDF resolution
- `src/ref_audit/providers/`: provider interface and OpenAI backend
- `src/ref_audit/audit.py`: end-to-end orchestration
- `docs/adr/`: design notes and rationale

## Testing

```bash
pixi run test
```

## Manual test

Run the built-in deterministic sample:

```bash
pixi run manual-test
```

This writes:

- `manual_test_output/results.csv`
- `manual_test_output/report.md`

To test local PDF matching:

```bash
mkdir -p test_pdfs
touch test_pdfs/smith2020.pdf
pixi run manual-test-pdf
```
