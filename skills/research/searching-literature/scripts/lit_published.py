"""Does a version of record of this arXiv preprint exist, according to the records? (spec: published)"""
from __future__ import annotations

import xml.etree.ElementTree as ET

import lit_providers as prov
from lit_ids import normalize_doi, split_doi
from lit_net import Failed, LookupFailed, NotFound, ProviderError

ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
PUBLISHED_TYPES = {"journal", "conference"}
EARLY_VERSIONS = {"submittedVersion", "acceptedVersion"}
SOURCES = ("arxiv", "openalex", "semantic_scholar")
NOTE = "Reported by the records; not a statement about peer review."
EMPTY = {"venue": None, "year": None, "source_type": None, "version": None}


def arxiv_doi(http, arxiv_id: str) -> str | None:
    body = http.get("arxiv", "/api/query", {"id_list": arxiv_id})
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise Failed("unexpected response") from None
    entries = root.findall("a:entry", ATOM)
    if (not entries or not entries[0].findtext("a:id", "", ATOM).strip()
            or entries[0].findtext("a:title", "", ATOM).strip() == "Error"):
        raise NotFound("not found")
    return (entries[0].findtext("arxiv:doi", "", ATOM) or "").strip() or None


def _non_arxiv(raw) -> str | None:
    return split_doi(normalize_doi(str(raw)))[0] if raw else None


def judge(work: dict, candidate: str) -> dict:
    """The predicate binds to the location that carries the candidate DOI, never to another one."""
    locs = [l for l in work.get("locations") or [] if l.get("doi") and normalize_doi(l["doi"]) == candidate]
    if not locs:
        return {"state": "unverified", "reason": "no OpenAlex location carries this DOI", **EMPTY}
    verdicts = []
    for loc in locs:
        src = loc.get("source") or {}
        t, v = src.get("type"), loc.get("version")
        info = {"venue": src.get("display_name"), "year": work.get("publication_year"), "source_type": t, "version": v}
        if t in PUBLISHED_TYPES and v == "publishedVersion":
            return {"state": "confirmed", "reason": None, **info}
        state = "rejected" if (t == "repository" or v in EARLY_VERSIONS) else "unverified"
        verdicts.append((state, f"{t or 'no source type'}, {v or 'no version'}", info))
    state = "rejected" if all(s == "rejected" for s, _, _ in verdicts) else "unverified"
    reason, info = next((r, i) for s, r, i in verdicts if s == state)
    return {"state": state, "reason": reason, **info}


def run(http, seed) -> dict:
    sources, named, seed_work = {}, {}, None

    def name(doi, who):
        if doi:
            named.setdefault(doi, set()).add(who)

    try:
        name(_non_arxiv(arxiv_doi(http, seed.arxiv)), "arxiv")
        sources["arxiv"] = {"status": "ok"}
    except ProviderError as e:
        sources["arxiv"] = {"status": e.status, "reason": e.reason}
    try:
        seed_work = prov.oa_get_work(http, prov.seed_doi(seed))
        for loc in seed_work.get("locations") or []:
            name(_non_arxiv(loc.get("doi")), "openalex")
        sources["openalex"] = {"status": "ok"}
    except ProviderError as e:
        sources["openalex"] = {"status": e.status, "reason": e.reason}
    try:
        paper = prov.ss_get_paper(http, seed)
        name(_non_arxiv((paper.get("externalIds") or {}).get("DOI")), "semantic_scholar")
        sources["semantic_scholar"] = {"status": "ok"}
    except ProviderError as e:
        sources["semantic_scholar"] = {"status": e.status, "reason": e.reason}

    if all(s["status"] == "not_found" for s in sources.values()):
        raise LookupFailed("arXiv, OpenAlex and Semantic Scholar do not know this arXiv ID")

    seed_dois = {normalize_doi(l["doi"]) for l in (seed_work or {}).get("locations") or [] if l.get("doi")}
    candidates = []
    for doi in sorted(named):
        head = {"doi": doi, "named_by": [s for s in SOURCES if s in named[doi]]}
        if doi in seed_dois:
            candidates.append({**head, **judge(seed_work, doi)})
            continue
        try:
            candidates.append({**head, **judge(prov.oa_get_work(http, doi), doi)})
        except NotFound:
            candidates.append({**head, "state": "unverified", "reason": "not indexed by OpenAlex", **EMPTY})
        except ProviderError as e:
            candidates.append({**head, "state": "unverified", "reason": f"OpenAlex {e.status}: {e.reason}", **EMPTY})

    confirmed = [c["doi"] for c in candidates if c["state"] == "confirmed"]
    if confirmed:
        status = "published"
    elif (any(s["status"] in ("failed", "refused") for s in sources.values())
          or any(c["state"] == "unverified" for c in candidates)):
        status = "unknown"
    else:
        status = "not_found"
    warnings = [f"{p}: {s['reason']}" for p, s in sources.items() if s["status"] in ("failed", "refused")]
    if len(confirmed) > 1:
        warnings.append("several versions of record: " + ", ".join(confirmed))
    return {"schema_version": 1, "command": "published", "seed": {"input": seed.input, "arxiv": seed.arxiv},
            "sources": sources, "status": status, "candidates": candidates, "warnings": warnings, "note": NOTE}
