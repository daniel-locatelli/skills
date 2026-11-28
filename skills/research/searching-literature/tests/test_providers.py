import urllib.parse

import lit_providers as prov
from builders import oa_list, oa_work, ss_list, ss_paper
from lit_ids import parse_seed


def query(url):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)


def test_oa_search_params_and_outcome(net, http):
    net.route("/works?", oa_list([oa_work("W1"), oa_work("W2")], count=812))
    out = prov.oa_search(http, "timber plates", 2022)
    q = query(net.urls()[0])
    assert q["search"] == ["timber plates"] and q["per_page"] == ["50"]
    assert q["filter"] == ["publication_year:>2021"]
    assert (out.status, out.fetched, out.reported_total, out.more) == ("ok", 2, 812, True)
    assert [w.rank for w in out.works] == [1, 2]


def test_oa_cites_sort_and_year_on_server(net, http):
    net.route("/works?", oa_list([oa_work("W5")]))
    prov.oa_cites(http, oa_work("W1"), "recent", 2024)
    q = query(net.urls()[0])
    assert q["filter"] == ["cites:W1,publication_year:>2023"]
    assert q["sort"] == ["publication_date:desc"] and q["per_page"] == ["100"]


def test_oa_refs_hydrates_first_300_in_batches_of_50_short_ids(net, http):
    ids = [f"W{i}" for i in range(450)]
    net.route("/works?", oa_list([]))
    out = prov.oa_refs(http, oa_work("W9", refs=ids))
    assert len(net.calls) == 6
    first = query(net.urls()[0])["filter"][0]
    assert first == "ids.openalex:" + "|".join(ids[:50])
    assert out.reported_total == 450 and out.more is True
    assert any("150 references past the first 300" in n for n in out.notes)


def test_oa_refs_keeps_openalex_order_as_rank(net, http):
    net.route("/works?", oa_list([oa_work("W3"), oa_work("W1")]))
    out = prov.oa_refs(http, oa_work("W9", refs=["W1", "W2", "W3"]))
    assert {w.pid: w.rank for w in out.works} == {"W1": 1, "W3": 3}
    assert any("1 reference IDs returned no record" in n for n in out.notes)


def test_oa_refs_failure_midway_is_partial(net, http):
    calls = {"n": 0}

    def transport(req, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            import json
            return 200, {}, json.dumps(oa_list([oa_work("W0")])).encode()
        return 429, {}, b""
    import lit_net
    lit_net.transport = transport
    out = prov.oa_refs(http, oa_work("W9", refs=[f"W{i}" for i in range(100)]))
    assert out.status == "partial" and out.reason == "HTTP 429" and out.fetched == 1
    assert any("not hydrated" in n for n in out.notes)


def test_ss_search_params_and_more(net, http):
    net.route("/paper/search", ss_list([ss_paper("p1")], next_offset=50, total=999))
    out = prov.ss_search(http, "timber", 2020)
    q = query(net.urls()[0])
    assert q["year"] == ["2020-"] and q["limit"] == ["50"]
    assert (out.status, out.reported_total, out.more) == ("ok", 999, True)


def test_ss_relations_citations_use_seed_count_and_next(net, http):
    net.route("/citations", ss_list([ss_paper("c1"), ss_paper(None, title=None)], key="citingPaper", next_offset=1000))
    out = prov.ss_relations(http, ss_paper("seed1", cited=1500), "citations")
    assert "/graph/v1/paper/seed1/citations" in net.urls()[0]
    assert query(net.urls()[0])["limit"] == ["1000"]
    assert [w.pid for w in out.works] == ["c1"]
    assert (out.reported_total, out.more) == (1500, True)


def test_ss_relations_references_use_reference_count(net, http):
    net.route("/references", ss_list([ss_paper("r1")], key="citedPaper"))
    out = prov.ss_relations(http, ss_paper("seed1", refs=40), "references")
    assert (out.reported_total, out.more, out.fetched) == (40, False, 1)


def test_refused_and_malformed_outcomes(net, http):
    net.route("/paper/search", status=429)
    assert prov.ss_search(http, "q", None).status == "refused"
    net.routes.clear()
    net.route("/works?", {"unexpected": True})
    out = prov.oa_search(http, "q", None)
    assert (out.status, out.reason) == ("failed", "unexpected response")


def test_seed_ids_and_path_encoding(net, http):
    assert prov.seed_doi(parse_seed("2408.08054")) == "10.48550/arXiv.2408.08054"
    assert prov.ss_seed_id(parse_seed("hep-th/9901001")) == "ARXIV:hep-th/9901001"
    net.route("api.semanticscholar.org", ss_paper("x"))
    prov.ss_get_paper(http, parse_seed("hep-th/9901001"))
    assert "/graph/v1/paper/ARXIV:hep-th%2F9901001?" in net.urls()[0]


def test_outcome_view():
    o = prov.Outcome(status="refused", reason="HTTP 429")
    assert o.view() == {"status": "refused", "fetched": 0, "reported_total": None, "more": None, "reason": "HTTP 429"}
    assert "reason" not in prov.Outcome(status="ok").view()
