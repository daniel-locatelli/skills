import types

import pytest

import lit_zotero
from lit_merge import Row
from lit_work import Work
from lit_zotero import Zotero, arxiv_text_match, arxiv_url_match, candidate_dirs, enrich


def row(dois=(), arxiv=None):
    return Row([Work("openalex", "W1", 1, "T", None, None, None, tuple(dois), arxiv, None)])


def fake_zot(doi_hits=None, search_rows=(), fail_after=None):
    calls = {"n": 0}

    def tick():
        calls["n"] += 1
        if fail_after is not None and calls["n"] > fail_after:
            raise OSError("Zotero went away")

    def find_doi(cfg, doi):
        tick()
        assert cfg["autoLaunch"] is False
        return [{"key": (doi_hits or {})[doi]}] if doi in (doi_hits or {}) else []

    def get_json(cfg, path, query=None, what=""):
        tick()
        return list(search_rows)

    return types.SimpleNamespace(load_config=lambda: {"port": 23119}, find_doi=find_doi, get_json=get_json, calls=calls)


def use(monkeypatch, zot):
    monkeypatch.setattr(lit_zotero, "load_zot", lambda dirs=None: zot)


def test_doi_hit_is_present(monkeypatch):
    use(monkeypatch, fake_zot({"10.1234/a": "ABCD1234"}))
    r = row(["10.1234/a"])
    enrich([r], True)
    assert r.zotero == {"status": "present", "key": "ABCD1234"}


def test_arxiv_doi_then_search(monkeypatch):
    rows = [{"key": "K1", "data": {"key": "K1", "url": "https://arxiv.org/abs/2408.08054v2"}}]
    use(monkeypatch, fake_zot(search_rows=rows))
    r = row(arxiv="2408.08054")
    enrich([r], True)
    assert r.zotero == {"status": "present", "key": "K1"}


def test_no_match_is_not_found(monkeypatch):
    use(monkeypatch, fake_zot())
    r = row(["10.1234/zzz"], "2401.00001")
    enrich([r], True)
    assert r.zotero == {"status": "not_found"}


def test_row_without_identifiers_is_skipped(monkeypatch):
    use(monkeypatch, fake_zot())
    r = row()
    enrich([r], True)
    assert r.zotero == {"status": "skipped", "reason": "no supported identifiers"}


def test_disabled_is_skipped():
    r = row(["10.1234/a"])
    enrich([r], False)
    assert r.zotero == {"status": "skipped", "reason": "--no-zotero"}


def test_missing_or_incompatible_zot_is_unavailable(monkeypatch):
    use(monkeypatch, None)
    r = row(["10.1234/a"])
    enrich([r], True)
    assert r.zotero == {"status": "unavailable", "reason": "using-zotero not installed"}
    use(monkeypatch, types.SimpleNamespace(load_config=dict))
    enrich([r], True)
    assert r.zotero["status"] == "unavailable" and "incompatible" in r.zotero["reason"]


def test_failure_midway_marks_that_row_and_later_rows(monkeypatch):
    use(monkeypatch, fake_zot(fail_after=2))
    rows = [row([f"10.1234/{i}"]) for i in range(4)]
    enrich(rows, True)
    assert [r.zotero["status"] for r in rows] == ["not_found", "not_found", "unavailable", "unavailable"]


@pytest.mark.parametrize("url,ok", [
    ("https://arxiv.org/abs/2408.08054", True), ("http://www.arxiv.org/abs/2408.08054v3", True),
    ("https://arxiv.org/pdf/2408.08054v1.pdf", True), ("https://arxiv.org/pdf/2408.08054", True),
    ("https://evil-arxiv.org/abs/2408.08054", False), ("https://arxiv.org.evil.example/abs/2408.08054", False),
    ("https://arxiv.org/abs/2408.080541", False), ("https://arxiv.org/abs/2408.08054/extra", False),
    (None, False),
])
def test_arxiv_url_match(url, ok):
    assert arxiv_url_match(url, "2408.08054") is ok


def test_arxiv_url_prefix_of_id_does_not_match():
    assert not arxiv_url_match("https://arxiv.org/abs/2408.08054", "2408.0805")


