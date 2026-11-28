"""OpenAlex and Semantic Scholar calls. List calls return an Outcome, never raise (spec: Pipeline, step 1)."""
from __future__ import annotations

import urllib.parse
from dataclasses import dataclass, field

from lit_net import Failed, NotFound, ProviderError
from lit_work import _int, from_openalex, from_semantic_scholar, short_openalex_id

OA_LIST_SELECT = "id,doi,display_name,publication_year,cited_by_count,authorships,primary_location,locations,ids"
SS_FIELDS = "paperId,externalIds,title,year,venue,citationCount,publicationTypes,authors"
SS_SEED_FIELDS = SS_FIELDS + ",referenceCount"
SEARCH_N = 50
OA_CITES_N = 100
OA_REFS_MAX = 300
OA_BATCH = 50
SS_PAGE = 1000


@dataclass
class Outcome:
    status: str = "skipped"   # ok | not_found | partial | failed | refused | skipped
    works: list = field(default_factory=list)
    fetched: int = 0
    reported_total: int | None = None
    more: bool | None = None
    reason: str | None = None
    notes: list = field(default_factory=list)   # extra incompleteness reasons

    @classmethod
    def from_error(cls, e: ProviderError, works=(), **kw) -> "Outcome":
        works = list(works)
        return cls(status="partial" if works else e.status, works=works, fetched=len(works), reason=e.reason, **kw)

    def view(self) -> dict:
        d = {"status": self.status, "fetched": self.fetched, "reported_total": self.reported_total, "more": self.more}
        if self.reason:
            d["reason"] = self.reason
        return d


def seed_doi(seed) -> str:
    return seed.doi or f"10.48550/arXiv.{seed.arxiv}"


def ss_seed_id(seed) -> str:
    return f"DOI:{seed.doi}" if seed.doi else f"ARXIV:{seed.arxiv}"


def _doi_path(doi: str) -> str:
    # OpenAlex's documented form keeps the DOI's own slashes: /works/doi:10.x/y
    return "/works/doi:" + urllib.parse.quote(doi, safe="/:()")


def _ss_path(pid: str) -> str:
    return "/graph/v1/paper/" + urllib.parse.quote(pid, safe=":")


def _get_list(http, provider: str, path: str, params=None):
    """A 404 on a list call is a failed attempt, not a provider that does not know a seed."""
    try:
        return http.get_json(provider, path, params)
    except NotFound:
        raise Failed("HTTP 404") from None


def _results(d) -> list:
    if (not isinstance(d, dict) or not isinstance(d.get("results"), list)
            or not isinstance(d.get("meta", {}), dict)
            or not all(isinstance(w, dict) for w in d["results"])):
        raise Failed("unexpected response")
    return d["results"]


def _data(d, allow_missing=False) -> list:
    if not isinstance(d, dict):
        raise Failed("unexpected response")
    data = d.get("data")
    if data is None and allow_missing and d.get("total") == 0:
        return []
    if not isinstance(data, list):
        raise Failed("unexpected response")
    return data


# --- OpenAlex ------------------------------------------------------------------

def oa_get_work(http, doi: str) -> dict:
    d = http.get_json("openalex", _doi_path(doi))
    if not isinstance(d, dict) or not isinstance(d.get("id"), str):
        raise Failed("unexpected response")
    return d


def _oa_list(http, params) -> Outcome:
    try:
        d = _get_list(http, "openalex", "/works", params)
        results = _results(d)
    except ProviderError as e:
        return Outcome.from_error(e)
    works = [from_openalex(w, i + 1) for i, w in enumerate(results)]
    total = _int(d.get("meta", {}).get("count"))
    return Outcome("ok", works, len(works), total, (total > len(works)) if total is not None else None)


def oa_search(http, query: str, from_year) -> Outcome:
    params = {"search": query, "per_page": SEARCH_N, "select": OA_LIST_SELECT}
    if from_year:
        params["filter"] = f"publication_year:>{from_year - 1}"
    return _oa_list(http, params)


