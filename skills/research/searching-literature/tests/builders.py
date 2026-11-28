"""JSON shaped like the real OpenAlex and Semantic Scholar responses (see tests/fixtures)."""


def oa_loc(doi, source_type="journal", version="publishedVersion", name="Journal of Tests"):
    return {"doi": f"https://doi.org/{doi}" if doi else None, "version": version,
            "source": {"display_name": name, "type": source_type} if source_type else None}


def oa_work(wid, title="Timber Plate Structures Joined by Robotic Fabrication", year=2024, doi=None,
            arxiv=None, cited=10, author="Ada Lovelace", venue="Journal of Tests", locations=None, refs=()):
    ids = {"openalex": f"https://openalex.org/{wid}"}
    if doi:
        ids["doi"] = f"https://doi.org/{doi}"
    if arxiv:
        ids["arxiv"] = f"https://arxiv.org/abs/{arxiv}"
    return {
        "id": f"https://openalex.org/{wid}",
        "doi": f"https://doi.org/{doi}" if doi else None,
        "display_name": title,
        "publication_year": year,
        "cited_by_count": cited,
        "authorships": [{"author_position": "first", "author": {"display_name": author}}] if author else [],
        "primary_location": {"source": {"display_name": venue, "type": "journal"}} if venue else None,
        "locations": list(locations or []),
        "ids": ids,
        "referenced_works": [f"https://openalex.org/{r}" for r in refs],
    }


def oa_list(works, count=None):
    return {"meta": {"count": len(works) if count is None else count}, "results": list(works)}


def ss_paper(pid, title="Timber Plate Structures Joined by Robotic Fabrication", year=2024, doi=None,
             arxiv=None, cited=10, author="Ada Lovelace", venue="", types=None, refs=None):
    ext = {}
    if doi:
        ext["DOI"] = doi
    if arxiv:
        ext["ArXiv"] = arxiv
    p = {"paperId": pid, "externalIds": ext, "title": title, "year": year, "venue": venue,
         "citationCount": cited, "publicationTypes": types,
         "authors": [{"authorId": "1", "name": author}] if author else []}
    if refs is not None:
        p["referenceCount"] = refs
    return p


def ss_list(papers, key=None, next_offset=None, total=None):
    d = {"offset": 0, "data": [{key: p} for p in papers] if key else list(papers)}
    if next_offset is not None:
        d["next"] = next_offset
    if total is not None:
        d["total"] = total
    return d
