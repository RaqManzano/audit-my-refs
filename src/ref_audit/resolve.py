from __future__ import annotations

import difflib
import re
from pathlib import Path
from urllib.parse import quote

from ref_audit.http import JsonHttpClient
from ref_audit.models import BibEntry, ResolvedReference


def normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def normalize_compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def first_author_last_name(author_field: str) -> str:
    first_author = author_field.split(" and ")[0].strip()
    if "," in first_author:
        return normalize_text(first_author.split(",", 1)[0])
    parts = first_author.split()
    return normalize_text(parts[-1] if parts else "")


class CrossrefClient:
    def __init__(self, http_client: JsonHttpClient | None = None) -> None:
        self.http_client = http_client or JsonHttpClient()
        self.base_url = "https://api.crossref.org/works"

    def lookup_doi(self, doi: str) -> dict | None:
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
    def __init__(self, pdf_dir: Path | None) -> None:
        self.pdf_dir = pdf_dir
        self.pdf_paths = list(pdf_dir.rglob("*.pdf")) if pdf_dir and pdf_dir.exists() else []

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
    ) -> None:
        self.crossref = crossref or CrossrefClient()
        self.europe_pmc = europe_pmc or EuropePMCClient()
        self.pdf_matcher = pdf_matcher or PdfMatcher(None)

    def resolve_entry(self, citation_key: str, entry: BibEntry) -> ResolvedReference:
        if entry.doi:
            work = self.crossref.lookup_doi(entry.doi)
            if work:
                resolved = self._from_crossref(citation_key, entry, work)
                resolved.metadata_match = self._metadata_match(entry, resolved)
                self._enrich(resolved, entry)
                resolved.local_pdf_path = self.pdf_matcher.match(citation_key, entry, resolved)
                return resolved

        candidates = self.crossref.search(
            title=entry.get("title"),
            author=entry.get("author"),
            year=entry.get("year"),
            rows=5,
        )
        if not candidates:
            resolved = ResolvedReference(citation_key=citation_key, notes=["No Crossref match found."])
            resolved.local_pdf_path = self.pdf_matcher.match(citation_key, entry, resolved)
            return resolved

        scored_candidates = [
            (self._score_candidate(entry, candidate), candidate) for candidate in candidates
        ]
        scored_candidates.sort(key=lambda item: item[0], reverse=True)
        top_score, top_candidate = scored_candidates[0]
        second_score = scored_candidates[1][0] if len(scored_candidates) > 1 else 0.0
        if top_score < 0.65 or second_score >= top_score - 0.1:
            resolved = ResolvedReference(
                citation_key=citation_key,
                notes=["Reference resolution was ambiguous."],
            )
            resolved.local_pdf_path = self.pdf_matcher.match(citation_key, entry, resolved)
            return resolved

        resolved = self._from_crossref(citation_key, entry, top_candidate)
        resolved.metadata_match = self._metadata_match(entry, resolved)
        self._enrich(resolved, entry)
        resolved.local_pdf_path = self.pdf_matcher.match(citation_key, entry, resolved)
        return resolved

    def _enrich(self, resolved: ResolvedReference, entry: BibEntry) -> None:
        record = self.europe_pmc.enrich(doi=resolved.doi or entry.doi, pmid=resolved.pmid or entry.pmid, title=resolved.resolved_title)
        if not record:
            return

        resolved.pmid = resolved.pmid or str(record.get("pmid", "")).strip()
        abstract = record.get("abstractText", "") or ""
        if abstract:
            resolved.abstract_text = abstract.strip()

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
        resolved = ResolvedReference(
            citation_key=citation_key,
            reference_exists=True,
            metadata_match=False,
            resolved_title=title.strip(),
            resolved_authors=authors,
            resolved_year=year,
            doi=doi.strip(),
            doi_url=f"https://doi.org/{doi.strip()}" if doi else "",
        )
        return resolved

    def _metadata_match(self, entry: BibEntry, resolved: ResolvedReference) -> bool:
        entry_title = normalize_text(entry.get("title"))
        resolved_title = normalize_text(resolved.resolved_title)
        title_ratio = difflib.SequenceMatcher(None, entry_title, resolved_title).ratio()
        author_match = first_author_last_name(entry.get("author")) == first_author_last_name(
            " and ".join(resolved.resolved_authors)
        )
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
