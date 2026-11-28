from lit_merge import Row
from lit_rank import filter_year, rank, rrf
from lit_work import Work


def R(pid, cited=None, year=2024, title="T", ranks=None):
    ranks = ranks or {"openalex": 1}
    return Row([Work(p, f"{pid}{p[0]}", r, title, "Ada Lovelace", year, None, (), None, cited)
                for p, r in ranks.items()])


def titles(rows):
    return [r.works[0].pid for r in rows]


def test_filter_year_drops_missing_years():
    rows = [R("a", year=2020), R("b", year=2024), R("c", year=None)]
    assert titles(filter_year(rows, 2022)) == ["bo"]
    assert len(filter_year(rows, None)) == 3


def test_cited_order_unknowns_last_then_year_then_title_then_key():
    rows = [R("a", cited=None), R("b", cited=5, year=2020), R("c", cited=5, year=2023), R("d", cited=9)]
    assert titles(rank(rows, "cited")) == ["do", "co", "bo", "ao"]


def test_recent_order():
    rows = [R("a", year=2020, cited=100), R("b", year=None), R("c", year=2025, cited=1)]
    assert titles(rank(rows, "recent")) == ["co", "ao", "bo"]


def test_rrf_rewards_agreement():
    both = R("x", ranks={"openalex": 3, "semantic_scholar": 3})
    one = R("y", ranks={"openalex": 3})
    assert rrf(both) > rrf(one)
    assert titles(rank([one, both], "relevance")) == ["xo", "yo"]


def test_full_ties_break_on_row_key():
    a, b = R("b"), R("a")
    assert titles(rank([a, b], "cited")) == ["ao", "bo"]
