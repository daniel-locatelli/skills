"""Does a version of record of this arXiv preprint exist, according to the records? (spec: published)"""
from __future__ import annotations

import xml.etree.ElementTree as ET

import lit_providers as prov
from lit_ids import normalize_doi, split_doi
from lit_net import Failed, LookupFailed, NotFound, ProviderError
from lit_work import _int, _str

ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
PUBLISHED_TYPES = {"journal", "conference"}
EARLY_VERSIONS = {"submittedVersion", "acceptedVersion"}
SOURCES = ("arxiv", "openalex", "semantic_scholar")
NOTE = "Reported by the records; not a statement about peer review."
EMPTY = {"venue": None, "year": None, "source_type": None, "version": None}


def arxiv_doi(http, arxiv_id: str) -> str:
    body = http.get("arxiv", "/api/query", {"id_list": arxiv_id})
    try:
        root = ET.fromstring(body)
    except (ET.ParseError, ValueError, LookupError):
        raise Failed("unexpected response") from None
    if root.tag != "{%s}feed" % ATOM["a"]:
        raise Failed("unexpected response")
    entries = root.findall("a:entry", ATOM)
    if (not entries or not entries[0].findtext("a:id", "", ATOM).strip()
            or entries[0].findtext("a:title", "", ATOM).strip() == "Error"):
        raise NotFound("not found")
    return (entries[0].findtext("arxiv:doi", "", ATOM) or "").strip()


def _extract(raw, multi: bool = False) -> tuple[list[str], bool]:
    """(non-arXiv DOIs, the field was non-empty yet yielded no DOI at all). arXiv's own DOI is legitimate, not unparsable."""
    if raw is None or raw == "":
        return [], False
    tokens = raw.split() if multi and isinstance(raw, str) else [raw]
    found, usable = [], False
    for t in tokens:
        if not isinstance(t, str):
            continue
        doi, arx = split_doi(normalize_doi(t))
        if doi:
            found.append(doi)
        usable = usable or bool(doi or arx)
    return found, not usable


def _locations(work) -> list[dict]:
    locs = (work or {}).get("locations")
    return [l for l in locs if isinstance(l, dict)] if isinstance(locs, list) else []


def _loc_doi(loc: dict) -> str | None:
    d = loc.get("doi")
    return normalize_doi(d) if isinstance(d, str) and d.strip() else None


def judge(work: dict, candidate: str) -> dict:
    """The predicate binds to the location that carries the candidate DOI, never to another one."""
    locs = [l for l in _locations(work) if _loc_doi(l) == candidate]
    if not locs:
        return {"state": "unverified", "reason": "no OpenAlex location carries this DOI", **EMPTY}
    verdicts = []
    for loc in locs:
        src = loc.get("source")
        src = src if isinstance(src, dict) else {}
        t, v = _str(src.get("type")), _str(loc.get("version"))
        info = {"venue": _str(src.get("display_name")), "year": _int(work.get("publication_year")), "source_type": t, "version": v}
        if t in PUBLISHED_TYPES and v == "publishedVersion":
            return {"state": "confirmed", "reason": None, **info}
        state = "rejected" if (t == "repository" or v in EARLY_VERSIONS) else "unverified"
        verdicts.append((state, f"{t or 'no source type'}, {v or 'no version'}", info))
    state = "rejected" if all(s == "rejected" for s, _, _ in verdicts) else "unverified"
    reason, info = next((r, i) for s, r, i in verdicts if s == state)
    return {"state": state, "reason": reason, **info}


def run(http, seed) -> dict:
    sources, named, seed_work, unparsable = {}, {}, None, []

    def name(raw, who, multi=False):
        dois, bad = _extract(raw, multi)
        for doi in dois:
            named.setdefault(doi, set()).add(who)
        if bad and who not in unparsable:
            unparsable.append(who)

    try:
        name(arxiv_doi(http, seed.arxiv), "arxiv", multi=True)
        sources["arxiv"] = {"status": "ok"}
    except ProviderError as e:
        sources["arxiv"] = {"status": e.status, "reason": e.reason}
    try:
        seed_work = prov.oa_get_work(http, prov.seed_doi(seed))
        for loc in _locations(seed_work):
            name(loc.get("doi"), "openalex")
        sources["openalex"] = {"status": "ok"}
    except ProviderError as e:
        sources["openalex"] = {"status": e.status, "reason": e.reason}
    try:
        paper = prov.ss_get_paper(http, seed)
        ext = paper.get("externalIds")
        name(ext.get("DOI") if isinstance(ext, dict) else None, "semantic_scholar")
        sources["semantic_scholar"] = {"status": "ok"}
    except ProviderError as e:
        sources["semantic_scholar"] = {"status": e.status, "reason": e.reason}

    if all(s["status"] == "not_found" for s in sources.values()):
        raise LookupFailed("arXiv, OpenAlex and Semantic Scholar do not know this arXiv ID")

    seed_dois = {d for d in map(_loc_doi, _locations(seed_work)) if d}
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
          or unparsable or any(c["state"] == "unverified" for c in candidates)):
        status = "unknown"
    else:
        status = "not_found"
    warnings = [f"{p}: {s['reason']}" for p, s in sources.items() if s["status"] in ("failed", "refused")]
    warnings += [f"{p}: unparsable DOI" for p in SOURCES if p in unparsable]
    if len(confirmed) > 1:
        warnings.append("several versions of record: " + ", ".join(confirmed))
    return {"schema_version": 1, "command": "published", "seed": {"input": seed.input, "arxiv": seed.arxiv},
            "sources": sources, "status": status, "candidates": candidates, "warnings": warnings, "note": NOTE}
