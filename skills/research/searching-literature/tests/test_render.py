from lit_render import cell, render

ROW = {"title": "A | B\nC", "first_author": None, "year": 2024, "venue": "V", "link": "https://doi.org/10.1234/a",
       "cited_by": 3, "sources": ["openalex"], "zotero": {"status": "present", "key": "ABCD1234"},
       "ids": {}, "citation_counts": {}}


def branch(results, **kw):
    b = {"providers": {"openalex": {"status": "ok", "fetched": 1, "reported_total": 9, "more": True},
                       "semantic_scholar": {"status": "refused", "fetched": 0, "reported_total": None,
                                            "more": None, "reason": "HTTP 429"}},
         "results": results, "partial": True,
         "incomplete": {"value": True, "reasons": ["openalex: 9 reported, 1 fetched"]},
         "cut": {"value": True, "kept": 1, "before_cut": 4}}
    b.update(kw)
    return b


def test_cell_escapes_and_fills():
    assert cell("A | B\nC") == "A \\| B C"
    assert cell(None) == "—" and cell("") == "—"


def test_list_table_has_rows_status_and_warnings():
    out = {"command": "search", **branch([ROW]), "warnings": ["semantic_scholar: HTTP 429"], "note": "N"}
    text = render(out)
    lines = text.splitlines()
    assert lines[0].startswith("| # | Title | First author |")
    assert "| 1 | A \\| B C | — | 2024 | V | 3 | https://doi.org/10.1234/a | ABCD1234 | openalex |" in lines
    assert "Providers: openalex ok, semantic_scholar refused (HTTP 429)" in lines
    assert "Incomplete: openalex: 9 reported, 1 fetched" in lines
    assert "Cut: kept 1 of 4" in lines
    assert "Warning: semantic_scholar: HTTP 429" in lines
    assert lines[-1] == "N"


def test_snowball_has_two_sections():
    out = {"command": "snowball", "references": {"status": "ok", **branch([ROW])},
           "citations": {"status": "failed", **branch([])}, "warnings": [], "note": "N"}
    text = render(out)
    assert "## References" in text and "## Citations (failed)" in text


def test_published_table():
    out = {"command": "published", "status": "unknown", "warnings": [], "note": "N",
           "sources": {"arxiv": {"status": "ok"}, "openalex": {"status": "ok"},
                       "semantic_scholar": {"status": "refused", "reason": "HTTP 429"}},
           "candidates": [{"doi": "10.1234/j", "named_by": ["arxiv"], "state": "unverified", "reason": "no version",
                           "venue": None, "year": None, "source_type": "journal", "version": None}]}
    lines = render(out).splitlines()
    assert lines[0] == "Status: unknown"
    assert "| 10.1234/j | unverified | — | — | journal | — | arxiv | no version |" in lines


def _zrow(z):
    return render({"command": "search", **branch([{**ROW, "zotero": z}]), "warnings": [], "note": "N"})


def test_failed_zotero_check_never_reads_as_missing():
    assert "| missing | openalex |" in _zrow({"status": "not_found"})
    for z in ({"status": "unavailable", "reason": "x"}, {"status": "skipped", "reason": "--no-zotero"}):
        text = _zrow(z)
        assert "missing" not in text
        assert f"| {z['status']} | openalex |" in text


def test_partial_is_visible():
    assert "Partial: " in _zrow({"status": "present", "key": "K"})
    b = branch([ROW], partial=False, incomplete={"value": False, "reasons": []}, cut={"value": False, "kept": 1, "before_cut": 1})
    assert "Partial" not in render({"command": "search", **b, "warnings": [], "note": "N"})


def test_cell_escapes_backslash_before_pipe_and_strips_control_chars():
    bs = chr(92)
    assert cell(f"a{bs}|b") == f"a{bs}{bs}{bs}|b"
    assert cell("x\x00y\x1b[31mz\x7f") == "xy[31mz"
    assert cell("\x07") == "—"


def test_provider_text_control_chars_stripped_in_status_lines():
    b = branch([ROW])
    b["providers"]["semantic_scholar"]["reason"] = "HTTP\x1b[2J 429"
    out = {"command": "search", **b, "warnings": ["w\x1b[2Jx"], "note": "N"}
    text = render(out)
    assert "\x1b" not in text
    pub = {"command": "published", "status": "ok", "sources": {"arxiv": {"status": "failed", "reason": "r\x1bq"}},
           "candidates": [], "warnings": [], "note": "N"}
    assert "\x1b" not in render(pub)
