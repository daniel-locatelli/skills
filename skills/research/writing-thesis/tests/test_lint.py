import json

import pytest

import lint

SEP = "## Infrastructure"


def chapter(body: str, infra: str = "- notes") -> str:
    return f"---\nstatus: ongoing\nsummary: \"x\"\n---\n\n# 05. Admissibility\n\n{body}\n\n{SEP}\n\n{infra}\n"


def run(body: str, **style) -> dict:
    cfg = lint.load_style(None)
    cfg.update(style)
    return lint.lint_text(chapter(body), cfg)


def checks(res: dict, severity: str | None = None) -> list[str]:
    return [f["check"] for f in res["findings"] if severity in (None, f["severity"])]


CLEAN = (
    "Constrained languages make code generation more reliable on multi-step tasks "
    "[@zot:KFJ3CHY4, p. 3]. Low-resource languages remain the hard case "
    "[@zot:WXDZHEBI; @zot:JGQBCTYQ, sec. 3], and @zot:BB47K3UP shows the same in building "
    "models, while [-@zot:B7J87CL4] reports a repair loop that raises compliance."
)


# --- style sheet -------------------------------------------------------------

def test_frontmatter_flow_values_and_comments():
    text = (
        "---\n"
        "voice: impersonal            # impersonal | first-person | we\n"
        "separator: \"## Infrastructure\"\n"
        "chapters: {glob: \"PhD/Draft/*.md\", claim_field: summary}\n"
        "author_names: [\"Daniel\", Locatelli]\n"
        "glossary: {\"admissible region\": [\"feasible region\", admissible set]}\n"
        "ai_use_agreement: null\n"
        "dash_per_1000: 4\n"
        "---\n\nGuidance prose.\n"
    )
    fm = lint.parse_frontmatter(text)
    assert fm["voice"] == "impersonal"
    assert fm["separator"] == "## Infrastructure"
    assert fm["chapters"] == {"glob": "PhD/Draft/*.md", "claim_field": "summary"}
    assert fm["author_names"] == ["Daniel", "Locatelli"]
    assert fm["glossary"] == {"admissible region": ["feasible region", "admissible set"]}
    assert fm["ai_use_agreement"] is None
    assert fm["dash_per_1000"] == 4


@pytest.mark.parametrize("bad", [
    "---\nvoice:\n  - impersonal\n---\n",          # block style
    "---\nvoice: [a, b\n---\n",                    # unclosed list
    "---\nvoice: impersonal\n",                    # no closing ---
])
def test_frontmatter_rejects_unsupported_yaml(bad):
    with pytest.raises(lint.StyleError):
        lint.parse_frontmatter(bad)


def test_load_style_validates(tmp_path):
    p = tmp_path / "STYLE.md"
    p.write_text("---\nvoice: royal\n---\n", encoding="utf-8")
    with pytest.raises(lint.StyleError, match="voice"):
        lint.load_style(p)
    p.write_text("---\nglossary: {checker: verifier}\n---\n", encoding="utf-8")
    with pytest.raises(lint.StyleError, match="glossary"):
        lint.load_style(p)


# --- prose boundary ------------------------------------------------------------

def test_only_text_above_separator_is_checked():
    res = lint.lint_text(chapter(CLEAN, infra="A search on 2026-11-27 by Daniel. TODO"),
                         lint.load_style(None) | {"author_names": ["Daniel"]})
    assert res["separator_found"] is True
    assert res["findings"] == []


def test_frontmatter_of_chapter_is_not_prose():
    res = run(CLEAN)
    assert not any(f["line"] <= 4 for f in res["findings"])


def test_missing_separator_is_an_error_and_stops():
    cfg = lint.load_style(None)
    res = lint.lint_text("# Title\n\nA search on 2026-11-27.\n", cfg)
    assert res["separator_found"] is False
    assert checks(res) == ["missing-separator"]
    assert res["counts"]["error"] == 1


def test_clean_paragraph_has_no_findings():
    assert run(CLEAN)["findings"] == []


# --- citations -------------------------------------------------------------------

@pytest.mark.parametrize("body,check", [
    ("As shown (`KFJ3CHY4`).", "key-in-backticks"),
    ("As shown ([Al Mazrouei, arXiv 2512.23214](https://arxiv.org/abs/2512.23214)).", "url-citation"),
    ("As shown (https://doi.org/10.1016/j.autcon.2024.105774).", "url-citation"),
    ("As shown [@KFJ3CHY4].", "citation-form"),
    ("As shown [@zot:kfj3chy4].", "citation-form"),
    ("As shown [@zot:KFJ3CHY4; Smith 2020].", "citation-form"),
    ("As @opgenorth2024 shows.", "citation-form"),
    ("This holds [cite needed: a timber DSL precedent].", "cite-needed"),
])
def test_citation_errors(body, check):
    res = run(body)
    assert check in checks(res, "error"), res["findings"]


