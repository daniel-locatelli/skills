import json

import pytest

import lit
import lit_published as pub
import lit_zotero
from builders import oa_loc, oa_work, ss_paper
from lit_ids import parse_seed
from lit_net import LookupFailed

ARXIV_OK = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
<entry><id>http://arxiv.org/abs/2401.00001v1</id><title>T</title>{doi}</entry></feed>"""
ARXIV_EMPTY = b'<feed xmlns="http://www.w3.org/2005/Atom"></feed>'
SEED = parse_seed("2401.00001")


def arxiv_feed(doi=None):
    return ARXIV_OK.replace(b"{doi}", f"<arxiv:doi>{doi}</arxiv:doi>".encode() if doi else b"")


def preprint_loc():
    return oa_loc("10.48550/arXiv.2401.00001", "repository", "submittedVersion", "arXiv")


def routes(net, arxiv=None, oa=None, ss=None, extra=()):
    for frag, body, status in extra:
        net.route(frag, body, status)
    net.route("export.arxiv.org", arxiv if arxiv is not None else arxiv_feed())
    if oa is not None:
        net.route("/works/doi:10.48550/arXiv.2401.00001", oa)
    if ss is not None:
        net.route("/graph/v1/paper/ARXIV:2401.00001", ss)


def test_confirmed_journal_version(net, http):
    work = oa_work("W1", doi="10.1234/j", arxiv="2401.00001", locations=[oa_loc("10.1234/j"), preprint_loc()])
    routes(net, oa=work, ss=ss_paper("s", arxiv="2401.00001"))
    out = pub.run(http, SEED)
    assert out["status"] == "published"
    assert out["candidates"] == [{"doi": "10.1234/j", "named_by": ["openalex"], "state": "confirmed", "reason": None,
                                  "venue": "Journal of Tests", "year": 2024, "source_type": "journal",
                                  "version": "publishedVersion"}]


@pytest.mark.parametrize("loc,state", [
    (oa_loc("10.1234/j", "journal", "acceptedVersion"), "rejected"),
    (oa_loc("10.1234/j", "repository", "publishedVersion"), "rejected"),
    (oa_loc("10.1234/j", "journal", None), "unverified"),
    (oa_loc("10.1234/j", None, "publishedVersion"), "unverified"),
])
def test_location_predicate(loc, state):
    assert pub.judge(oa_work("W1", locations=[loc]), "10.1234/j")["state"] == state


def test_evidence_from_another_location_never_confirms():
    work = oa_work("W1", locations=[oa_loc("10.5281/zenodo.1", "repository", "publishedVersion"), oa_loc("10.1234/j")])
    assert pub.judge(work, "10.5281/zenodo.1")["state"] == "rejected"
    assert pub.judge(work, "10.1234/j")["state"] == "confirmed"
    assert pub.judge(work, "10.9999/none")["state"] == "unverified"


def test_only_zenodo_doi_is_not_found(net, http):
    work = oa_work("W1", arxiv="2401.00001", locations=[
        preprint_loc(), oa_loc("10.5281/zenodo.1", "repository", "submittedVersion", "Zenodo")])
    routes(net, oa=work, ss=ss_paper("s", arxiv="2401.00001"))
    out = pub.run(http, SEED)
    assert out["status"] == "not_found"
    assert [c["state"] for c in out["candidates"]] == ["rejected"]


def test_semantic_scholar_candidate_is_looked_up_at_openalex(net, http):
    routes(net, oa=oa_work("W1", arxiv="2401.00001", locations=[preprint_loc()]),
           ss=ss_paper("s", arxiv="2401.00001", doi="10.2222/conf", types=["Conference"]),
           extra=[("/works/doi:10.2222/conf", oa_work("W2", locations=[oa_loc("10.2222/conf", "conference")]), 200)])
    out = pub.run(http, SEED)
    assert out["status"] == "published"
    assert out["candidates"][0]["named_by"] == ["semantic_scholar"]


