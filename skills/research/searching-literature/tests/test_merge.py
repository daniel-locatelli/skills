import random

from lit_merge import conflict, dedup
from lit_work import Work

TITLE = "Timber Plate Structures Joined by Robotic Fabrication"


def W(provider, pid, rank=1, title=TITLE, author="Ada Lovelace", year=2024, dois=(), arxiv=None, cited=None):
    return Work(provider, pid, rank, title, author, year, "Venue", tuple(sorted(dois)), arxiv, cited)


def keys(rows):
    return sorted(sorted(w.ref for w in r.works) for r in rows)


def test_shared_doi_merges_across_providers():
    rows, warnings = dedup([W("openalex", "W1", dois=["10.1234/a"], cited=5),
                            W("semantic_scholar", "s1", dois=["10.1234/a"], cited=9)])
    assert len(rows) == 1 and warnings == []
    v = rows[0].view()
    assert v["cited_by"] == 9 and v["citation_counts"] == {"openalex": 5, "semantic_scholar": 9}
    assert v["sources"] == ["openalex", "semantic_scholar"]


def test_arxiv_merges_openalex_merged_work_with_preprint_record():
    rows, _ = dedup([W("openalex", "W1", dois=["10.1234/journal"], arxiv="2401.00001"),
                     W("semantic_scholar", "s1", arxiv="2401.00001")])
    assert len(rows) == 1
    assert rows[0].view()["ids"] == {"dois": ["10.1234/journal"], "arxiv": "2401.00001",
                                     "openalex": ["W1"], "semantic_scholar": ["s1"]}
    assert rows[0].link == "https://doi.org/10.1234/journal"


def test_same_title_different_dois_stay_apart():
    rows, _ = dedup([W("openalex", "W1", dois=["10.1234/a"]), W("semantic_scholar", "s1", dois=["10.1234/b"])])
    assert len(rows) == 2


def test_same_title_different_first_authors_stay_apart():
    rows, _ = dedup([W("openalex", "W1", author="John Smith"), W("semantic_scholar", "s1", author="Mary John")])
    assert len(rows) == 2


def test_title_fallback_merges_reversed_names_within_a_year():
    rows, _ = dedup([W("openalex", "W1", author="John Smith", year=2023),
                     W("semantic_scholar", "s1", author="Smith John", year=2024)])
    assert len(rows) == 1


def test_title_fallback_needs_author_year_and_four_content_words():
    assert len(dedup([W("openalex", "W1", title="Editorial"), W("semantic_scholar", "s1", title="Editorial")])[0]) == 2
    assert len(dedup([W("openalex", "W1", author=None), W("semantic_scholar", "s1")])[0]) == 2
    assert len(dedup([W("openalex", "W1", year=None), W("semantic_scholar", "s1")])[0]) == 2
    assert len(dedup([W("openalex", "W1", year=2020), W("semantic_scholar", "s1", year=2024)])[0]) == 2


def test_initials_or_institution_never_title_merge():
    assert len(dedup([W("openalex", "W1", author="OpenAI"), W("semantic_scholar", "s1", author="OpenAI")])[0]) == 2


def test_chain_cannot_build_an_inconsistent_group():
    a = W("openalex", "W1", dois=["10.1234/a"])
    b = W("semantic_scholar", "s1")                 # matches A and C by title
    c = W("semantic_scholar", "s2", dois=["10.1234/c"])
    rows, _ = dedup([a, b, c])
    assert not any({"openalex:W1", "semantic_scholar:s2"} <= {w.ref for w in r.works} for r in rows)


def test_identifier_pass_binds_before_title_pass():
    a = W("openalex", "W1", dois=["10.1234/a"])                      # B matches A only by title
    b = W("semantic_scholar", "s1", author="Ada Lovelace", arxiv="2401.00009")
    c = W("semantic_scholar", "s2", title="Another Title Entirely Here Today", dois=["10.1234/c"], arxiv="2401.00009")
    rows, _ = dedup([a, b, c])
    assert ["semantic_scholar:s1", "semantic_scholar:s2"] in keys(rows)   # joined C by arXiv ID


def test_shared_doi_with_conflicting_arxiv_ids_stays_apart_with_warning():
    a = W("openalex", "W1", dois=["10.1234/p"], arxiv="2401.00001")
    b = W("semantic_scholar", "s1", dois=["10.1234/p"], arxiv="2401.00002")
    rows, warnings = dedup([a, b])
    assert len(rows) == 2
    assert len({r.row_key for r in rows}) == 2
    assert {r.canonical_key for r in rows} == {"doi:10.1234/p"}
    assert warnings == ["openalex:W1 and semantic_scholar:s1 share doi:10.1234/p but conflict; kept apart"]


def test_output_does_not_depend_on_input_order():
    works = [W("openalex", "W1", dois=["10.1234/a"], cited=3), W("semantic_scholar", "s1", dois=["10.1234/a"]),
             W("openalex", "W2", title="Other Work About Concrete Shells", cited=7),
             W("semantic_scholar", "s2", title="Other Work About Concrete Shells", author="Ada Lovelace")]
    first = [r.view() for r in dedup(works)[0]]
    for seed in range(5):
        shuffled = works[:]
        random.Random(seed).shuffle(shuffled)
        assert [r.view() for r in dedup(shuffled)[0]] == first


def test_metadata_precedence_and_counts_with_several_records_per_provider():
    rows, _ = dedup([W("openalex", "W9", title="Title Nine Of This Paper", dois=["10.1234/x"], cited=25),
                     W("openalex", "W2", title=None, dois=["10.1234/x"], cited=40, year=None),
                     W("semantic_scholar", "s1", title="Semantic Title Of This Paper", dois=["10.1234/x"], cited=31)])
    v = rows[0].view()
    assert v["title"] == "Title Nine Of This Paper"   # W2 sorts first but has no title
    assert v["year"] == 2024
    assert v["citation_counts"] == {"openalex": 40, "semantic_scholar": 31}
    assert v["ids"]["openalex"] == ["W2", "W9"]


def test_missing_count_is_null_not_zero():
    v = dedup([W("openalex", "W1")])[0][0].view()
    assert v["cited_by"] is None and v["citation_counts"] == {"openalex": None, "semantic_scholar": None}


def test_placeholder_pid_is_not_an_identifier():
    v = dedup([W("semantic_scholar", "~3", title="Only A Title Here For Now")])[0][0].view()
    assert v["ids"]["semantic_scholar"] == [] and v["link"] is None


def test_view_has_every_key():
    v = dedup([W("openalex", "W1")])[0][0].view()
    assert set(v) == {"title", "first_author", "year", "venue", "ids", "link", "cited_by",
                      "citation_counts", "sources", "zotero"}


def test_conflict_rule():
    assert conflict(W("openalex", "a", arxiv="1"), W("openalex", "b", arxiv="2"))
    assert conflict(W("openalex", "a", dois=["10.1234/a"]), W("openalex", "b", dois=["10.1234/b"]))
    assert not conflict(W("openalex", "a", dois=["10.1234/a", "10.1234/b"]), W("openalex", "b", dois=["10.1234/b"]))
    assert not conflict(W("openalex", "a", dois=["10.1234/a"]), W("openalex", "b"))
