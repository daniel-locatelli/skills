import json

import pytest

import lit
import lit_zotero
from builders import oa_list, oa_work, ss_list, ss_paper

OA_SEED = "/works/doi:10.48550/arXiv.2408.08054"
SS_SEED = "/graph/v1/paper/ARXIV:2408.08054"


@pytest.fixture(autouse=True)
def no_zotero_module(monkeypatch):
    monkeypatch.setattr(lit_zotero, "load_zot", lambda dirs=None: None)


@pytest.fixture
def run(net, clock, monkeypatch, capsys):
    monkeypatch.setattr(lit, "make_http", lambda: lit.Http(lit.Budget(clock=clock), sleep=clock.sleep))

    def _run(*argv):
        code = lit.main(list(argv))
        out, err = capsys.readouterr()
        return code, (json.loads(out) if out.strip().startswith("{") else out), err
    return _run


def seed_routes(net, oa=True, ss=True):
    if oa:
        net.route(OA_SEED, oa_work("W100", doi="10.1234/seed", arxiv="2408.08054", refs=["W1", "W2"]))
    if ss:
        net.route(SS_SEED + "?", ss_paper("seedss", arxiv="2408.08054", cited=2, refs=2))


def test_search_merges_and_ranks(net, run):
    net.route("api.openalex.org/works?", oa_list([oa_work("W1", doi="10.1234/a", title="Alpha Beta Gamma Delta"),
                                                   oa_work("W2", doi="10.1234/b", title="Other Paper On Timber")]))
    net.route("/paper/search", ss_list([ss_paper("s1", doi="10.1234/a", title="Alpha Beta Gamma Delta")], total=1))
    code, out, _ = run("search", "alpha beta")
    assert code == 0
    assert out["schema_version"] == 1 and out["command"] == "search" and out["seed"] is None
    assert out["query"] == "alpha beta"
    assert [r["ids"]["dois"] for r in out["results"]] == [["10.1234/a"], ["10.1234/b"]]
    assert out["results"][0]["sources"] == ["openalex", "semantic_scholar"]
    assert out["partial"] is False and out["cut"] == {"value": False, "kept": 2, "before_cut": 2}
    assert out["note"] == lit.NOTE


def test_search_with_one_provider_refused_is_partial(net, run):
    net.route("api.openalex.org/works?", oa_list([oa_work("W1")]))
    net.route("/paper/search", status=429)
    code, out, _ = run("search", "q")
    assert code == 0 and out["partial"] is True
    assert out["providers"]["semantic_scholar"]["status"] == "refused"
    assert "semantic_scholar: HTTP 429" in out["warnings"]
    assert out["incomplete"]["value"] is True


def test_search_zero_results_is_success(net, run):
    net.route("api.openalex.org/works?", oa_list([]))
    net.route("/paper/search", ss_list([], total=0))
    code, out, _ = run("search", "nothing")
    assert code == 0 and out["results"] == [] and out["partial"] is False


def test_search_both_failing_exits_1(net, run):
    net.route("api.openalex.org", status=500).route("api.semanticscholar.org", status=500)
    code, _, err = run("search", "q")
    assert code == 1 and err.strip() == ("lookup failed: no provider returned the search "
                                         "(openalex failed (HTTP 500); semantic_scholar failed (HTTP 500))")


def test_cites_resolves_seed_and_reports_counts(net, run):
    seed_routes(net)
    net.route("filter=cites", oa_list([oa_work("W7", doi="10.1234/c", cited=4)], count=1))
    net.route("/citations", ss_list([ss_paper("c1", doi="10.1234/c", cited=6),
                                     ss_paper("c2", doi="10.1234/d", cited=1)], key="citingPaper"))
    code, out, _ = run("cites", "2408.08054", "--limit", "1")
    assert code == 0 and out["command"] == "cites" and out["query"] is None
    assert out["seed"]["input"] == "2408.08054"
    assert out["seed"]["resolved_by"] == ["openalex", "semantic_scholar"]
    assert out["seed"]["ids"]["arxiv"] == "2408.08054" and out["seed"]["ids"]["dois"] == ["10.1234/seed"]
    assert out["results"][0]["cited_by"] == 6
    assert out["cut"] == {"value": True, "kept": 1, "before_cut": 2}
    assert out["incomplete"]["value"] is False


