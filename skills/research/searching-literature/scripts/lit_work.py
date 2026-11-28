"""Provider records -> Work, the unit dedup works on (spec: Canonical work and dedup)."""
from __future__ import annotations

from dataclasses import dataclass

from lit_ids import canon_arxiv, normalize_doi, split_doi

PROVIDERS = ("openalex", "semantic_scholar")


@dataclass
class Work:
    provider: str
    pid: str          # provider record ID; "~<rank>" when the provider gave none
    rank: int         # 1-based position in the provider's response
    title: str | None = None
    first_author: str | None = None
    year: int | None = None
    venue: str | None = None
    dois: tuple[str, ...] = ()   # non-arXiv DOIs, lowercased, sorted
    arxiv: str | None = None
    cited_by: int | None = None

    @property
    def ref(self) -> str:
        return f"{self.provider}:{self.pid}"


def short_openalex_id(url_or_id: str) -> str:
    return url_or_id.rstrip("/").rsplit("/", 1)[-1]


def _collect(raw, dois: set, arxivs: list) -> None:
    if not raw:
        return
    doi, arx = split_doi(normalize_doi(str(raw)))
    if doi:
        dois.add(doi)
    if arx:
        arxivs.append(arx)


def from_openalex(w: dict, rank: int) -> Work:
    """One OpenAlex work. Every location's DOI is kept, so OpenAlex's preprint/version-of-record
    merge reaches dedup as shared identifiers (dedup pass 2 happens here)."""
    dois, arxivs = set(), []
    ids = w.get("ids") or {}
    if ids.get("arxiv"):
        a = canon_arxiv(str(ids["arxiv"]).rstrip("/").rsplit("/abs/", 1)[-1])
        if a:
            arxivs.append(a)
    _collect(w.get("doi"), dois, arxivs)
    _collect(ids.get("doi"), dois, arxivs)
    for loc in w.get("locations") or []:
        _collect((loc or {}).get("doi"), dois, arxivs)
    auths = w.get("authorships") or []
    first = next((a for a in auths if a.get("author_position") == "first"), auths[0] if auths else None)
    source = (w.get("primary_location") or {}).get("source") or {}
    return Work(
        provider="openalex",
        pid=short_openalex_id(w.get("id") or f"~{rank}"),
        rank=rank,
        title=w.get("display_name") or w.get("title") or None,
        first_author=((first or {}).get("author") or {}).get("display_name") or None,
        year=w.get("publication_year"),
        venue=source.get("display_name") or None,
        dois=tuple(sorted(dois)),
        arxiv=arxivs[0] if arxivs else None,
        cited_by=w.get("cited_by_count"),
    )


def from_semantic_scholar(p: dict, rank: int) -> Work | None:
    if not p or not (p.get("paperId") or p.get("title")):
        return None
    ext = p.get("externalIds") or {}
    dois, arxivs = set(), []
    if ext.get("ArXiv"):
        a = canon_arxiv(str(ext["ArXiv"]))
        if a:
            arxivs.append(a)
    _collect(ext.get("DOI"), dois, arxivs)
    authors = p.get("authors") or []
    return Work(
        provider="semantic_scholar",
        pid=p.get("paperId") or f"~{rank}",
        rank=rank,
        title=p.get("title") or None,
        first_author=(authors[0].get("name") if authors else None) or None,
        year=p.get("year"),
        venue=p.get("venue") or None,
        dois=tuple(sorted(dois)),
        arxiv=arxivs[0] if arxivs else None,
        cited_by=p.get("citationCount"),
    )