def oa_cites(http, seed_work: dict, sort: str, from_year) -> Outcome:
    flt = f"cites:{short_openalex_id(seed_work['id'])}"
    if from_year:
        flt += f",publication_year:>{from_year - 1}"
    return _oa_list(http, {"filter": flt,
                           "sort": "publication_date:desc" if sort == "recent" else "cited_by_count:desc",
                           "per_page": OA_CITES_N, "select": OA_LIST_SELECT})


def oa_refs(http, seed_work: dict) -> Outcome:
    refs = seed_work.get("referenced_works") or []
    if not isinstance(refs, list) or not all(isinstance(u, str) for u in refs):
        return Outcome.from_error(Failed("unexpected response"))
    ids = [short_openalex_id(u) for u in refs]
    take = ids[:OA_REFS_MAX]
    order = {wid: i for i, wid in enumerate(take)}
    works, notes = [], []
    if len(ids) > OA_REFS_MAX:
        notes.append(f"openalex: {len(ids) - OA_REFS_MAX} references past the first {OA_REFS_MAX} not hydrated")
    for start in range(0, len(take), OA_BATCH):
        batch = take[start:start + OA_BATCH]
        try:
            results = _results(_get_list(http, "openalex", "/works", {
                "filter": "ids.openalex:" + "|".join(batch), "per_page": OA_BATCH, "select": OA_LIST_SELECT}))
        except ProviderError as e:
            notes.append(f"openalex: {len(take) - start} references not hydrated ({e.reason})")
            out = Outcome.from_error(e, works, reported_total=len(ids), notes=notes)
            out.more = True
            return out
        for w in results:
            wid = short_openalex_id(w["id"] if isinstance(w.get("id"), str) else "")
            works.append(from_openalex(w, order.get(wid, len(take)) + 1))
    missing = len(take) - len(works)
    if missing > 0:
        notes.append(f"openalex: {missing} reference IDs returned no record")
    return Outcome("ok", works, len(works), len(ids), len(ids) > OA_REFS_MAX, notes=notes)


# --- Semantic Scholar ---------------------------------------------------------

def ss_get_paper(http, seed) -> dict:
    d = http.get_json("semantic_scholar", _ss_path(ss_seed_id(seed)), {"fields": SS_SEED_FIELDS})
    if not isinstance(d, dict) or not isinstance(d.get("paperId"), str):
        raise Failed("unexpected response")
    return d


def ss_search(http, query: str, from_year) -> Outcome:
    params = {"query": query, "limit": SEARCH_N, "fields": SS_FIELDS}
    if from_year:
        params["year"] = f"{from_year}-"
    try:
        d = _get_list(http, "semantic_scholar", "/graph/v1/paper/search", params)
        data = _data(d, allow_missing=True)
    except ProviderError as e:
        return Outcome.from_error(e)
    if not all(isinstance(p, dict) for p in data):
        return Outcome.from_error(Failed("unexpected response"))
    works = [w for i, p in enumerate(data) if (w := from_semantic_scholar(p, i + 1))]
    return Outcome("ok", works, len(works), _int(d.get("total")), "next" in d)


def ss_relations(http, seed_paper: dict, kind: str) -> Outcome:
    key = "citingPaper" if kind == "citations" else "citedPaper"
    total = _int(seed_paper.get("citationCount" if kind == "citations" else "referenceCount"))
    try:
        d = _get_list(http, "semantic_scholar", f"{_ss_path(seed_paper['paperId'])}/{kind}",
                      {"limit": SS_PAGE, "fields": SS_FIELDS})
        data = _data(d)
        if not all(isinstance(e, dict) for e in data):
            raise Failed("unexpected response")
    except ProviderError as e:
        return Outcome.from_error(e, reported_total=total)
    # a missing/null nested paper is skipped; a present one that is not an object fails this provider
    if not all(e.get(key) is None or isinstance(e.get(key), dict) for e in data):
        return Outcome.from_error(Failed("unexpected response"), reported_total=total)
    works = [w for i, e in enumerate(data) if (w := from_semantic_scholar(e.get(key) or {}, i + 1))]
    # `more` is the provider's own next-page marker; a reported total above `fetched` is reported separately
    return Outcome("ok", works, len(works), total, "next" in d)
