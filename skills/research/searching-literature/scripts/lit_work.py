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


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _str(v):
    return v if isinstance(v, str) and v else None


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _dicts(v) -> list:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _collect(raw, dois: set, arxivs: list) -> None:
    if not isinstance(raw, str) or not raw:
        return
    doi, arx = split_doi(normalize_doi(raw))
    if doi:
        dois.add(doi)
    if arx:
        arxivs.append(arx)


def from_openalex(w: dict, rank: int) -> Work:
    """One OpenAlex work. Every location's DOI is kept, so OpenAlex's preprint/version-of-record
    merge reaches dedup as shared identifiers (dedup pass 2 happens here). Every field is type-checked:
    a field of the wrong type becomes None, never a wrong-typed value."""
    dois, arxivs = set(), []
    ids = _dict(w.get("ids"))
    if _str(ids.get("arxiv")):
        a = canon_arxiv(ids["arxiv"].rstrip("/").rsplit("/abs/", 1)[-1])
        if a:
            arxivs.append(a)
    _collect(w.get("doi"), dois, arxivs)
    _collect(ids.get("doi"), dois, arxivs)
    for loc in _dicts(w.get("locations")):
        _collect(loc.get("doi"), dois, arxivs)
    auths = _dicts(w.get("authorships"))
    first = next((a for a in auths if a.get("author_position") == "first"), auths[0] if auths else None)
    source = _dict(_dict(w.get("primary_location")).get("source"))
    return Work(
        provider="openalex",
        pid=short_openalex_id(_str(w.get("id")) or f"~{rank}"),
        rank=rank,
        title=_str(w.get("display_name")) or _str(w.get("title")),
        first_author=_str(_dict(_dict(first).get("author")).get("display_name")),
        year=_int(w.get("publication_year")),
        venue=_str(source.get("display_name")),
        dois=tuple(sorted(dois)),
        arxiv=arxivs[0] if arxivs else None,
        cited_by=_int(w.get("cited_by_count")),
    )


def from_semantic_scholar(p: dict, rank: int) -> Work | None:
    if not isinstance(p, dict) or not (_str(p.get("paperId")) or _str(p.get("title"))):
        return None
    ext = _dict(p.get("externalIds"))
    dois, arxivs = set(), []
    if _str(ext.get("ArXiv")):
        a = canon_arxiv(ext["ArXiv"])
        if a:
            arxivs.append(a)
    _collect(ext.get("DOI"), dois, arxivs)
    authors = _dicts(p.get("authors"))
    return Work(
        provider="semantic_scholar",
        pid=_str(p.get("paperId")) or f"~{rank}",
        rank=rank,
        title=_str(p.get("title")),
        first_author=_str(authors[0].get("name")) if authors else None,
        year=_int(p.get("year")),
        venue=_str(p.get("venue")),
        dois=tuple(sorted(dois)),
        arxiv=arxivs[0] if arxivs else None,
        cited_by=_int(p.get("citationCount")),
    )