@pytest.mark.parametrize("text,ok", [
    ("arXiv:2408.08054", True), ("arXiv: 2408.08054v2", True), ("DOI: 10.48550/arXiv.2408.08054", True),
    ("arXiv:2408.080541", False), ("arXiv:2408.08054.1", False), ("see 2408.08054", False), (None, False),
])
def test_arxiv_text_match(text, ok):
    assert arxiv_text_match(text, "2408.08054") is ok


def test_legacy_id_matches_as_literal():
    assert arxiv_text_match("arXiv:hep-th/9901001", "hep-th/9901001")
    assert not arxiv_text_match("arXiv:hep-thX9901001", "hep-th/9901001")
    assert not arxiv_text_match("arXiv:hep-th/99010012", "hep-th/9901001")


def test_candidate_dirs_cover_repo_and_sibling_layouts(tmp_path):
    f = tmp_path / "skills" / "research" / "searching-literature" / "scripts" / "lit_zotero.py"
    dirs = candidate_dirs(f)
    assert dirs == [tmp_path / "skills" / "zotero" / "using-zotero" / "scripts",
                    tmp_path / "skills" / "research" / "using-zotero" / "scripts"]


def test_real_zot_module_loads_and_is_compatible(monkeypatch, tmp_path):
    cfg = tmp_path / "zotero.config.json"
    cfg.write_text('{"port": 23119, "keyFile": "' + (tmp_path / "key").as_posix() + '"}', encoding="utf-8")
    monkeypatch.setenv("ZOTERO_CONFIG", str(cfg))
    zot = lit_zotero.load_zot()
    assert zot is not None, "repo layout: skills/zotero/using-zotero/scripts/zot.py"
    z, reason = Zotero.connect(zot)
    assert reason is None and z.cfg["autoLaunch"] is False


IMPORT_FAILED = "using-zotero incompatible (import failed)"


@pytest.mark.parametrize("body", ["import no_such_module_xyz\n", "def broken(:\n"])
def test_zot_import_failure_is_unavailable_with_fixed_reason(monkeypatch, tmp_path, body):
    (tmp_path / "zot.py").write_text(body, encoding="utf-8")
    assert Zotero.connect(dirs=[tmp_path]) == (None, IMPORT_FAILED)
    monkeypatch.setattr(lit_zotero, "candidate_dirs", lambda file=None: [tmp_path])
    rows = [row(["10.1234/a"]), row(["10.1234/b"])]
    enrich(rows, True)
    assert all(r.zotero == {"status": "unavailable", "reason": IMPORT_FAILED} for r in rows)


@pytest.mark.parametrize("loader", [lambda: [], lambda: None, lambda: "x"])
def test_non_dict_config_is_unavailable(monkeypatch, loader):
    zot = fake_zot()
    zot.load_config = loader
    use(monkeypatch, zot)
    r = row(["10.1234/a"])
    enrich([r], True)
    assert r.zotero == {"status": "unavailable", "reason": "using-zotero config unreadable"}


def test_load_config_raising_is_unavailable_with_fixed_reason(monkeypatch):
    zot = fake_zot()

    def boom():
        raise RuntimeError("secret /path/detail")
    zot.load_config = boom
    use(monkeypatch, zot)
    r = row(["10.1234/a"])
    enrich([r], True)
    assert r.zotero == {"status": "unavailable", "reason": "using-zotero config unreadable"}


def test_hit_without_key_is_not_present(monkeypatch):
    rows = [{"data": {"url": "https://arxiv.org/abs/2408.08054"}}]
    use(monkeypatch, fake_zot(search_rows=rows))
    r = row(arxiv="2408.08054")
    enrich([r], True)
    assert r.zotero == {"status": "not_found"}


def test_lookalike_host_in_search_is_not_found(monkeypatch):
    rows = [{"key": "K1", "data": {"key": "K1", "url": "https://evil-arxiv.org/abs/2408.08054"}}]
    use(monkeypatch, fake_zot(search_rows=rows))
    r = row(arxiv="2408.08054")
    enrich([r], True)
    assert r.zotero == {"status": "not_found"}


def test_search_failure_after_doi_lookup_is_unavailable(monkeypatch):
    use(monkeypatch, fake_zot(fail_after=1))   # find_doi ok, search raises
    r = row(arxiv="2408.08054")
    enrich([r], True)
    assert r.zotero["status"] == "unavailable"