def test_seed_not_found_at_one_provider_is_not_partial(net, run):
    seed_routes(net, ss=False)
    net.route("filter=cites", oa_list([oa_work("W7")]))
    code, out, _ = run("cites", "2408.08054")
    assert code == 0
    assert out["providers"]["semantic_scholar"]["status"] == "not_found"
    assert out["partial"] is False and out["seed"]["resolved_by"] == ["openalex"]


def test_seed_unknown_everywhere_exits_1(net, run):
    code, _, err = run("cites", "2408.08054")
    assert code == 1 and err.startswith("lookup failed: seed not resolved")


def test_seed_resolved_but_lists_fail_exits_1(net, run):
    seed_routes(net)
    net.route("filter=cites", status=500).route("/citations", status=500)
    code, _, err = run("cites", "2408.08054")
    assert code == 1 and err.startswith("lookup failed: no provider returned the citations (")
    assert "openalex" in err and "semantic_scholar" in err and "HTTP" in err


def test_empty_list_from_resolved_seed_is_success(net, run):
    seed_routes(net)
    net.route("filter=cites", oa_list([])).route("/citations", ss_list([], key="citingPaper"))
    code, out, _ = run("cites", "2408.08054")
    assert code == 0 and out["results"] == []


def test_partial_then_year_filter_to_zero_stays_success(net, run):
    seed_routes(net, ss=False)
    net.route("filter=cites", oa_list([oa_work("W7", year=2001)], count=500))
    code, out, _ = run("cites", "2408.08054", "--from-year", "2020")
    assert code == 0 and out["results"] == []
    assert out["incomplete"]["value"] is True


def test_refs_uses_openalex_hydration_and_semantic_scholar_references(net, run):
    seed_routes(net)
    net.route("ids.openalex", oa_list([oa_work("W1", doi="10.1234/r1"), oa_work("W2", doi="10.1234/r2")]))
    net.route("/references", ss_list([ss_paper("r1", doi="10.1234/r1")], key="citedPaper"))
    code, out, _ = run("refs", "2408.08054")
    assert code == 0 and out["command"] == "refs" and len(out["results"]) == 2


def test_snowball_branches_carry_status(net, run):
    seed_routes(net)
    net.route("ids.openalex", oa_list([oa_work("W1", doi="10.1234/r1")]))
    net.route("/references", ss_list([], key="citedPaper"))
    net.route("filter=cites", status=429).route("/citations", status=429)
    code, out, _ = run("snowball", "2408.08054")
    assert code == 0
    assert out["references"]["status"] == "ok" and len(out["references"]["results"]) == 1
    assert out["citations"]["status"] == "failed" and out["citations"]["results"] == []
    assert out["citations"]["partial"] is True
    assert "results" not in out and "providers" not in out


@pytest.mark.parametrize("argv", [["search", "q", "--limit", "0"], ["search", "q", "--limit", "101"],
                                  ["cites", "not a seed"]])
def test_bad_input_exits_2(run, argv):
    with pytest.raises(SystemExit) as e:
        code, _, _ = run(*argv)
        raise SystemExit(code)
    assert e.value.code == 2


def test_bad_seed_message_names_input(run, capsys):
    code, _, err = run("cites", "not a seed")
    assert code == 2 and err.strip() == "unsupported seed: not a seed"


@pytest.mark.parametrize("body", [[], {"display_name": "x"}])
def test_malformed_openalex_seed_fails_that_provider_only(net, run, body):
    net.route(OA_SEED, body)
    net.route(SS_SEED + "?", ss_paper("seedss", arxiv="2408.08054", cited=2, refs=2))
    net.route("/citations", ss_list([ss_paper("c1", doi="10.1234/c")], key="citingPaper"))
    code, out, _ = run("cites", "2408.08054", "--no-zotero")
    assert code == 0
    assert out["providers"]["openalex"]["status"] == "failed"
    assert out["providers"]["openalex"]["reason"] == "unexpected response"
    assert out["partial"] is True and out["seed"]["resolved_by"] == ["semantic_scholar"]
    assert [r["ids"]["dois"] for r in out["results"]] == [["10.1234/c"]]


