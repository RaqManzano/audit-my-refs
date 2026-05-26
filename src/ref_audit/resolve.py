from __future__ import annotations

import difflib
import html
import re
from pathlib import Path
from typing import Callable

from ref_audit.http import JsonHttpClient
from ref_audit.models import BibEntry, ResolvedReference
from ref_audit.progress import ProgressLogger


def normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def normalize_compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def first_author_last_name(author_field: str) -> str:
    first_author = author_field.split(" and ")[0].strip()
    if "," in first_author:
        return normalize_text(first_author.split(",", 1)[0])
    parts = first_author.split()
    if len(parts) >= 2 and re.fullmatch(r"[A-Za-z.]+", parts[-1]) and len(parts[-1].replace(".", "")) <= 3:
        return normalize_text(parts[0])
    return normalize_text(parts[-1] if parts else "")


def authors_from_entry(entry: BibEntry) -> list[str]:
    author_field = entry.get("author")
    if not author_field:
        return []
    return [part.strip() for part in author_field.split(" and ") if part.strip()]


def split_author_string(author_text: str) -> list[str]:
    cleaned = re.sub(r"\bet al\.?$", "", author_text).strip().strip(";")
    if not cleaned:
        return []
    if ";" in cleaned:
        return [part.strip() for part in cleaned.split(";") if part.strip()]
    return [part.strip() for part in cleaned.split(" and ") if part.strip()]


