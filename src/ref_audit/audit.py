from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ref_audit.bibtex import format_bib_reference, parse_bibtex_file
from ref_audit.cache import FileCache
from ref_audit.models import AuditRow, BibEntry, CitationMention, RationaleResult, ResolvedReference
from ref_audit.parse import parse_manuscript
from ref_audit.reason import build_rationale
from ref_audit.report import write_report, write_results_csv
from ref_audit.resolve import CrossrefClient, EuropePMCClient, MetadataResolver, PdfMatcher
from ref_audit.http import JsonHttpClient
from ref_audit.providers import (
    DisabledRationaleProvider,
    OllamaProvider,
    OpenAIResponsesProvider,
    ProviderError,
    RationaleProvider,
)


@dataclass(slots=True)
class AuditConfig:
    manuscript_path: Path
    bib_path: Path
    out_dir: Path
    pdf_dir: Path | None = None
    model_provider: str = "openai"
    model_name: str = "gpt-5.4-mini"
    cache_dir: Path | None = None
    model_timeout: int = 180
    report_template: Path | None = None


class AuditPipeline:
    def __init__(
        self,
        config: AuditConfig,
        resolver: MetadataResolver | None = None,
        provider: RationaleProvider | None = None,
    ) -> None:
        self.config = config
        self.cache = FileCache(config.cache_dir or (config.out_dir / ".cache"))
        self.resolver = resolver or self._build_resolver()
        self.provider = provider if provider is not None else self._build_provider()

    def run(self) -> list[AuditRow]:
        mentions = parse_manuscript(self.config.manuscript_path)
        bib_entries = parse_bibtex_file(self.config.bib_path)
        rows: list[AuditRow] = []

        for mention in mentions:
            entry = bib_entries.get(mention.citation_key)
            if entry is None:
                rows.append(self._row_for_missing_entry(mention))
                continue

            resolved = self.resolver.resolve_entry(mention.citation_key, entry)
            rationale = build_rationale(mention.sentence_text, resolved, self.provider)
            rows.append(self._build_row(mention, entry, resolved, rationale))

        write_results_csv(rows, self.config.out_dir / "results.csv")
        write_report(
            rows,
            self.config.manuscript_path,
            self.config.bib_path,
            self.config.out_dir / "report.qmd",
            template_path=self.config.report_template,
            rationale_evaluation_active=self._rationale_evaluation_active(),
            model_provider=self.config.model_provider,
            model_name=self.config.model_name,
        )
        return rows

    def _build_resolver(self) -> MetadataResolver:
        http_client = JsonHttpClient(cache=self.cache)
        return MetadataResolver(
            crossref=CrossrefClient(http_client=http_client),
            europe_pmc=EuropePMCClient(http_client=http_client),
            pdf_matcher=PdfMatcher(self.config.pdf_dir),
        )

    def _build_provider(self) -> RationaleProvider | None:
        provider_name = self.config.model_provider.lower()
        if provider_name == "none":
            return DisabledRationaleProvider(
                "Rationale generation was skipped because --model-provider none was used."
            )
        if provider_name == "openai":
            try:
                return OpenAIResponsesProvider(
                    model_name=self.config.model_name,
                    http_client=JsonHttpClient(cache=self.cache, timeout=self.config.model_timeout),
                )
            except ProviderError:
                return DisabledRationaleProvider(
                    "OpenAI rationale generation is unavailable. Set OPENAI_API_KEY or use --model-provider none."
                )
        if provider_name == "ollama":
            return OllamaProvider(
                model_name=self.config.model_name,
                http_client=JsonHttpClient(timeout=self.config.model_timeout),
            )
        raise ValueError(f"Unsupported model provider: {self.config.model_provider}")

    def _rationale_evaluation_active(self) -> bool:
        return not isinstance(self.provider, DisabledRationaleProvider)

    def _row_for_missing_entry(self, mention: CitationMention) -> AuditRow:
        return AuditRow(
            sentence_id=mention.sentence_id,
            sentence_text=mention.sentence_text,
            citation_key=mention.citation_key,
            section_heading=mention.section_heading,
            source_line=mention.source_line,
            manuscript_link=mention.manuscript_link,
            bib_reference_text="",
            reference_exists=False,
            metadata_match=False,
            legitimacy_status="unresolved",
            resolved_title="",
            resolved_authors="",
            resolved_year="",
            doi="",
            pmid="",
            abstract_available=False,
            local_pdf_available=False,
            reference_link="",
            support_rationale="",
            evidence_snippet="",
            evidence_link="",
            confidence="not_assessed",
            manual_review_needed=True,
            rationale_fit="not_assessed",
            notes="Citation key not found in the bibliography file.",
        )

    def _build_row(
        self,
        mention: CitationMention,
        entry: BibEntry,
        resolved: ResolvedReference,
        rationale: RationaleResult,
    ) -> AuditRow:
        notes = list(resolved.notes) + list(rationale.notes)
        legitimacy_status = _derive_legitimacy_status(resolved)
        return AuditRow(
            sentence_id=mention.sentence_id,
            sentence_text=mention.sentence_text,
            citation_key=mention.citation_key,
            section_heading=mention.section_heading,
            source_line=mention.source_line,
            manuscript_link=mention.manuscript_link,
            bib_reference_text=format_bib_reference(entry),
            reference_exists=resolved.reference_exists,
            metadata_match=resolved.metadata_match,
            legitimacy_status=legitimacy_status,
            resolved_title=resolved.resolved_title,
            resolved_authors="; ".join(resolved.resolved_authors),
            resolved_year=resolved.resolved_year,
            doi=resolved.doi or entry.doi,
            pmid=resolved.pmid or entry.pmid,
            abstract_available=resolved.abstract_available,
            local_pdf_available=resolved.local_pdf_available,
            reference_link=resolved.reference_link,
            support_rationale=rationale.support_rationale,
            evidence_snippet=rationale.evidence_snippet,
            evidence_link=resolved.evidence_link,
            confidence=rationale.confidence,
            manual_review_needed=rationale.manual_review_needed or legitimacy_status != "legitimate",
            rationale_fit=rationale.rationale_fit,
            notes=" ".join(note.strip() for note in notes if note.strip()),
        )


def _derive_legitimacy_status(resolved: ResolvedReference) -> str:
    if resolved.reference_exists and resolved.metadata_match:
        return "legitimate"
    if resolved.reference_exists:
        return "metadata_review"
    return "unresolved"