@pytest.mark.parametrize("body", [[], {"title": "x"}, {"paperId": 5}])
def test_malformed_semantic_scholar_seed_fails_that_provider_only(net, run, body):
    net.route(OA_SEED, oa_work("W100", doi="10.1234/seed", arxiv="2408.08054"))
    net.route(SS_SEED + "?", body)
    net.route("filter=cites", oa_list([oa_work("W7", doi="10.1234/c")]))
    code, out, _ = run("cites", "2408.08054", "--no-zotero")
    assert code == 0
    assert out["providers"]["semantic_scholar"]["status"] == "failed"
    assert out["providers"]["semantic_scholar"]["reason"] == "unexpected response"
    assert out["partial"] is True and len(out["results"]) == 1


def test_snowball_neither_branch_ok_exits_1(net, run):
    seed_routes(net)
    net.route("ids.openalex", status=500).route("/references", status=500)
    net.route("filter=cites", status=500).route("/citations", status=500)
    code, _, err = run("snowball", "2408.08054")
    assert code == 1 and err.startswith("lookup failed: no provider returned references or citations (")
    assert "references: openalex" in err and "citations: semantic_scholar" in err


def test_snowball_merge_warnings_carry_branch_prefix(net, run):
    seed_routes(net)
    # shared arXiv id but different DOIs -> merge conflict warning
    net.route("ids.openalex", oa_list([oa_work("W1", doi="10.1234/r1", arxiv="2001.00001")]))
    net.route("/references", ss_list([ss_paper("r1", doi="10.1234/other", arxiv="2001.00001")], key="citedPaper"))
    net.route("filter=cites", oa_list([])).route("/citations", ss_list([], key="citingPaper"))
    code, out, _ = run("snowball", "2408.08054", "--no-zotero")
    assert code == 0
    merge = [w for w in out["warnings"] if "conflict" in w]
    assert merge, out["warnings"]
    assert all(w.startswith(("references: ", "citations: ")) for w in out["warnings"])


def test_cites_recent_sort_goes_to_openalex(net, run):
    seed_routes(net, ss=False)
    net.route("filter=cites", oa_list([]))
    run("cites", "2408.08054", "--sort", "recent")
    assert any("sort=publication_date%3Adesc" in u for u in net.urls())


def test_zotero_state_present_in_every_row(net, run, monkeypatch):
    net.route("api.openalex.org/works?", oa_list([oa_work("W1", doi="10.1234/a")]))
    net.route("/paper/search", ss_list([]))
    code, out, _ = run("search", "q", "--no-zotero")
    assert out["results"][0]["zotero"] == {"status": "skipped", "reason": "--no-zotero"}
    code, out, _ = run("search", "q")
    assert out["results"][0]["zotero"] == {"status": "unavailable", "reason": "using-zotero not installed"}


def test_keys_never_reach_output(net, run, monkeypatch, capsys):
    monkeypatch.setenv("OPENALEX_API_KEY", "oa-SECRET-1")
    monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "ss-SECRET-2")
    net.route("api.openalex.org", status=401).route("api.semanticscholar.org", status=403)
    code, out, err = run("search", "q")
    assert code == 1
    assert "SECRET" not in json.dumps(out) + err
    assert all("SECRET" not in u for u in net.urls())


def test_keys_never_reach_output_on_success(net, run, monkeypatch, capsys):
    monkeypatch.setenv("OPENALEX_API_KEY", "oa-SECRET-1")
    monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "ss-SECRET-2")
    net.route("api.openalex.org/works?", oa_list([oa_work("W1", doi="10.1234/a")]))
    net.route("/paper/search", ss_list([ss_paper("s1", doi="10.1234/b")]))
    code, out, err = run("search", "q")
    assert code == 0 and out["results"]
    assert "SECRET" not in json.dumps(out) + err
    assert all("SECRET" not in u for u in net.urls())


def test_table_end_to_end_renders_markdown(net, run):
    net.route("api.openalex.org/works?", oa_list([oa_work("W1", doi="10.1234/a", title="Alpha Beta Gamma Delta")]))
    net.route("/paper/search", ss_list([], total=0))
    code, out, _ = run("search", "alpha", "--table")
    assert code == 0 and isinstance(out, str)
    assert out.startswith("| # | Title |") and "Alpha Beta Gamma Delta" in out


def test_render_error_is_a_message_not_a_traceback(net, run, monkeypatch):
    import lit_render
    net.route("api.openalex.org/works?", oa_list([oa_work("W1")]))
    net.route("/paper/search", ss_list([], total=0))
    monkeypatch.setattr(lit_render, "render", lambda out: out["missing"])
    code, out, err = run("search", "q", "--table")
    assert code == 1 and "render failed" in err and "Traceback" not in err