def clean_crossref_abstract(value: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", value)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def discover_default_pdf_dirs(home: Path | None = None) -> list[Path]:
    base = home or Path.home()
    candidates = [
        base / "Zotero" / "storage",
        base / "Documents" / "Zotero" / "storage",
        base / "Mendeley Desktop",
        base / "Documents" / "Mendeley Desktop",
    ]
    return [path for path in candidates if path.exists() and path.is_dir()]


class CrossrefClient:
    def __init__(self, http_client: JsonHttpClient | None = None) -> None:
        self.http_client = http_client or JsonHttpClient()
        self.base_url = "https://api.crossref.org/works"

    def lookup_doi(self, doi: str) -> dict | None:
        from urllib.parse import quote

        normalized = doi.strip()
        if not normalized:
            return None
        try:
            payload = self.http_client.get_json(f"{self.base_url}/{quote(normalized, safe='')}")
        except Exception:
            return None
        return payload.get("message")

    def search(self, title: str, author: str, year: str, rows: int = 5) -> list[dict]:
        params = {"query.title": title, "rows": str(rows)}
        if author:
            params["query.author"] = author
        if year:
            params["filter"] = f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"
        try:
            payload = self.http_client.get_json(self.base_url, params=params)
        except Exception:
            return []
        return payload.get("message", {}).get("items", [])


class EuropePMCClient:
    def __init__(self, http_client: JsonHttpClient | None = None) -> None:
        self.http_client = http_client or JsonHttpClient()
        self.base_url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def enrich(self, doi: str = "", pmid: str = "", title: str = "") -> dict | None:
        query = ""
        if doi:
            query = f'DOI:"{doi}"'
        elif pmid:
            query = f'EXT_ID:{pmid}'
        elif title:
            query = f'TITLE:"{title}"'
        if not query:
            return None

        params = {"query": query, "format": "json", "pageSize": "1", "resultType": "core"}
        try:
            payload = self.http_client.get_json(self.base_url, params=params)
        except Exception:
            return None
        results = payload.get("resultList", {}).get("result", [])
        return results[0] if results else None


class PdfMatcher:
    def __init__(self, pdf_dir: Path | None, search_dirs: list[Path] | None = None, home: Path | None = None) -> None:
        self.pdf_dir = pdf_dir
        if search_dirs is not None:
            self.search_dirs = [path for path in search_dirs if path.exists() and path.is_dir()]
        elif pdf_dir and pdf_dir.exists():
            self.search_dirs = [pdf_dir]
        else:
            self.search_dirs = discover_default_pdf_dirs(home)

        self.pdf_paths: list[Path] = []
        for search_dir in self.search_dirs:
            self.pdf_paths.extend(search_dir.rglob("*.pdf"))

    def match(self, citation_key: str, entry: BibEntry, resolved: ResolvedReference) -> str:
        if not self.pdf_paths:
            return ""

        doi_token = normalize_compact(resolved.doi or entry.doi)
        pmid_token = normalize_compact(resolved.pmid or entry.pmid)
        key_token = normalize_compact(citation_key)
        title_token = normalize_compact(resolved.resolved_title or entry.get("title"))

        for pdf_path in self.pdf_paths:
            stem = normalize_compact(pdf_path.stem)
            if doi_token and doi_token in stem:
                return str(pdf_path.resolve())
            if pmid_token and pmid_token in stem:
                return str(pdf_path.resolve())
            if key_token and key_token == stem:
                return str(pdf_path.resolve())

        best_match = ""
        best_score = 0.0
        for pdf_path in self.pdf_paths:
            score = difflib.SequenceMatcher(None, title_token, normalize_compact(pdf_path.stem)).ratio()
            if score > best_score:
                best_score = score
                best_match = str(pdf_path.resolve())
        if best_score >= 0.75:
            return best_match
        return ""


class MetadataResolver:
    def __init__(
        self,
        crossref: CrossrefClient | None = None,
        europe_pmc: EuropePMCClient | None = None,
        pdf_matcher: PdfMatcher | None = None,
        logger: ProgressLogger | None = None,
        enable_evidence_enrichment: bool = True,
    ) -> None:
        self.crossref = crossref or CrossrefClient()
        self.europe_pmc = europe_pmc or EuropePMCClient()
        self.pdf_matcher = pdf_matcher or PdfMatcher(None)
        self.logger = logger
        self.enable_evidence_enrichment = enable_evidence_enrichment

    def resolve_entry(self, citation_key: str, entry: BibEntry) -> ResolvedReference:
        if entry.doi:
            started = self._start_step(citation_key, "checking Crossref DOI")
            work = self.crossref.lookup_doi(entry.doi)
            self._finish_step(citation_key, "checking Crossref DOI", started, "match" if work else "no match")
            if work:
                resolved = self._from_crossref(citation_key, entry, work)
                resolved.metadata_match = self._metadata_match(entry, resolved)
                self._maybe_enrich(citation_key, resolved, entry)
                self._match_pdf(citation_key, entry, resolved)
                return resolved

        started = self._start_step(citation_key, "searching Crossref")
        candidates = self.crossref.search(
            title=entry.get("title"),
            author=entry.get("author"),
            year=entry.get("year"),
            rows=5,
        )
        self._finish_step(citation_key, "searching Crossref", started, f"{len(candidates)} candidate(s)")
        if not candidates:
            started = self._start_step(citation_key, "checking Europe PMC direct fallback")
            europe_pmc_resolved = self._resolve_from_europe_pmc(citation_key, entry)
            self._finish_step(
                citation_key,
                "checking Europe PMC direct fallback",
                started,
                "match" if europe_pmc_resolved else "no match",
            )
            if europe_pmc_resolved:
                self._match_pdf(citation_key, entry, europe_pmc_resolved)
                return europe_pmc_resolved

            resolved = ResolvedReference(citation_key=citation_key, notes=["No Crossref match found."])
            self._match_pdf(citation_key, entry, resolved)
            return resolved

        if entry.doi:
            doi_match = self._match_by_doi(entry.doi, candidates)
            if doi_match:
                resolved = self._from_crossref(citation_key, entry, doi_match)
                resolved.metadata_match = self._metadata_match(entry, resolved)
                self._maybe_enrich(citation_key, resolved, entry)
                self._match_pdf(citation_key, entry, resolved)
                return resolved

        exact_match = self._match_by_exact_metadata(entry, candidates)
        if exact_match:
            resolved = self._from_crossref(citation_key, entry, exact_match)
            resolved.metadata_match = self._metadata_match(entry, resolved)
            self._maybe_enrich(citation_key, resolved, entry)
            self._match_pdf(citation_key, entry, resolved)
            return resolved

        scored_candidates = [(self._score_candidate(entry, candidate), candidate) for candidate in candidates]
        scored_candidates.sort(key=lambda item: item[0], reverse=True)
        top_score, top_candidate = scored_candidates[0]
        second_score = scored_candidates[1][0] if len(scored_candidates) > 1 else 0.0
        if top_score < 0.7 or second_score >= top_score - 0.03:
            resolved = ResolvedReference(citation_key=citation_key, notes=["Reference resolution was ambiguous."])
            self._match_pdf(citation_key, entry, resolved)
            return resolved

        resolved = self._from_crossref(citation_key, entry, top_candidate)
        resolved.metadata_match = self._metadata_match(entry, resolved)
        self._maybe_enrich(citation_key, resolved, entry)
        self._match_pdf(citation_key, entry, resolved)
        return resolved

    def _resolve_from_europe_pmc(self, citation_key: str, entry: BibEntry) -> ResolvedReference | None:
        record = self.europe_pmc.enrich(doi=entry.doi, pmid=entry.pmid, title=entry.get("title"))
        if not record:
            return None

        resolved = self._from_europe_pmc(citation_key, entry, record)
        resolved.metadata_match = self._metadata_match(entry, resolved)
        return resolved

    def _maybe_enrich(self, citation_key: str, resolved: ResolvedReference, entry: BibEntry) -> None:
        if not self.enable_evidence_enrichment or resolved.abstract_available:
            return
        started = self._start_step(citation_key, "checking Europe PMC enrichment")
        self._enrich(resolved, entry)
        detail = "abstract found" if resolved.abstract_available else "no abstract"
        self._finish_step(citation_key, "checking Europe PMC enrichment", started, detail)

    def _match_pdf(self, citation_key: str, entry: BibEntry, resolved: ResolvedReference) -> None:
        started = self._start_step(citation_key, "checking local PDFs")
        resolved.local_pdf_path = self.pdf_matcher.match(citation_key, entry, resolved)
        self._finish_step(citation_key, "checking local PDFs", started, "matched" if resolved.local_pdf_path else "no match")

    def _start_step(self, citation_key: str, label: str) -> float | None:
        if self.logger is None:
            return None
        return self.logger.start(f"  - {citation_key}: {label} ...")

    def _finish_step(self, citation_key: str, label: str, started_at: float | None, detail: str = "") -> None:
        if self.logger is None or started_at is None:
            return
        self.logger.done(f"  - {citation_key}: {label} ...", started_at, detail)

    def _match_by_doi(self, doi: str, candidates: list[dict]) -> dict | None:
        normalized_doi = doi.strip().lower()
        for candidate in candidates:
            candidate_doi = str(candidate.get("DOI", "")).strip().lower()
            if candidate_doi and candidate_doi == normalized_doi:
                return candidate
        return None

    def _match_by_exact_metadata(self, entry: BibEntry, candidates: list[dict]) -> dict | None:
        entry_title = normalize_text(entry.get("title"))
        entry_author = first_author_last_name(entry.get("author"))
        entry_year = entry.get("year")
        exact_matches: list[dict] = []

        for candidate in candidates:
            candidate_title = normalize_text((candidate.get("title") or [""])[0])
            candidate_author = ""
            if candidate.get("author"):
                candidate_author = normalize_text(candidate["author"][0].get("family", ""))

            candidate_year = ""
            issued = candidate.get("issued", {}).get("date-parts", [])
            if issued and issued[0]:
                candidate_year = str(issued[0][0])

            if entry_title and candidate_title == entry_title and candidate_author == entry_author and candidate_year == entry_year:
                exact_matches.append(candidate)

        if len(exact_matches) == 1:
            return exact_matches[0]
        return None

    def _enrich(self, resolved: ResolvedReference, entry: BibEntry) -> None:
        record = self.europe_pmc.enrich(doi=resolved.doi or entry.doi, pmid=resolved.pmid or entry.pmid, title=resolved.resolved_title)
        if not record:
            return

        resolved.pmid = resolved.pmid or str(record.get("pmid", "")).strip()
        abstract = str(record.get("abstractText", "") or "").strip()
        if abstract and len(abstract) > len(resolved.abstract_text):
            resolved.abstract_text = abstract

        if record.get("pmcid"):
            resolved.record_url = f"https://europepmc.org/article/PMC/{record['pmcid']}"
        elif resolved.pmid:
            resolved.record_url = f"https://pubmed.ncbi.nlm.nih.gov/{resolved.pmid}/"
        elif resolved.doi:
            resolved.record_url = f"https://doi.org/{resolved.doi}"

    def _from_crossref(self, citation_key: str, entry: BibEntry, work: dict) -> ResolvedReference:
        title = ""
        titles = work.get("title", [])
        if titles:
            title = titles[0]
        authors = []
        for author in work.get("author", []):
            given = author.get("given", "").strip()
            family = author.get("family", "").strip()
            full_name = " ".join(part for part in [given, family] if part)
            if full_name:
                authors.append(full_name)

        year = ""
        issued = work.get("issued", {}).get("date-parts", [])
        if issued and issued[0]:
            year = str(issued[0][0])

        doi = work.get("DOI", "") or entry.doi
        abstract = clean_crossref_abstract(str(work.get("abstract", "") or ""))
        return ResolvedReference(
            citation_key=citation_key,
            reference_exists=True,
            metadata_match=False,
            resolved_title=title.strip(),
            resolved_authors=authors,
            resolved_year=year,
            doi=doi.strip(),
            abstract_text=abstract,
            doi_url=f"https://doi.org/{doi.strip()}" if doi else "",
        )

    def _from_europe_pmc(self, citation_key: str, entry: BibEntry, record: dict) -> ResolvedReference:
        title = str(record.get("title", "")).strip() or entry.get("title")
        author_text = str(record.get("authorString", "")).strip()
        authors = split_author_string(author_text) if author_text else authors_from_entry(entry)
        year = str(record.get("pubYear", "")).strip() or entry.get("year")
        doi = str(record.get("doi", "")).strip() or entry.doi
        pmid = str(record.get("pmid", "")).strip() or entry.pmid
        abstract = str(record.get("abstractText", "")).strip()

        resolved = ResolvedReference(
            citation_key=citation_key,
            reference_exists=True,
            metadata_match=False,
            resolved_title=title,
            resolved_authors=authors,
            resolved_year=year,
            doi=doi,
            pmid=pmid,
            abstract_text=abstract,
            doi_url=f"https://doi.org/{doi}" if doi else "",
        )

        if record.get("pmcid"):
            resolved.record_url = f"https://europepmc.org/article/PMC/{record['pmcid']}"
        elif pmid:
            resolved.record_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        elif doi:
            resolved.record_url = f"https://doi.org/{doi}"

        return resolved

    def _metadata_match(self, entry: BibEntry, resolved: ResolvedReference) -> bool:
        entry_title = normalize_text(entry.get("title"))
        resolved_title = normalize_text(resolved.resolved_title)
        title_ratio = difflib.SequenceMatcher(None, entry_title, resolved_title).ratio()
        author_match = first_author_last_name(entry.get("author")) == first_author_last_name(" and ".join(resolved.resolved_authors))
        year_match = not entry.get("year") or entry.get("year") == resolved.resolved_year
        return title_ratio >= 0.85 and author_match and year_match

    def _score_candidate(self, entry: BibEntry, candidate: dict) -> float:
        candidate_title = (candidate.get("title") or [""])[0]
        title_score = difflib.SequenceMatcher(
            None,
            normalize_text(entry.get("title")),
            normalize_text(candidate_title),
        ).ratio()

        candidate_author = ""
        if candidate.get("author"):
            first_author = candidate["author"][0]
            candidate_author = first_author.get("family", "")
        author_score = 1.0 if first_author_last_name(entry.get("author")) == normalize_text(candidate_author) else 0.0

        year_score = 0.0
        issued = candidate.get("issued", {}).get("date-parts", [])
        if issued and issued[0]:
            candidate_year = str(issued[0][0])
            year_score = 1.0 if candidate_year == entry.get("year") else 0.0
        return (0.6 * title_score) + (0.25 * author_score) + (0.15 * year_score)
