from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class CitationMention:
    sentence_id: str
    sentence_text: str
    citation_key: str
    manuscript_path: Path
    section_heading: str
    source_line: int

    @property
    def manuscript_link(self) -> str:
        return f"{self.manuscript_path.resolve()}:{self.source_line}"


@dataclass(slots=True)
class BibEntry:
    entry_type: str
    citation_key: str
    fields: dict[str, str]
    raw_text: str

    def get(self, name: str, default: str = "") -> str:
        return self.fields.get(name.lower(), default)

    @property
    def doi(self) -> str:
        return self.get("doi")

    @property
    def pmid(self) -> str:
        return self.get("pmid")


@dataclass(slots=True)
class ResolvedReference:
    citation_key: str
    reference_exists: bool = False
    metadata_match: bool = False
    resolved_title: str = ""
    resolved_authors: list[str] = field(default_factory=list)
    resolved_year: str = ""
    doi: str = ""
    pmid: str = ""
    abstract_text: str = ""
    record_url: str = ""
    doi_url: str = ""
    local_pdf_path: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def abstract_available(self) -> bool:
        return bool(self.abstract_text.strip())

    @property
    def local_pdf_available(self) -> bool:
        return bool(self.local_pdf_path)

    @property
    def reference_link(self) -> str:
        if self.local_pdf_path:
            return self.local_pdf_path
        if self.record_url:
            return self.record_url
        return self.doi_url

    @property
    def evidence_link(self) -> str:
        if self.record_url:
            return self.record_url
        return self.doi_url


@dataclass(slots=True)
class RationaleResult:
    support_rationale: str = ""
    evidence_snippet: str = ""
    confidence: str = "not_assessed"
    manual_review_needed: bool = True
    rationale_fit: str = "not_assessed"
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AuditRow:
    sentence_id: str
    sentence_text: str
    citation_key: str
    section_heading: str
    source_line: int
    manuscript_link: str
    bib_reference_text: str
    reference_exists: bool
    metadata_match: bool
    legitimacy_status: str
    resolved_title: str
    resolved_authors: str
    resolved_year: str
    doi: str
    pmid: str
    abstract_available: bool
    local_pdf_available: bool
    reference_link: str
    support_rationale: str
    evidence_snippet: str
    evidence_link: str
    confidence: str
    manual_review_needed: bool
    rationale_fit: str
    notes: str

    @property
    def dashboard_status(self) -> str:
        if self.legitimacy_status == "unresolved":
            return "unresolved"
        if self.legitimacy_status == "metadata_review":
            return "metadata_review"
        if self.rationale_fit == "not_assessed":
            return "rationale_skipped"
        if self.manual_review_needed:
            return "evidence_review"
        return "verified"

    def to_csv_row(self) -> dict[str, str]:
        return {
            "sentence_id": self.sentence_id,
            "sentence_text": self.sentence_text,
            "citation_key": self.citation_key,
            "section_heading": self.section_heading,
            "source_line": str(self.source_line),
            "manuscript_link": self.manuscript_link,
            "bib_reference_text": self.bib_reference_text,
            "reference_exists": str(self.reference_exists).lower(),
            "metadata_match": str(self.metadata_match).lower(),
            "legitimacy_status": self.legitimacy_status,
            "resolved_title": self.resolved_title,
            "resolved_authors": self.resolved_authors,
            "resolved_year": self.resolved_year,
            "doi": self.doi,
            "pmid": self.pmid,
            "abstract_available": str(self.abstract_available).lower(),
            "local_pdf_available": str(self.local_pdf_available).lower(),
            "reference_link": self.reference_link,
            "support_rationale": self.support_rationale,
            "evidence_snippet": self.evidence_snippet,
            "evidence_link": self.evidence_link,
            "confidence": self.confidence,
            "manual_review_needed": str(self.manual_review_needed).lower(),
            "rationale_fit": self.rationale_fit,
            "notes": self.notes,
        }