def test_search_both_refused_names_each_reason(net, run):
    net.route("api.openalex.org", status=429).route("api.semanticscholar.org", status=429)
    code, _, err = run("search", "q")
    assert code == 1
    assert "openalex refused (HTTP 429)" in err and "semantic_scholar refused (HTTP 429)" in err


def test_output_survives_a_cp1252_stdout(net, run, monkeypatch):
    import io
    import sys
    net.route("api.openalex.org/works?", oa_list([oa_work("W1", doi="10.1234/a", title="Non‐linear — timber")]))
    net.route("/paper/search", ss_list([], total=0))
    raw = io.BytesIO()
    wrapper = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", wrapper)
    for extra in ([], ["--table"]):
        raw.seek(0), raw.truncate()
        assert lit.main(["search", "q"] + extra) == 0
        wrapper.flush()
        text = raw.getvalue().decode("utf-8")
        assert "‐" in text and "—" in text


def test_stderr_survives_a_cp1252_stderr(run, monkeypatch):
    import io
    import sys
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(raw, encoding="cp1252"))
    assert lit.main(["cites", "bad‐seed—x"]) == 2
    sys.stderr.flush()
    assert "‐" in raw.getvalue().decode("utf-8")


# --- type-safe record mappers: a malformed field never crashes or leaks a wrong type ---------------

def _bad_oa_authorships():
    w = oa_work("W1", doi="10.1234/a"); w["authorships"] = [None]; return w


def _bad_oa_name():
    w = oa_work("W1", doi="10.1234/a"); w["display_name"] = ["x"]; return w


def _bad_ss_authors():
    p = ss_paper("s1", doi="10.1234/a"); p["authors"] = [None]; return p


def _bad_ss_count():
    p = ss_paper("s1", doi="10.1234/a"); p["citationCount"] = "5"; return p


def _bad_ss_year():
    p = ss_paper("s1", doi="10.1234/a"); p["year"] = "2021"; return p


def _typed(rows):
    for r in rows:
        assert r["year"] is None or (isinstance(r["year"], int) and not isinstance(r["year"], bool))
        assert r["cited_by"] is None or (isinstance(r["cited_by"], int) and not isinstance(r["cited_by"], bool))


@pytest.mark.parametrize("flags", [[], ["--from-year", "2000"]])
@pytest.mark.parametrize("bad", [_bad_ss_authors, _bad_ss_count, _bad_ss_year])
def test_malformed_ss_record_keeps_openalex_rows(net, run, bad, flags):
    net.route("api.openalex.org/works?", oa_list([oa_work("W9", doi="10.1234/ok", title="Valid Row Here Ok")]))
    net.route("/paper/search", ss_list([bad()], total=1))
    code, out, err = run("search", "q", "--no-zotero", *flags)
    assert code == 0 and "Traceback" not in err
    assert "10.1234/ok" in [d for r in out["results"] for d in r["ids"]["dois"]]
    _typed(out["results"])


@pytest.mark.parametrize("bad", [_bad_oa_authorships, _bad_oa_name])
def test_malformed_oa_record_keeps_ss_rows(net, run, bad):
    net.route("api.openalex.org/works?", oa_list([bad()]))
    net.route("/paper/search", ss_list([ss_paper("s9", doi="10.1234/ok", title="Valid Row Here Ok")], total=1))
    code, out, err = run("search", "q", "--no-zotero")
    assert code == 0 and "Traceback" not in err
    assert "10.1234/ok" in [d for r in out["results"] for d in r["ids"]["dois"]]
    _typed(out["results"])


def test_non_dict_citing_paper_fails_that_provider_only(net, run):
    seed_routes(net)
    net.route("filter=cites", oa_list([oa_work("W7", doi="10.1234/c")]))
    net.route("/citations", ss_list([{"citingPaper": "oops"}]))
    code, out, _ = run("cites", "2408.08054", "--no-zotero")
    assert code == 0
    assert out["providers"]["semantic_scholar"] == {"status": "failed", "fetched": 0, "reported_total": 2,
                                                    "more": None, "reason": "unexpected response"}
    assert len(out["results"]) == 1


def test_programming_error_reports_type_name_only(net, run, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(lit.prov, "oa_search", boom)
    code, _, err = run("search", "q")
    assert code == 1 and err.strip() == "lookup failed: internal error (RuntimeError)"
    assert "secret" not in err and "Traceback" not in err
