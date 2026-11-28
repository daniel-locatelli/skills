"""Real APIs. Schema and statuses only: rankings and graphs change. Run with LIT_LIVE=1."""
import json
import os

import pytest

import lit

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(os.environ.get("LIT_LIVE") != "1", reason="set LIT_LIVE=1 to hit the real APIs")]

PROVIDER_STATES = {"ok", "not_found", "partial", "failed", "refused", "skipped"}


def call(capsys, *argv):
    code = lit.main([*argv, "--no-zotero"])
    out = capsys.readouterr().out
    return code, json.loads(out) if code == 0 else None


def check_branch(b):
    assert set(b["providers"]) == {"openalex", "semantic_scholar"}
    assert all(p["status"] in PROVIDER_STATES for p in b["providers"].values())
    for r in b["results"]:
        assert set(r["ids"]) == {"dois", "arxiv", "openalex", "semantic_scholar"}
        assert r["link"] is None or r["link"].startswith("https://")


def test_search(capsys):
    code, out = call(capsys, "search", "large language model building information modeling", "--limit", "5")
    assert code == 0
    check_branch(out)


def test_cites_text2bim(capsys):
    code, out = call(capsys, "cites", "2408.08054", "--limit", "5")
    assert code == 0
    check_branch(out)
    assert "openalex" in out["seed"]["resolved_by"]


def test_snowball_text2bim(capsys):
    code, out = call(capsys, "snowball", "2408.08054", "--limit", "3")
    assert code == 0
    check_branch(out["references"])
    check_branch(out["citations"])


def test_published_text2bim(capsys):
    code, out = call(capsys, "published", "2408.08054")
    assert code == 0
    assert out["status"] in {"published", "unknown"}   # unknown only if a source refused
    if out["status"] == "published":
        assert "10.1061/jccee5.cpeng-6386" in [c["doi"] for c in out["candidates"] if c["state"] == "confirmed"]


@pytest.mark.skipif(os.environ.get("LIT_ZOTERO_LIVE") != "1", reason="set LIT_ZOTERO_LIVE=1 and LIT_ZOTERO_IDS")
def test_zotero_presence_for_user_supplied_ids():
    import lit_zotero
    from lit_ids import parse_seed
    z, reason = lit_zotero.Zotero.connect()
    assert reason is None, reason
    ids = [s.strip() for s in os.environ.get("LIT_ZOTERO_IDS", "").split(",") if s.strip()]
    for i, raw in enumerate(ids, 1):
        seed = parse_seed(raw)
        assert z.lookup([seed.doi] if seed.doi else [], seed.arxiv)["status"] == "present", f"identifier {i} of {len(ids)} not present"
    assert z.lookup(["10.0000/made-up-searching-literature-test"], None) == {"status": "not_found"}
