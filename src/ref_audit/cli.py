from __future__ import annotations

import argparse
from pathlib import Path

from ref_audit.audit import AuditConfig, AuditPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audit-my-refs",
        description="Audit manuscript citations against a BibTeX file.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Run a citation audit.")
    audit_parser.add_argument("--manuscript", required=True, type=Path, help="Path to a .qmd or .Rmd manuscript.")
    audit_parser.add_argument("--bib", required=True, type=Path, help="Path to a BibTeX bibliography file.")
    audit_parser.add_argument(
        "--out-dir",
        required=True,
        type=Path,
        help="Directory for results.csv, report_data.json, report.qmd, and report.html.",
    )
    audit_parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=None,
        help="Optional directory containing local reference PDFs. If omitted, common Zotero and Mendeley folders are searched.",
    )
    audit_parser.add_argument(
        "--model-provider",
        default="openai",
        help="Model backend to use. Supported: openai, ollama, none.",
    )
    audit_parser.add_argument("--model-name", default="gpt-5.4-mini", help="Model name for the selected provider.")
    audit_parser.add_argument(
        "--model-timeout",
        type=int,
        default=180,
        help="HTTP timeout in seconds for model provider requests. Increase this for slower local models.",
    )
    audit_parser.add_argument(
        "--report-template",
        type=Path,
        default=None,
        help="Optional path to a custom Quarto report template (.qmd).",
    )
    audit_parser.add_argument("--cache-dir", type=Path, default=None, help="Optional cache directory for API responses.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "audit":
        parser.error("Unknown command.")

    config = AuditConfig(
        manuscript_path=args.manuscript,
        bib_path=args.bib,
        out_dir=args.out_dir,
        pdf_dir=args.pdf_dir,
        model_provider=args.model_provider,
        model_name=args.model_name,
        cache_dir=args.cache_dir,
        model_timeout=args.model_timeout,
        report_template=args.report_template,
    )
    AuditPipeline(config).run()
    return 0