def test_software_link_is_only_a_warning():
    res = run("The code is on [GitHub](https://github.com/compas-dev/compas_timber).")
    assert checks(res) == ["inline-url"]
    assert res["counts"]["error"] == 0


def test_email_is_not_a_citation():
    assert run("Write to someone@example.org for the data.")["findings"] == []


# --- warnings ----------------------------------------------------------------------

def test_notebook_residue():
    body = (
        "**What existing work solves is syntax.** A search on 2026-11-27 found little.\n"
        "Daniel's reading: this is the planned arm.\n\n"
        "- the agent starts fresh\n"
        "- the DSL is shaped by the rules\n\n"
        "TODO: read the paper."
    )
    res = run(body, author_names=["Daniel"])
    got = checks(res, "warning")
    for c in ("bold-opener", "date", "narration", "author-name", "bullet-list", "todo"):
        assert c in got, (c, res["findings"])
    assert got.count("bullet-list") == 1  # one finding per list


def test_author_name_inside_citation_is_exempt():
    res = run("Earlier work [@zot:KFJ3CHY4] by the group of Locatelli is cited.", author_names=["Locatelli"])
    assert checks(res) == ["author-name"]
    res = run("Earlier work [@zot:KFJ3CHY4] is cited.", author_names=["Locatelli"])
    assert res["findings"] == []


@pytest.mark.parametrize("voice,body,sev", [
    ("impersonal", "We test the checker.", "warning"),
    ("impersonal", "In my reading, it holds.", "warning"),
    ("we", "I test the checker.", "warning"),
    ("first-person", "We test the checker.", "advisory"),
])
def test_pronouns_follow_voice(voice, body, sev):
    res = run(body, voice=voice)
    assert [f["severity"] for f in res["findings"] if f["check"] == "pronoun"] == [sev]


def test_pronoun_allowed_in_voice_and_in_quotes():
    assert run("I test the checker.", voice="first-person")["findings"] == []
    assert run('The paper says "we found nothing" in its title.')["findings"] == []
    assert run("The US code differs.")["findings"] == []
    assert run("As in Appendix I and Phase I of the test.")["findings"] == []


def test_glossary_variant():
    res = run("The feasible region shrinks.", glossary={"admissible region": ["feasible region"]})
    assert checks(res) == ["glossary"]


@pytest.mark.parametrize("word,fix", [
    ("optimization", "optimisation"), ("organizations", "organisations"),
    ("analyze", "analyse"), ("modeling", "modelling"), ("color", "colour"),
])
def test_british_spelling(word, fix):
    res = run(f"The {word} matters.")
    assert [f["message"] for f in res["findings"]] == [f"'{word}': British spelling is '{fix}'"]


@pytest.mark.parametrize("word", ["size", "resized", "capsized", "seize", "prize", "citizen"])
def test_spelling_exceptions(word):
    assert run(f"The {word} matters.")["findings"] == []


def test_spelling_skips_capitalised_and_code_and_american_mode():
    assert run("The Optimization Toolbox and `optimize()` exist.")["findings"] == []
    assert run("The optimization matters.", spelling="american")["findings"] == []


def test_code_blocks_and_blockquotes_are_skipped():
    body = "```python\n# TODO 2026-11-27 optimize\n```\n\n> We optimize, a search on it.\n\nPlain text."
    assert run(body)["findings"] == []


# --- advisories and markers -----------------------------------------------------------

def test_advisories():
    body = ("This is crucial — and pivotal — for the claim — truly. "
            "It is not just a language but a statement.")
    res = run(body, dash_per_1000=4)
    got = checks(res, "advisory")
    assert got.count("stock-word") == 2
    assert "rhetoric" in got and "dash-density" in got
    assert res["counts"]["error"] == res["counts"]["warning"] == 0


def test_markers_counted_not_findings():
    body = "<!-- ai:draft 2026-11-29 ab12 -->\nA claim [@zot:KFJ3CHY4].\n\n<!-- ai:edited 2026-11-29 ab12 -->\nAnother."
    res = run(body)
    assert res["markers"] == {"draft": 1, "edited": 1}
    assert res["findings"] == []  # the marker's date is inside a comment


# --- CLI ---------------------------------------------------------------------------------

def test_cli_exit_codes(tmp_path, capsys):
    ok = tmp_path / "ok.md"
    ok.write_text(chapter(CLEAN), encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text(chapter("Cited as `KFJ3CHY4`."), encoding="utf-8")
    style = tmp_path / "STYLE.md"
    style.write_text("---\nvoice: nope\n---\n", encoding="utf-8")
    assert lint.main([str(ok)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["file"] == str(ok) and out["counts"]["error"] == 0
    assert lint.main([str(bad)]) == 1
    capsys.readouterr()
    assert lint.main([str(ok), "--style", str(style)]) == 2
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert lint.main([str(tmp_path / "missing.md")]) == 2
    capsys.readouterr()
    assert lint.main([str(bad), "--pretty"]) == 1
    assert "key-in-backticks" in capsys.readouterr().out
