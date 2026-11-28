import json

from builders import oa_loc, oa_work, ss_paper
from conftest import fixture
from lit_work import from_openalex, from_semantic_scholar, short_openalex_id


def test_real_openalex_text2bim_record():
    w = from_openalex(json.loads(fixture("openalex_work_text2bim.json")), 1)
    assert w.provider == "openalex" and w.pid == "W4416450807" and w.rank == 1
    assert w.dois == ("10.1061/jccee5.cpeng-6386",)    # the arXiv DOI becomes the arXiv ID
    assert w.arxiv == "2408.08054"
    assert w.first_author == "Changyu Du"
    assert w.venue == "Journal of Computing in Civil Engineering"
    assert isinstance(w.year, int) and isinstance(w.cited_by, int)


def test_real_semantic_scholar_text2bim_record():
    w = from_semantic_scholar(json.loads(fixture("semantic_scholar_paper_text2bim.json")), 2)
    assert w.provider == "semantic_scholar" and w.pid == "9a552babf203725a72099a4f8f4f4f404a7e732a"
    assert w.dois == () and w.arxiv == "2408.08054"
    assert w.title.startswith("Text2BIM")


def test_openalex_collects_dois_from_all_locations():
    w = from_openalex(oa_work("W1", doi="10.1234/journal", locations=[
        oa_loc("10.1234/journal"), oa_loc("10.5281/zenodo.9999", "repository", "submittedVersion"),
        oa_loc("10.48550/arXiv.2401.00001", "repository", "submittedVersion")]), 3)
    assert w.dois == ("10.1234/journal", "10.5281/zenodo.9999")
    assert w.arxiv == "2401.00001"


def test_openalex_missing_fields_are_none():
    raw = oa_work("W2", author=None, venue=None, cited=None, year=None)
    w = from_openalex(raw, 1)
    assert (w.first_author, w.venue, w.cited_by, w.year) == (None, None, None, None)


def test_semantic_scholar_empty_venue_and_missing_paper_id():
    w = from_semantic_scholar(ss_paper(None, venue=""), 7)
    assert w.pid == "~7" and w.venue is None
    assert from_semantic_scholar({}, 1) is None


def test_short_openalex_id():
    assert short_openalex_id("https://openalex.org/W123") == "W123"
    assert short_openalex_id("W123") == "W123"


def test_openalex_mapper_coerces_every_field():
    w = from_openalex({"id": 5, "display_name": ["x"], "title": 7, "publication_year": "2021",
                       "cited_by_count": True, "ids": "nope", "doi": ["10.1/x"],
                       "authorships": [None, "a", {"author": "z"}, {"author": {"display_name": 3}}],
                       "primary_location": {"source": "s"}, "locations": [None, "x", {"doi": 4}]}, 3)
    assert (w.pid, w.title, w.first_author, w.year, w.venue, w.cited_by) == ("~3", None, None, None, None, None)
    assert w.dois == () and w.arxiv is None
    w = from_openalex({"id": "https://openalex.org/W1", "primary_location": "x", "authorships": [None,
                      {"author_position": "first", "author": {"display_name": "Ada"}}],
                       "publication_year": 2020, "cited_by_count": 4}, 1)
    assert (w.first_author, w.year, w.cited_by, w.venue) == ("Ada", 2020, 4, None)


def test_semantic_scholar_mapper_coerces_every_field():
    w = from_semantic_scholar({"paperId": 9, "title": "T", "year": "2021", "citationCount": "5", "venue": 3,
                               "authors": [None, {"name": 4}], "externalIds": ["x"]}, 2)
    assert (w.pid, w.title, w.year, w.cited_by, w.venue, w.first_author) == ("~2", "T", None, None, None, None)
    assert w.dois == ()
    assert from_semantic_scholar({"paperId": 9, "title": 5}, 1) is None
    assert from_semantic_scholar("oops", 1) is None
    assert from_semantic_scholar({"paperId": "p", "year": True}, 1).year is None