def test_candidate_not_indexed_is_unverified_and_unknown(net, http):
    routes(net, arxiv=arxiv_feed("10.3333/ghost"), oa=oa_work("W1", arxiv="2401.00001", locations=[preprint_loc()]),
           ss=ss_paper("s", arxiv="2401.00001"))
    out = pub.run(http, SEED)
    assert out["status"] == "unknown"
    assert out["candidates"][0] == {"doi": "10.3333/ghost", "named_by": ["arxiv"], "state": "unverified",
                                    "reason": "not indexed by OpenAlex", "venue": None, "year": None,
                                    "source_type": None, "version": None}


def test_source_failure_without_evidence_is_unknown(net, http):
    routes(net, arxiv=b"", oa=oa_work("W1", arxiv="2401.00001", locations=[preprint_loc()]),
           ss=ss_paper("s", arxiv="2401.00001"))
    net.routes.insert(0, ("export.arxiv.org", 503, {}, b""))
    out = pub.run(http, SEED)
    assert out["status"] == "unknown" and out["sources"]["arxiv"]["status"] == "failed"


def test_two_confirmed_versions_warn(net, http):
    work = oa_work("W1", arxiv="2401.00001", locations=[oa_loc("10.1234/j"), oa_loc("10.2222/c", "conference"),
                                                       preprint_loc()])
    routes(net, oa=work, ss=ss_paper("s", arxiv="2401.00001"))
    out = pub.run(http, SEED)
    assert out["status"] == "published" and len(out["candidates"]) == 2
    assert out["warnings"] == ["several versions of record: 10.1234/j, 10.2222/c"]


def test_unknown_everywhere_raises(net, http):
    routes(net, arxiv=ARXIV_EMPTY)
    with pytest.raises(LookupFailed):
        pub.run(http, SEED)


def test_cli_published_rejects_journal_doi(net, clock, monkeypatch, capsys):
    monkeypatch.setattr(lit_zotero, "load_zot", lambda dirs=None: None)
    assert lit.main(["published", "10.1061/jccee5.cpeng-6386"]) == 2
    assert "published takes an arXiv ID" in capsys.readouterr().err


def test_cli_published_envelope(net, clock, monkeypatch, capsys):
    monkeypatch.setattr(lit, "make_http", lambda: lit.Http(lit.Budget(clock=clock), sleep=clock.sleep))
    work = oa_work("W1", doi="10.1234/j", arxiv="2401.00001", locations=[oa_loc("10.1234/j"), preprint_loc()])
    routes(net, oa=work, ss=ss_paper("s", arxiv="2401.00001"))
    assert lit.main(["published", "https://arxiv.org/abs/2401.00001v2"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema_version"] == 1 and out["command"] == "published"
    assert out["seed"] == {"input": "https://arxiv.org/abs/2401.00001v2", "arxiv": "2401.00001"}
    assert set(out["sources"]) == {"arxiv", "openalex", "semantic_scholar"}
    assert out["note"] == pub.NOTE


def _base(net, arxiv=None, ss=None, oa=None):
    routes(net, arxiv=arxiv,
           oa=oa or oa_work("W1", arxiv="2401.00001", locations=[preprint_loc()]),
           ss=ss if ss is not None else ss_paper("s", arxiv="2401.00001"))


@pytest.mark.parametrize("body", [
    b'<?xml version="1.0" encoding="bogus"?><a/>',
    b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>x',
    b"<html><body>maint</body></html>",
])
def test_unusable_arxiv_body_fails_only_that_source(net, http, body):
    _base(net, arxiv=body)
    out = pub.run(http, SEED)
    assert out["sources"]["arxiv"] == {"status": "failed", "reason": "unexpected response"}
    assert out["status"] == "unknown"
    assert "arxiv: unexpected response" in out["warnings"]


def test_valid_feed_without_entry_is_still_not_found(net, http):
    _base(net, arxiv=ARXIV_EMPTY)
    out = pub.run(http, SEED)
    assert out["sources"]["arxiv"]["status"] == "not_found"
    assert out["status"] == "not_found"


def test_arxiv_doi_field_with_two_dois_gives_two_candidates(net, http):
    _base(net, arxiv=arxiv_feed("10.1234/a 10.5678/b"))
    out = pub.run(http, SEED)
    assert [c["doi"] for c in out["candidates"]] == ["10.1234/a", "10.5678/b"]
    assert all(c["named_by"] == ["arxiv"] for c in out["candidates"])


def test_unparsable_semantic_scholar_doi_is_unknown_with_warning(net, http):
    _base(net, ss=ss_paper("s", arxiv="2401.00001", doi="not a doi"))
    out = pub.run(http, SEED)
    assert out["status"] == "unknown"
    assert "semantic_scholar: unparsable DOI" in out["warnings"]


def test_unparsable_arxiv_doi_is_unknown_with_warning(net, http):
    _base(net, arxiv=arxiv_feed("garbage"))
    out = pub.run(http, SEED)
    assert out["status"] == "unknown" and "arxiv: unparsable DOI" in out["warnings"]


def test_arxiv_own_doi_is_not_a_warning(net, http):
    _base(net, ss=ss_paper("s", arxiv="2401.00001", doi="10.48550/arXiv.2401.00001"))
    out = pub.run(http, SEED)
    assert out["status"] == "not_found" and out["warnings"] == []


def test_unparsable_openalex_location_doi_is_unknown_with_warning(net, http):
    bad = oa_loc("x", "repository", "submittedVersion")
    bad["doi"] = "not a doi"
    _base(net, oa=oa_work("W1", arxiv="2401.00001", locations=[preprint_loc(), bad]))
    out = pub.run(http, SEED)
    assert out["status"] == "unknown" and "openalex: unparsable DOI" in out["warnings"]


def test_malformed_openalex_locations_do_not_abort(net, http):
    broken_source = oa_loc("10.9999/x")
    broken_source["source"] = "x"
    nondoi = oa_loc("10.9999/y")
    nondoi["doi"] = 42
    work = oa_work("W1", doi="10.1234/j", arxiv="2401.00001",
                   locations=["garbage", None, broken_source, nondoi, oa_loc("10.1234/j"), preprint_loc()])
    _base(net, oa=work)
    out = pub.run(http, SEED)
    assert out["status"] == "published"
    by = {c["doi"]: c for c in out["candidates"]}
    assert by["10.1234/j"]["state"] == "confirmed"
    assert by["10.9999/x"]["state"] == "unverified"


def test_judge_survives_malformed_locations():
    work = oa_work("W1", locations=["garbage", {"doi": 7}, {"doi": "https://doi.org/10.1/a", "source": "x"}])
    assert pub.judge(work, "10.1/a")["state"] == "unverified"


def test_one_source_failed_and_rest_rejected_is_unknown(net, http):
    work = oa_work("W1", arxiv="2401.00001", locations=[
        preprint_loc(), oa_loc("10.5281/zenodo.1", "repository", "submittedVersion", "Zenodo")])
    _base(net, arxiv=b"", oa=work)
    net.routes.insert(0, ("export.arxiv.org", 503, {}, b""))
    out = pub.run(http, SEED)
    assert [c["state"] for c in out["candidates"]] == ["rejected"]
    assert out["sources"]["arxiv"]["status"] == "failed"
    assert out["status"] == "unknown"


def test_badly_typed_location_fields_are_unverified_not_a_crash():
    bad = oa_loc("10.1234/j", source_type=["journal"], version=["publishedVersion"], name=["x"])
    work = oa_work("W1", arxiv="2401.00001", locations=[bad])
    work["publication_year"] = "2021"
    out = pub.judge(work, "10.1234/j")
    assert out["state"] == "unverified"
    assert out["year"] is None and out["venue"] is None and out["source_type"] is None
