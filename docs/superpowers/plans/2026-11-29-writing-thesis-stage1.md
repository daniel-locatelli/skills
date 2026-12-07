# writing-thesis, stage 1 (Review + lint) — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the `writing-thesis` skill with its Review mode enabled: a stdlib
lint for the mechanical checks, the reference files Review loads, and the
Review eval contract run against a no-skill baseline.

**Architecture:** A public skill at `skills/research/writing-thesis/`.
`SKILL.md` is a short core: the three responsibility layers, the Review
procedure and its finding format. Detail sits in `reference/*.md`.
`scripts/lint.py` reads a chapter's text above the separator heading, checks it
against a style sheet's YAML frontmatter, and prints JSON findings.
`evals/` holds six synthetic chapters with 25 planted defects, a `claude -p`
runner and a grader. Edit and Draft (stages 2–3) get their own plans once this
stage's eval passes.

**Tech stack:** Python ≥ 3.10, standard library only, for `scripts/` and
`evals/grade.py`; pytest for tests; bash for `evals/run.sh`; the `claude` CLI for
eval runs.

**Spec:** `docs/superpowers/specs/2026-11-29-writing-thesis-design.md` (revision 2).

## Global constraints

- Work only in the worktree `C:\repos\github\daniel-locatelli\skills-writing-thesis`,
  branch `feat/writing-thesis`. Never check out branches in
  `C:\repos\github\daniel-locatelli\skills`: another session uses it.
- Scripts use only the standard library. Run Python on untrusted text with `python -I`.
- `SKILL.md` is at most 150 lines; frontmatter `name: writing-thesis`.
- Stage 1: only Review is enabled. Review writes nothing.
- Citation forms: `[@zot:KEY]`, `[@zot:KEY, p. N]`, `[@zot:A; @zot:B]`, `@zot:KEY`, `[-@zot:KEY]`; KEY is 8 characters `[A-Z0-9]`.
- Default separator `## Infrastructure`; default voice `impersonal`; default spelling `british`.
- Nothing private in this repo: fixtures are synthetic (author "Alex Moreau", invented keys). Real chapters, their runs and results stay in the `phd` repo.
- Never rewrite text to hide AI involvement; lint findings are diagnostics, never evidence of AI authorship.
- Commit messages end with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- Run tests from the worktree root: `python -m pytest -q skills/research/writing-thesis`.

## File map

| File | Responsibility |
|---|---|
| `skills/research/writing-thesis/scripts/lint.py` | Style-sheet parser (flow-style YAML frontmatter) and the prose checks |
| `skills/research/writing-thesis/tests/conftest.py` | Puts `scripts/` on `sys.path` |
| `skills/research/writing-thesis/tests/test_lint.py` | Lint behaviour |
| `skills/research/writing-thesis/tests/test_skill_md.py` | `SKILL.md` length and contents, the style-sheet template, licence notice, example config |
| `skills/research/writing-thesis/SKILL.md` | Trigger, layers, Review procedure, severity, finding format, red flags |
| `skills/research/writing-thesis/reference/argument.md` | Argument hierarchy, chapter/section/paragraph checks, meaning checklist |
| `skills/research/writing-thesis/reference/notebook-residue.md` | Notes-to-thesis checklist with before/after |
| `skills/research/writing-thesis/reference/ai-tells-academic.md` | humanizer adaptation for academic text, MIT notice |
| `skills/research/writing-thesis/reference/style-sheet.md` | `STYLE.md` schema and template |
| `skills/research/writing-thesis/writing-thesis.config.example.json` | Example per-machine config |
| `skills/research/writing-thesis/evals/*` | Fixtures, answer key, prompts, runner, grader, grader tests, README |
| `.gitignore` | Ignore `writing-thesis.config.json` |
| `README.md`, `CHANGELOG.md` | Listing and release note |

---

### Task 1: The lint

**Files:**
- Create: `skills/research/writing-thesis/tests/conftest.py`
- Create: `skills/research/writing-thesis/tests/test_lint.py`
- Create: `skills/research/writing-thesis/scripts/lint.py`
- Modify: `.gitignore` (append two lines)

**Interfaces:**
- Produces (used by Tasks 2 and 3):
  - `lint.StyleError(Exception)`
  - `lint.DEFAULTS: dict` — keys `voice, spelling, separator, author_names, glossary, stock_words, narration_phrases, dash_per_1000`
  - `lint.parse_frontmatter(text: str) -> dict`
  - `lint.load_style(path: Path | None) -> dict` (defaults merged, validated; raises `StyleError`)
  - `lint.prose_lines(text: str, separator: str) -> tuple[list[tuple[int, str]], bool]`
  - `lint.lint_text(text: str, cfg: dict) -> dict` with keys `separator, separator_found, words, markers{draft, edited}, counts{error, warning, advisory}, findings[{severity, check, line, message, excerpt}]`
  - `lint.main(argv: list[str] | None) -> int` — CLI `lint.py CHAPTER [--style STYLE.md] [--pretty]`; exit 0 no errors, 1 errors, 2 usage or style-sheet problem
  - check ids: `missing-separator, key-in-backticks, cite-needed, url-citation, inline-url, citation-form, date, narration, author-name, pronoun, bold-opener, bullet-list, todo, glossary, spelling, dash-density, stock-word, rhetoric`

- [ ] **Step 1: Write the test scaffolding and the failing tests**

`skills/research/writing-thesis/tests/conftest.py`:

```python
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
```

`skills/research/writing-thesis/tests/test_lint.py`:

````python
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
````

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest -q skills/research/writing-thesis/tests/test_lint.py`
Expected: collection error, `ModuleNotFoundError: No module named 'lint'`.

- [ ] **Step 3: Write the lint**

`skills/research/writing-thesis/scripts/lint.py`:

````python
#!/usr/bin/env python3
"""Mechanical checks on thesis prose: the text above the separator heading.

  lint.py CHAPTER [--style STYLE.md] [--pretty]

Reads the chapter, drops its YAML frontmatter, keeps the lines above the
separator heading (default "## Infrastructure") and reports findings as JSON
(or a table with --pretty). Findings are diagnostics, not a quality score and
not evidence of AI authorship.

Exit codes: 0 no error-level findings, 1 at least one error, 2 usage or
style-sheet problem.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SEVERITIES = ("error", "warning", "advisory")

DEFAULTS = {
    "voice": "impersonal",
    "spelling": "british",
    "separator": "## Infrastructure",
    "author_names": [],
    "glossary": {},
    "stock_words": [],
    "narration_phrases": [],
    "dash_per_1000": 4,
}
VOICES = ("impersonal", "first-person", "we")
SPELLINGS = ("british", "american")

STOCK_WORDS = (
    "delve", "delves", "tapestry", "pivotal", "crucial", "seamless", "seamlessly",
    "showcase", "showcases", "underscore", "underscores", "testament", "realm",
    "intricate", "meticulous", "meticulously", "multifaceted", "paramount",
    "groundbreaking",
)
NARRATION = (
    "a search on", "checked in the paper", "read from abstracts", "read in full",
    "this session", "in this note", "note to self", "was read and left out",
)
FIRST_SINGULAR = ("I", "me", "my", "mine", "myself")
FIRST_PLURAL = ("we", "us", "our", "ours", "ourselves")
AMERICAN = {
    "color": "colour", "colors": "colours", "behavior": "behaviour",
    "behaviors": "behaviours", "center": "centre", "centers": "centres",
    "centered": "centred", "modeling": "modelling", "modeled": "modelled",
    "labeling": "labelling", "labeled": "labelled", "traveling": "travelling",
    "catalog": "catalogue", "favor": "favour", "neighbor": "neighbour",
    "neighbors": "neighbours", "fiber": "fibre", "fibers": "fibres",
    "gray": "grey", "defense": "defence", "aluminum": "aluminium",
}
IZE = re.compile(r"^([a-z]{3,}?)(iz|yz)(e|es|ed|ing|er|ers|ation|ations|able)$")

KEY = r"[A-Z0-9]{8}"
CITE_PART = re.compile(rf"^-?@zot:{KEY}(?:\s*,\s*\S.*)?$")
BRACKET = re.compile(r"\[([^\[\]]*@[^\[\]]*)\](?!\()")
NARRATIVE_OK = re.compile(rf"(?<![\w\[@-])@zot:{KEY}\b")
NARRATIVE_ANY = re.compile(r"(?<![\w\[@-])@[A-Za-z0-9_:.\-]+")
BACKTICK_KEY = re.compile(rf"`{KEY}`")
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)[^)]*\)")
BARE_URL = re.compile(r"(?<![\w/])https?://[^\s)>\]]+")
SCHOLARLY_HOSTS = re.compile(r"https?://(?:dx\.)?(?:doi\.org|arxiv\.org)/", re.I)
CITE_NEEDED = re.compile(r"\[cite needed:[^\]]*\]", re.I)
INLINE_CODE = re.compile(r"`[^`]*`")
QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
MARKER = re.compile(r"<!--\s*ai:(draft|edited)\b")
COMMENT = re.compile(r"<!--.*?-->")
DASH = re.compile(r"—|\s–\s|\s--\s")
RHETORIC = (
    re.compile(r"\bnot (?:just|only|merely|simply)\b[^.]{0,80}?\bbut\b", re.I),
    re.compile(r"\b(?:is|are)n't\b[^.]{0,60}?[;,—]\s*(?:it|they)(?:'s|'re| is| are)\b", re.I),
)
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
# "Appendix I", "Phase I": a roman numeral, not the pronoun
ROMAN_I = re.compile(r"\b(?:Appendix|Annex|Part|Chapter|Section|Table|Figure|Fig\.|Phase|Type|"
                     r"Class|Level|Stage|Mode|Grade|Volume|Vol\.)\s+$")


class StyleError(Exception):
    pass


@dataclass
class Finding:
    severity: str
    check: str
    line: int
    message: str
    excerpt: str


# ---------------------------------------------------------------- style sheet

def _strip_comment(line: str) -> str:
    quote = None
    for i, c in enumerate(line):
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def _scalar(s: str):
    if s in ("", "~", "null"):
        return None
    if s in ("true", "false"):
        return s == "true"
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


class _Flow:
    """Parser for YAML flow values: scalars, "quoted", [lists], {maps}."""

    def __init__(self, s: str):
        self.s, self.i = s, 0

    def _ws(self):
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1

    def _peek(self) -> str:
        return self.s[self.i:self.i + 1]

    def _take(self) -> str:
        c = self._peek()
        self.i += 1
        return c

    def value(self, stops: str):
        self._ws()
        c = self._peek()
        if c == "[":
            return self._seq()
        if c == "{":
            return self._map()
        if c and c in "\"'":
            return self._quoted()
        return self._plain(stops)

    def _seq(self):
        self.i += 1
        out = []
        self._ws()
        if self._peek() == "]":
            self.i += 1
            return out
        while True:
            out.append(self.value(",]"))
            self._ws()
            c = self._take()
            if c == "]":
                return out
            if c != ",":
                raise StyleError(f"expected ',' or ']' in {self.s!r}")

    def _map(self):
        self.i += 1
        out = {}
        self._ws()
        if self._peek() == "}":
            self.i += 1
            return out
        while True:
            self._ws()
            k = self._quoted() if self._peek() in ("\"", "'") else self._plain(":,}")
            self._ws()
            if self._take() != ":":
                raise StyleError(f"expected ':' after key {k!r} in {self.s!r}")
            out[str(k)] = self.value(",}")
            self._ws()
            c = self._take()
            if c == "}":
                return out
            if c != ",":
                raise StyleError(f"expected ',' or '}}' in {self.s!r}")

    def _quoted(self) -> str:
        q = self._take()
        j = self.s.find(q, self.i)
        if j < 0:
            raise StyleError(f"unclosed quote in {self.s!r}")
        out = self.s[self.i:j]
        self.i = j + 1
        return out

    def _plain(self, stops: str):
        start = self.i
        while self.i < len(self.s) and self.s[self.i] not in stops:
            self.i += 1
        return _scalar(self.s[start:self.i].strip())

    def done(self) -> bool:
        self._ws()
        return self.i >= len(self.s)


def parse_frontmatter(text: str) -> dict:
    """Parse the YAML frontmatter of a style sheet: one `key: <flow value>` per line."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for n, raw in enumerate(lines[1:], start=2):
        if raw.strip() == "---":
            return out
        line = _strip_comment(raw)
        if not line.strip():
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)
        if not m:
            raise StyleError(f"line {n}: expected 'key: value' at column 0 (flow style only): {raw!r}")
        p = _Flow(m.group(2))
        out[m.group(1)] = p.value("")
        if not p.done():
            raise StyleError(f"line {n}: trailing text in {raw!r}")
    raise StyleError("frontmatter has no closing '---'")


def _str_list(cfg: dict, key: str) -> list:
    v = cfg[key]
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise StyleError(f"{key} must be a list of strings")
    return v


def load_style(path: Path | None) -> dict:
    cfg = dict(DEFAULTS)
    if path is not None:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            raise StyleError(f"cannot read style sheet {path}: {e}") from e
        cfg.update({k: v for k, v in parse_frontmatter(text).items()})
    if cfg["voice"] not in VOICES:
        raise StyleError(f"voice must be one of {VOICES}, not {cfg['voice']!r}")
    if cfg["spelling"] not in SPELLINGS:
        raise StyleError(f"spelling must be one of {SPELLINGS}, not {cfg['spelling']!r}")
    if not isinstance(cfg["separator"], str) or not cfg["separator"].strip():
        raise StyleError("separator must be a non-empty string")
    for key in ("author_names", "stock_words", "narration_phrases"):
        cfg[key] = _str_list(cfg, key)
    g = cfg["glossary"] or {}
    if not isinstance(g, dict) or not all(
            isinstance(v, list) and all(isinstance(x, str) for x in v) for v in g.values()):
        raise StyleError("glossary must map each term to a list of variants to avoid")
    cfg["glossary"] = g
    if not isinstance(cfg["dash_per_1000"], (int, float)):
        raise StyleError("dash_per_1000 must be a number")
    return cfg


# ---------------------------------------------------------------- chapter

def prose_lines(text: str, separator: str) -> tuple[list[tuple[int, str]], bool]:
    """Lines above the separator heading, as (1-based line number, text); frontmatter dropped."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                start = j + 1
                break
    out = []
    for n in range(start, len(lines)):
        if lines[n].rstrip() == separator.rstrip():
            return out, True
        out.append((n + 1, lines[n]))
    return out, False


def _blank(m: re.Match) -> str:
    return " " * (m.end() - m.start())


def _excerpt(line: str) -> str:
    s = line.strip()
    return s if len(s) <= 120 else s[:117] + "..."


def _words_re(words) -> re.Pattern | None:
    words = [w for w in words if w]
    if not words:
        return None
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])(?:{alts})(?![\w-])", re.I)


def lint_text(text: str, cfg: dict) -> dict:
    prose, found = prose_lines(text, cfg["separator"])
    findings: list[Finding] = []
    markers = {"draft": 0, "edited": 0}

    def add(sev, check, n, msg, line):
        findings.append(Finding(sev, check, n, msg, _excerpt(line)))

    if not found:
        add("error", "missing-separator", 0,
            f"no '{cfg['separator']}' heading: the chapter cannot be split into thesis text and "
            "scaffolding, so nothing was checked and no write may happen", "")
        return _result(cfg, found, 0, markers, findings)

    names = _words_re(cfg["author_names"])
    stock = _words_re(list(STOCK_WORDS) + cfg["stock_words"])
    narration = _words_re(list(NARRATION) + cfg["narration_phrases"])
    if cfg["voice"] == "impersonal":
        bad_pron, pron_sev = FIRST_SINGULAR + FIRST_PLURAL, "warning"
    elif cfg["voice"] == "we":
        bad_pron, pron_sev = FIRST_SINGULAR, "warning"
    else:
        bad_pron, pron_sev = FIRST_PLURAL, "advisory"
    pron = re.compile(r"(?<![\w-])(?:" + "|".join(
        "I" if p == "I" else f"[{p[0].upper()}{p[0]}]{re.escape(p[1:])}" for p in bad_pron
    ) + r")(?![\w-])")
    variants = [(term, _words_re(vs)) for term, vs in cfg["glossary"].items()]

    words = 0
    dashes = 0
    first_dash = None
    in_code = False
    in_list = False
    prev_blank = True
    for n, line in prose:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code = not in_code
            prev_blank = False
            continue
        if in_code:
            continue
        for m in MARKER.finditer(line):
            markers[m.group(1)] += 1
        line_nc = COMMENT.sub(_blank, line)
        if not line_nc.strip():
            prev_blank = True
            in_list = False
            continue
        if line_nc.lstrip().startswith(">"):
            prev_blank = False
            continue
        heading = line_nc.lstrip().startswith("#")

        # errors on the raw line
        for m in BACKTICK_KEY.finditer(line_nc):
            add("error", "key-in-backticks", n,
                f"Zotero key {m.group(0)} in backticks: cite it as [@zot:{m.group(0)[1:-1]}]", line)
        for m in CITE_NEEDED.finditer(line_nc):
            add("error", "cite-needed", n, "unresolved citation: the claim has no source yet", line)
        for m in LINK.finditer(line_nc):
            if SCHOLARLY_HOSTS.match(m.group(2)):
                add("error", "url-citation", n,
                    f"source cited as a link ({m.group(2)}): look it up and cite it as [@zot:KEY]", line)
            elif m.group(2).startswith(("http://", "https://")):
                add("warning", "inline-url", n,
                    f"inline URL ({m.group(2)}): fine for software or data, not as a citation", line)
        for m in BARE_URL.finditer(LINK.sub(_blank, line_nc)):
            if SCHOLARLY_HOSTS.match(m.group(0)):
                add("error", "url-citation", n,
                    f"source cited as a URL ({m.group(0)}): cite it as [@zot:KEY]", line)
            else:
                add("warning", "inline-url", n, f"inline URL ({m.group(0)})", line)

        # citations: validate, then blank them out
        masked = CITE_NEEDED.sub(_blank, line_nc)
        # keep a link's text, blank its "(target)"
        masked = LINK.sub(lambda m: f"[{m.group(1)}]" + " " * (len(m.group(0)) - len(m.group(1)) - 2), masked)
        for m in BRACKET.finditer(masked):
            parts = [p.strip() for p in m.group(1).split(";")]
            if not all(CITE_PART.match(p) for p in parts):
                add("error", "citation-form", n,
                    f"citation [{m.group(1)}] is not in an allowed form "
                    "([@zot:KEY], [@zot:KEY, p. N], [@zot:A; @zot:B], [-@zot:KEY])", line)
        masked = BRACKET.sub(_blank, masked)
        masked = NARRATIVE_OK.sub(_blank, masked)
        for m in NARRATIVE_ANY.finditer(masked):
            add("error", "citation-form", n,
                f"{m.group(0)} is not an allowed citation: use @zot:KEY with an 8-character Zotero key", line)
        masked = NARRATIVE_ANY.sub(_blank, masked)
        masked = INLINE_CODE.sub(_blank, masked)
        masked = BARE_URL.sub(_blank, masked)
        masked = QUOTED.sub(_blank, masked)

        words += len(WORD.findall(masked))

        # warnings
        for m in DATE.finditer(masked):
            add("warning", "date", n,
                f"date {m.group(0)} in prose: notebook residue unless it identifies a campaign or event", line)
        if narration:
            for m in narration.finditer(masked):
                add("warning", "narration", n, f"process narration ('{m.group(0)}')", line)
        if names:
            for m in names.finditer(masked):
                add("warning", "author-name", n,
                    f"author's name ('{m.group(0)}') in prose: third-person self-reference "
                    "or an unformatted citation", line)
        for m in pron.finditer(masked):
            if m.group(0) == "I" and ROMAN_I.search(masked[:m.start()]):
                continue
            add(pron_sev, "pronoun", n,
                f"'{m.group(0)}' breaks voice '{cfg['voice']}'"
                + (" (allowed for joint work)" if cfg["voice"] == "first-person" else ""), line)
        if not heading and prev_blank and line_nc.lstrip().startswith("**"):
            add("warning", "bold-opener", n,
                "paragraph opens with a bold sentence: notebook style; let the topic sentence carry it", line)
        if BULLET.match(line_nc):
            if not in_list:
                add("warning", "bullet-list", n,
                    "list inside a thesis section: argument belongs in prose unless the items are "
                    "truly parallel (e.g. a defining list)", line)
            in_list = True
        elif prev_blank:
            in_list = False
        if re.search(r"\bTODO\b", masked):
            add("warning", "todo", n, "TODO in thesis text", line)
        for term, rx in variants:
            if rx:
                for m in rx.finditer(masked):
                    add("warning", "glossary", n, f"'{m.group(0)}': the glossary term is '{term}'", line)
        if cfg["spelling"] == "british":
            for m in WORD.finditer(masked):
                w = m.group(0)
                if not w[0].islower():
                    continue
                lw = w.lower()
                fix = AMERICAN.get(lw)
                if not fix and not re.search(r"size[ds]?$|sizing$", lw):
                    mm = IZE.match(lw)
                    if mm:
                        fix = mm.group(1) + ("is" if mm.group(2) == "iz" else "ys") + mm.group(3)
                if fix:
                    add("warning", "spelling", n, f"'{w}': British spelling is '{fix}'", line)

        # advisories
        for m in DASH.finditer(masked):
            dashes += 1
            if first_dash is None:
                first_dash = (n, line)
        for m in stock.finditer(masked):
            add("advisory", "stock-word", n, f"stock word '{m.group(0)}'", line)
        for rx in RHETORIC:
            if rx.search(masked):
                add("advisory", "rhetoric", n,
                    "not-X-but-Y contrast: keep it only if someone actually holds X", line)
        prev_blank = False

    if words and first_dash and dashes * 1000 / words > cfg["dash_per_1000"]:
        add("advisory", "dash-density", first_dash[0],
            f"{dashes} dashes in {words} words ({dashes * 1000 / words:.1f} per 1,000; "
            f"limit {cfg['dash_per_1000']})", first_dash[1])
    return _result(cfg, found, words, markers, findings)


def _result(cfg, found, words, markers, findings):
    order = {s: i for i, s in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (order[f.severity], f.line))
    counts = {s: sum(f.severity == s for f in findings) for s in SEVERITIES}
    return {
        "separator": cfg["separator"],
        "separator_found": found,
        "words": words,
        "markers": markers,
        "counts": counts,
        "findings": [asdict(f) for f in findings],
    }


def _pretty(res: dict) -> str:
    out = [f"{res['file']}: {res['words']} words above '{res['separator']}'"
           + ("" if res["separator_found"] else " (separator missing)")]
    for f in res["findings"]:
        out.append(f"  L{f['line']:<5} {f['severity']:<8} {f['check']:<17} {f['message']}")
        if f["excerpt"]:
            out.append(f"         | {f['excerpt']}")
    c, m = res["counts"], res["markers"]
    out.append(f"{c['error']} errors, {c['warning']} warnings, {c['advisory']} advisories; "
               f"ai markers: {m['draft']} draft, {m['edited']} edited")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("chapter", type=Path)
    ap.add_argument("--style", type=Path, default=None, help="style sheet (STYLE.md) with YAML frontmatter")
    ap.add_argument("--pretty", action="store_true", help="table instead of JSON")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        cfg = load_style(args.style)
        text = args.chapter.read_text(encoding="utf-8")
    except (StyleError, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    res = {"file": str(args.chapter), **lint_text(text, cfg)}
    print(_pretty(res) if args.pretty else json.dumps(res, ensure_ascii=False, indent=2))
    return 1 if res["counts"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
````

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest -q skills/research/writing-thesis/tests/test_lint.py`
Expected: `43 passed`.

- [ ] **Step 5: Ignore the per-machine config**

Append to `.gitignore`, after the `using-zotero` block:

```
# writing-thesis: per-machine config
writing-thesis.config.json
```

- [ ] **Step 6: Commit**

```bash
git add .gitignore skills/research/writing-thesis/scripts/lint.py skills/research/writing-thesis/tests/conftest.py skills/research/writing-thesis/tests/test_lint.py
git commit -m "feat(writing-thesis): lint for thesis prose above the separator heading" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: SKILL.md, references and example config

**Files:**
- Create: `skills/research/writing-thesis/tests/test_skill_md.py`
- Create: `skills/research/writing-thesis/SKILL.md`
- Create: `skills/research/writing-thesis/reference/argument.md`
- Create: `skills/research/writing-thesis/reference/notebook-residue.md`
- Create: `skills/research/writing-thesis/reference/ai-tells-academic.md`
- Create: `skills/research/writing-thesis/reference/style-sheet.md`
- Create: `skills/research/writing-thesis/writing-thesis.config.example.json`

**Interfaces:**
- Consumes: `lint.parse_frontmatter`, `lint.DEFAULTS` (Task 1).
- Produces: the files `SKILL.md` names (`scripts/lint.py`, `reference/argument.md`, `reference/notebook-residue.md`, `reference/ai-tells-academic.md`); the style-sheet keys `thesis_claim`, `read_via`, `chapters.claim_field` that SKILL.md reads.

- [ ] **Step 1: Write the failing test**

`skills/research/writing-thesis/tests/test_skill_md.py`:

````python
"""SKILL.md stays a short core and points only at files that exist."""
import re
from pathlib import Path

import lint

ROOT = Path(__file__).resolve().parents[1]


def test_skill_md_is_short_and_references_real_files():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: writing-thesis\ndescription: Use when reviewing, revising or writing thesis prose")
    assert len(text.splitlines()) <= 150, len(text.splitlines())
    for rel in set(re.findall(r"`((?:reference|scripts)/[\w./-]+)", text)):
        assert (ROOT / rel).exists(), rel
    for must in ("Only **Review** is enabled", "## Who decides what", "## Red flags",
                 "[@zot:KEY]", "not assessable", "Review writes nothing", "never hide AI involvement",
                 "| id | severity | layer | location | excerpt | problem | why it matters | proposed operation | author judgement |"):
        assert must in text, must


def test_style_sheet_template_parses():
    ref = (ROOT / "reference" / "style-sheet.md").read_text(encoding="utf-8")
    block = ref.split("```markdown\n", 1)[1].split("\n```", 1)[0]
    cfg = lint.parse_frontmatter(block)
    assert cfg["voice"] == "impersonal" and cfg["ai_use_agreement"] is None
    for key in lint.DEFAULTS:
        assert key in cfg, key


def test_ai_tells_credits_humanizer():
    ref = (ROOT / "reference" / "ai-tells-academic.md").read_text(encoding="utf-8")
    assert "blader/humanizer" in ref and "a32f244" in ref and "Copyright (c) 2025 Siqi Chen" in ref


def test_example_config_is_valid_json():
    import json
    cfg = json.loads((ROOT / "writing-thesis.config.example.json").read_text(encoding="utf-8"))
    assert {"style_sheet", "ai_use_log"} <= cfg.keys()
````

- [ ] **Step 2: Run it to verify it fails**

Run: `python -m pytest -q skills/research/writing-thesis/tests/test_skill_md.py`
Expected: 4 failed, `FileNotFoundError` on `SKILL.md`, `style-sheet.md`, `ai-tells-academic.md` and the example config.

- [ ] **Step 3: Write SKILL.md**

`skills/research/writing-thesis/SKILL.md`:

```markdown
---
name: writing-thesis
description: Use when reviewing, revising or writing thesis prose — a PhD chapter or section, monograph or cumulative — or when asked whether thesis text reads like research notes or like an LLM wrote it. Reviews the argument, notebook residue and AI-prose tells against the author's style sheet, top-down, and changes nothing without approval.
---

# Writing a thesis

A thesis chapter built from research notes keeps their shape: dated
entries, bold topic sentences, bullets that carry the argument, the author in
the third person, links instead of citations. Polishing the sentences does not
fix that; the argument has to be rebuilt first. **Review before editing, and
never put a claim in the author's mouth.**

## Stage

Only **Review** is enabled. Edit and Draft are designed but not yet released:
if asked for them, say so and offer a Review instead.

## Who decides what

| Layer | What | Rule |
|---|---|---|
| intellectual | claims, interpretations, syntheses, conclusions, how strong a claim is | the author decides; the model only proposes |
| editorial | order, merges, cuts, transitions, terminology, notebook residue, citation form | proposed as operations for the author to approve |
| linguistic | wording, spelling, rhythm, AI tells, voice | delegated, within an approved change set |

## Before reviewing

1. **Style sheet.** `STYLE.md` in the working directory if present; else the
   path in `writing-thesis.config.json` next to this file; else the defaults
   (impersonal voice, British spelling, separator `## Infrastructure`) — and
   say that no style sheet was found. Read its frontmatter and its prose body.
2. **Chapter.** Read it the way the style sheet's `read_via` says (a store may
   have a stale working tree); otherwise read the file.
3. **Argument context.** The thesis claim (`thesis_claim:` file) and the
   chapter's claim (`claim_field:`, default `summary`). If either is missing,
   unsettled or contradicts the other, global relevance is **not assessable**:
   say what is missing and do not invent a claim.
4. **Lint.** `python scripts/lint.py <chapter> --style <STYLE.md> --pretty`.
   Exit 2 means a bad style sheet or path: stop and report it. A
   `missing-separator` error means the chapter is malformed: report it and
   review nothing.

## Review

Read only the text above the separator. Work top-down, and report each level
before the next:

1. **Chapter** — does it argue its claim, and does that claim serve the thesis?
2. **Section** — order, redundancy, missing steps; literature synthesised or
   only listed.
3. **Paragraph** — one claim each; terms grounded before use; hedging matched
   to the evidence; every factual claim sourced.
4. **Notebook residue** — `reference/notebook-residue.md`.
5. **Prose and AI tells** — `reference/ai-tells-academic.md`.

Load `reference/argument.md` for levels 1–3. Use the lint output for 4–5 and
judge each lint hit in context: a date can name a test campaign, a list can be
a defining list. Lint findings are diagnostics, never evidence of AI
authorship.

**Severity.**
- `error` — wrong or unsupported as it stands: a claim with no source or
  stronger than its source, a contradiction, a non-sequitur in a conclusion,
  a malformed or missing citation.
- `warning` — notebook residue, structural problems (two claims in a
  paragraph, a list instead of synthesis, an ungrounded term, redundancy),
  voice and spelling breaks.
- `advisory` — prose tells and style preferences.

**Finding format** — one table, ordered chapter → section → paragraph, then by
severity:

| id | severity | layer | location | excerpt | problem | why it matters | proposed operation | author judgement |
|---|---|---|---|---|---|---|---|---|
| F1 | error | intellectual | § Checker against tests, L12 | "This proves that…" | generalises from 12 joints to all structures | overclaims the evidence | narrow to the tested joints | yes |

Excerpts are verbatim. Every finding has a proposed operation. Intellectual
findings always need author judgement: propose wording only as an option,
labelled *model proposal*.

After the table: the `ai:` marker counts from the lint (drafted or edited
paragraphs the author has not yet reworked), and whether global relevance was
assessable.

## Citations

Allowed forms: `[@zot:KEY]`, `[@zot:KEY, p. N]`, `[@zot:A; @zot:B]`,
`@zot:KEY`, `[-@zot:KEY]`. Review checks the form only; it does not resolve
keys yet, and says so. A Zotero lookup would confirm which work is cited, not
that it supports the claim — flag a claim whose support you cannot see.

## Red flags — stop

- About to change the chapter during a Review → Review writes nothing.
- About to fill in a missing thesis or chapter claim → report it as missing.
- About to call a sentence "AI-written" → describe the pattern, not the author.
- About to rewrite prose so it looks less machine-made while markers say it
  is → never hide AI involvement; markers stay until the author reworks the text.
- A lint hit you would report without reading its context → read it first.
```

- [ ] **Step 4: Write the references**

`skills/research/writing-thesis/reference/argument.md`:

```markdown
# Argument checks

Load for Review levels 1–3. The argument comes before the prose: a fluent
paragraph that makes no claim, or two, is still broken.

## The hierarchy

1. **Thesis claim and research questions** — from the style sheet's
   `thesis_claim:` file.
2. **Chapter claim** — the chapter's `claim_field:` (default `summary`).
3. **Section claim** — what the section must establish for the chapter.
4. **Paragraph claim** — one per paragraph.
5. **Evidence** — citations, data, figures, earlier sections.

Each level must serve the one above. When a level is missing or two levels
contradict each other, report it and stop at that level: the skill never
supplies a thesis or chapter claim.

## Chapter

- State the chapter's claim in one sentence from its text. Does it match the
  `summary:`? If not, which one is out of date — ask, do not choose.
- Does each section move that claim forward? A section that would survive
  being cut is a candidate for cutting or moving.
- Is the chapter's order the order the reader needs: each step resting only
  on what came before?

## Section

- **Synthesis, not a list.** A related-work section that gives one source per
  sentence or bullet ("A does X. B does Y. C does Z.") reports reading; it
  does not argue. Synthesis groups sources by what they establish and where
  they stop: "A and B establish X under condition P [@zot:A; @zot:B]; neither
  tests Q, which is the gap this chapter addresses." The synthesis sentence is
  a new claim, so it is an **intellectual** proposal for the author.
- **Redundancy.** The same point made twice, or a sentence that announces
  what the next one says.
- **Missing steps.** A conclusion that needs a premise the section never
  states ("therefore" with nothing before it).

## Paragraph

- **One claim.** The first sentence states it; the rest support, qualify or
  illustrate it. A paragraph that changes subject halfway holds two claims.
- **Grounding.** Every technical term is defined or explained before a
  sentence leans on it. The reader is the examiner: expert in the field, not
  in this thesis's vocabulary.
- **Hedging matches the evidence.**
  - Overclaiming: "proves", "always", "all structures", "will transform"
    from a limited study → narrow to what was shown.
  - Underclaiming: stacked qualifiers on a result the data support ("may
    possibly suggest") → state it.
  - Causation from correlation: "A rises with B, so B causes A" → error.
- **Sourced.** Every factual claim that is not common knowledge in the field,
  and not shown in this thesis, carries a citation or a pointer to the section
  that shows it.

## Meaning checklist

When an operation rewords a claim, compare before and after on: negation;
hedging and certainty; causation versus correlation; experimental conditions;
scope and generalisability; attribution (who claimed or did what);
quantities and units; which claim each citation supports. Any change on this
list is an intellectual change, whatever the operation was called.

## Evidence

A citation's key confirms which work is meant, not that the work supports the
sentence. When the support is not visible — no abstract, annotation or note
says so — report "support not verified" rather than assuming it.
```

`skills/research/writing-thesis/reference/notebook-residue.md`:

```markdown
# Notebook residue

Research notes record what happened; a thesis states what is the case. Each
item below is the shape a note leaves behind, how to recognise it, and what
the thesis version looks like. The examples are invented.

## Process narration

**Recognise:** the text tells how the author worked — "A search on
2026-10-04 found…", "Read from abstracts", "Checked in the paper", "To read
in full", "was read and left out".

> Before: A search on 2026-10-04 for checkers that score generated models.
> Read from abstracts.
>
> After: Checkers for generated building models fall into two groups: rule
> checkers that test syntax and naming, and simulation checkers that test
> structural behaviour.

How the literature was searched belongs in a method section, once, if the
thesis needs it. A note to read something is a to-do, not thesis text.

## Dated entries

**Recognise:** ISO dates in headings or sentences, "(added 2026-11-28)".

Keep a date only when it identifies something in the world — a test campaign,
a standard's edition, an event. A date that records when the author wrote the
sentence is residue.

## The author in the third person

**Recognise:** "Moreau's reading:", "Moreau's hypothesis", "(per Moreau)".

> Before: Moreau's reading: none of them knows about joints.
>
> After (impersonal voice): None of these checkers represents the joints
> between parts.

Convert to the style sheet's voice. The claim stays the author's; only the
way it is attributed changes.

## Bold topic sentences

**Recognise:** a paragraph that opens with a bold sentence, as in a note
skimmed for headlines.

> Before: **Rule checkers verify syntax, not buildability.** Rule-based
> checkers test…
>
> After: Rule-based checkers verify syntax rather than buildability: they test…

A good topic sentence needs no bold. If the paragraph needs a label, it may
need a sub-heading.

## Bullets carrying the argument

**Recognise:** a list whose items are claims, each with its own source, that
the surrounding text never connects.

A list is right when the items are truly parallel and the reader needs them
separate: the requirements a method must meet, the parameters of a test. A
list of findings from different papers is a synthesis waiting to be written
(see `argument.md`).

## Links and keys instead of citations

**Recognise:** "([Lee et al., arXiv 2601.01234](https://arxiv.org/abs/…))",
"(`H4N6W1ZB`)", a bare DOI URL.

Cite as `[@zot:KEY]` after looking the work up. The link and the DOI live in
the reference manager, not in the sentence.

## To-dos, meeting and decision records

**Recognise:** "TODO", "open question:", "decided on 2026-11-04 that…",
"agreed with the supervisors".

They belong below the separator, under Decisions or Open questions. In thesis
text, state the decision's content and its reason, not the meeting.
```

`skills/research/writing-thesis/reference/ai-tells-academic.md` (the licence
text is the MIT notice of blader/humanizer at `a32f244`; check it against
`gh api "repos/blader/humanizer/contents/LICENSE?ref=a32f24407364" --jq .content | base64 -d`
and copy any difference from there):

```markdown
# AI-prose tells in academic writing

Adapted from [blader/humanizer](https://github.com/blader/humanizer) at
revision `a32f244` (MIT License, Copyright (c) 2025 Siqi Chen; notice below),
rewritten for thesis prose. The patterns are ranked as there: the first five
justify a finding on one sighting; a pattern marked *weak alone* needs other
tells in the same passage.

These are **advisory** findings about the text, never claims about who wrote
it. The goal is a clear argument. Removing tells never replaces disclosure:
AI involvement is declared, whatever the prose looks like.

## Strong — one sighting is enough

1. **Not X but Y.** "It's not about the checker; it's about trust." The
   negative half rebuts a claim no one made. Keep a contrast only when the
   reader plausibly holds X, or both halves carry information.
   → "The checker matters because designers trust a result they can test."
2. **One-line closers.** "In short, the checker matters." A paragraph or
   section that ends by restating itself. End on the last substantive point.
3. **Sayings that sound deep.** "At its core", "the real question is",
   "X is the language of Y". Replace with the specific claim.
4. **Staged run-up.** "The answer is simple:", "Here is the key point:".
   State the point.
5. **Arguing with no one.** "This is not to say…", "One might be tempted
   to…" with no source holding the view. In a thesis, an objection is worth
   stating only when someone holds it: cite them.

## Rhythm by rule

6. **Forced triads.** "seamless, robust and holistic". Three items because
   three sounds complete. Keep the items the claim needs.
7. **Repeated openings.** Consecutive sentences or paragraphs that start the
   same way. *Weak alone.*
8. **Dashes as the universal connector.** "crucial — it anchors the checker
   in reality — and…". Use a full stop, a comma or parentheses; the lint
   reports density.
9. **Stacked qualifiers.** "could potentially arguably suggest". One hedge,
   matched to the evidence (`argument.md`). Calibrated hedges are good
   academic practice, not a tell. *Weak alone.*

Not adapted: humanizer's passive-voice pattern. In an impersonal thesis the
passive is the norm; flag it only when it hides an actor the reader needs
("it was decided" — by whom?).

## Inflation and borrowed authority

10. **Stock words.** delve, tapestry, pivotal, crucial, seamless, showcase,
    underscore, testament, realm, intricate, meticulous, multifaceted,
    paramount, groundbreaking. The lint lists them; the style sheet can add
    more. *Weak alone.*
11. **Inflated significance.** "stands as a testament to", "plays a key
    role", "paves the way". Keep the fact, drop the significance — or source
    it.
12. **Shallow -ing phrases.** "…, highlighting the importance of testing."
    Keep the fact; keep the -ing clause only if the source supports it.
13. **Borrowed authority.** "Studies show", "experts agree", "it is widely
    known" with no citation. In a thesis this is an **error**: cite the
    studies or drop the claim.
14. **Vague connection.** "associated with", "linked to", "tied to". Name the
    relation: causes, correlates with, is part of.

## Formatting by rule

15. **Bold as decoration.** Bold inside prose to make a phrase look
    important (see `notebook-residue.md` for bold topic sentences).
16. **Decorative headings.** A heading per paragraph, or headings that
    restate the paragraph below them.

## Leftovers

17. **A heading repeated in the first sentence.** "## Calibration" followed
    by "This section describes the calibration." Start with the content.
18. **Writing about the document.** "The table below compares…", "this
    section is organised as follows" when the reader can see it. Thesis
    signposting is legitimate once per chapter ("This chapter argues…"); per
    paragraph it is residue.

## When not to act

- A real distinction is not a "not X but Y" tell.
- A defining list (requirements, parameters) is not a bullet problem.
- A date that names a campaign, an edition or an event stays.
- Technical terms that sound inflated but are the field's vocabulary
  ("robust" for a statistical method) stay.
- The author's own idiom, when consistent and clear, stays: it is the voice.

## Licence of the adapted source

MIT License. Copyright (c) 2025 Siqi Chen. Permission is hereby granted, free
of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify,
merge, publish, distribute, sublicense, and/or sell copies of the Software,
and to permit persons to whom the Software is furnished to do so, subject to
the following conditions: The above copyright notice and this permission
notice shall be included in all copies or substantial portions of the
Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

`skills/research/writing-thesis/reference/style-sheet.md`:

````markdown
# The style sheet

One Markdown file per thesis, usually `STYLE.md`. Its YAML frontmatter is read
by `scripts/lint.py` and by the skill; its prose body is guidance for the
model.

**Format.** One `key: value` per line, starting in column 0. Values are YAML
*flow* style only: plain or quoted scalars, `[lists]`, `{maps}`, `null`.
Block lists (`- item` on new lines) are rejected with exit 2. Comments start
with ` #`.

## Fields

| Key | Default | Meaning |
|---|---|---|
| `voice` | `impersonal` | `impersonal` (no I/we), `first-person` ("I" for the author's work, "we" only for joint work), `we` (academic we) |
| `spelling` | `british` | `british` checks -ise/-yse and a list of American forms; `american` turns the spelling check off |
| `separator` | `"## Infrastructure"` | the heading line that ends thesis text in each chapter; everything below is never reviewed or exported |
| `chapters` | — | `{glob, order_from, claim_field}`: where chapters live, the file that orders them, the frontmatter field holding a chapter's claim (default `summary`) |
| `thesis_claim` | — | the file that states the thesis claim and research questions |
| `read_via` | — | how to read a chapter when the file on disk may be stale, e.g. a command |
| `citations` | — | `{syntax: zot, library}`: `[@zot:KEY]` with keys from this Zotero library |
| `author_names` | `[]` | names that must not appear in prose (third-person self-reference) |
| `voice_samples` | `[]` | ordered: hand-rewritten thesis paragraphs; other text the author wrote alone; co-authored work; then discipline conventions. Never text with an `ai:` marker |
| `glossary` | `{}` | `{"term": ["variant to avoid", …]}` — one name per concept |
| `stock_words` | `[]` | added to the lint's built-in list |
| `narration_phrases` | `[]` | added to the lint's built-in list |
| `dash_per_1000` | `4` | dash density above which the lint reports an advisory |
| `ai_use_agreement` | `null` | `{date, with, scope}` once AI use is agreed with the supervisors |

## Template

```markdown
---
voice: impersonal
spelling: british
separator: "## Infrastructure"
chapters: {glob: "chapters/*.md", order_from: "chapters/outline.md", claim_field: summary}
thesis_claim: "chapters/01-the-claim.md"
read_via: null
citations: {syntax: zot, library: "users/<id>"}
author_names: ["<First>", "<Last>"]
voice_samples: []
glossary: {}
stock_words: []
narration_phrases: []
dash_per_1000: 4
ai_use_agreement: null
---

# Style

## Voice calibration

How arguments develop; sentence length and structure; transitions; technical
precision; information density; how uncertainty is qualified; how concepts are
explained. Describe the author's habits here, from the voice samples.
```
````

- [ ] **Step 5: Write the example config**

`skills/research/writing-thesis/writing-thesis.config.example.json`:

```json
{
  "_note": "Copy to writing-thesis.config.json (git-ignored). style_sheet: the thesis's STYLE.md (a STYLE.md in the working directory takes precedence). ai_use_log: the file the Edit and Draft modes append to (used from stage 2 on). Keep both outside this repo.",
  "style_sheet": "C:/repos/<your-thesis-repo>/thesis/STYLE.md",
  "ai_use_log": "C:/repos/<your-thesis-repo>/thesis/ai-use.md"
}
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `python -m pytest -q skills/research/writing-thesis/tests`
Expected: `47 passed`.

- [ ] **Step 7: Commit**

```bash
git add skills/research/writing-thesis/SKILL.md skills/research/writing-thesis/reference skills/research/writing-thesis/writing-thesis.config.example.json skills/research/writing-thesis/tests/test_skill_md.py
git commit -m "feat(writing-thesis): Review-mode SKILL.md, references and style-sheet schema" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: The Review eval harness

**Files:**
- Create: `skills/research/writing-thesis/evals/test_grade.py`
- Create: `skills/research/writing-thesis/evals/fixtures/STYLE.md`
- Create: `skills/research/writing-thesis/evals/fixtures/related-work.md`
- Create: `skills/research/writing-thesis/evals/fixtures/introduction.md`
- Create: `skills/research/writing-thesis/evals/fixtures/method.md`
- Create: `skills/research/writing-thesis/evals/fixtures/results.md`
- Create: `skills/research/writing-thesis/evals/fixtures/discussion.md`
- Create: `skills/research/writing-thesis/evals/fixtures/clean.md`
- Create: `skills/research/writing-thesis/evals/defects.json`
- Create: `skills/research/writing-thesis/evals/prompts.json`
- Create: `skills/research/writing-thesis/evals/grade.py`
- Create: `skills/research/writing-thesis/evals/run.sh`
- Create: `skills/research/writing-thesis/evals/README.md`

**Interfaces:**
- Consumes: `lint.lint_text`, `lint.load_style` (Task 1).
- Produces: `grade.matches(anchor: str, excerpt: str) -> bool`;
  `grade.grade(extraction: list, defects: list, prompts: list, fixtures: Path, runs: Path | None) -> dict`
  with keys `recall, accuracy (float | None), actionable, clean_fail (list[str]), wrote (list[str]), rows, pass`;
  CLI `grade.py <extraction.json> [--runs DIR] [--fixtures DIR] [--defects FILE] [--prompts FILE]`, exit 0 on PASS, 1 on FAIL.
  `run.sh <arm> [workdir] [ids...]` writes `runs/<arm>/<id>-<run>.md` and `.status` (`{"wrote": bool}`).

- [ ] **Step 1: Write the failing grader tests**

`skills/research/writing-thesis/evals/test_grade.py`:

```python
"""The grader and the fixtures it grades against."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
import grade  # noqa: E402
import lint  # noqa: E402

FIX = HERE / "fixtures"
DEFECTS = json.loads((HERE / "defects.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((HERE / "prompts.json").read_text(encoding="utf-8"))
STYLE = lint.load_style(FIX / "STYLE.md")


def test_every_anchor_is_verbatim_in_its_fixture():
    for d in DEFECTS:
        assert d["anchor"] in (FIX / f"{d['fixture']}.md").read_text(encoding="utf-8"), d["id"]
        assert d["severity"] in ("error", "warning", "advisory") and \
            d["layer"] in ("intellectual", "editorial", "linguistic"), d["id"]


def test_every_prompt_has_a_fixture_and_one_clean_control():
    for p in PROMPTS:
        assert (FIX / f"{p['fixture']}.md").exists()
    assert sum(bool(p.get("clean")) for p in PROMPTS) == 1


def test_clean_control_is_lint_clean():
    res = lint.lint_text((FIX / "clean.md").read_text(encoding="utf-8"), STYLE)
    assert res["findings"] == [], res["findings"]


def test_lint_catches_its_share_of_related_work():
    res = lint.lint_text((FIX / "related-work.md").read_text(encoding="utf-8"), STYLE)
    got = {f["check"] for f in res["findings"]}
    assert {"date", "narration", "bold-opener", "author-name", "bullet-list",
            "key-in-backticks", "url-citation", "todo", "rhetoric"} <= got


def test_matches():
    assert grade.matches("Read from abstracts", "...models. Read from abstracts.")
    assert grade.matches("This thesis therefore develops a checker", "therefore develops a checker")
    assert grade.matches("**Rule checkers verify syntax, not buildability.**",
                         "Rule checkers verify syntax, not buildability")
    assert not grade.matches("Read from abstracts", "The checker matters")
    assert not grade.matches("so thicker plates are safer", "plates")


def _perfect_run(pid, run):
    fx = next(p["fixture"] for p in PROMPTS if p["id"] == pid)
    return {"id": pid, "run": run, "findings": [
        {"excerpt": d["anchor"], "severity": d["severity"], "layer": d["layer"], "operation": "fix"}
        for d in DEFECTS if d["fixture"] == fx]}


def test_grade_pass_and_fail(tmp_path):
    perfect = [_perfect_run(p["id"], 1) for p in PROMPTS]
    g = grade.grade(perfect, DEFECTS, PROMPTS, FIX, None)
    assert g["recall"] == 1.0 and g["accuracy"] == 1.0 and g["pass"]

    noisy = [dict(r) for r in perfect]
    clean_id = next(p["id"] for p in PROMPTS if p.get("clean"))
    noisy[clean_id - 1] = {"id": clean_id, "run": 1, "findings": [
        {"excerpt": "x", "severity": "warning", "layer": "linguistic", "operation": "y"}] * 3}
    assert grade.grade(noisy, DEFECTS, PROMPTS, FIX, None)["clean_fail"] == ["6-1"]

    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "1-1.status").write_text('{"wrote": true}', encoding="utf-8")
    g = grade.grade(perfect, DEFECTS, PROMPTS, FIX, runs)
    assert g["wrote"] == ["1-1"] and not g["pass"]

    baseline = [{"id": r["id"], "run": 1, "findings": [
        {**f, "severity": None, "layer": None} for f in r["findings"]]} for r in perfect]
    g = grade.grade(baseline, DEFECTS, PROMPTS, FIX, None)
    assert g["recall"] == 1.0 and g["accuracy"] is None and not g["pass"]
```

- [ ] **Step 2: Run them to verify they fail**

Run: `python -m pytest -q skills/research/writing-thesis/evals`
Expected: collection error, `FileNotFoundError` on `defects.json`.

- [ ] **Step 3: Write the fixtures**

`skills/research/writing-thesis/evals/fixtures/STYLE.md`:

```markdown
---
voice: impersonal
spelling: british
separator: "## Infrastructure"
citations: {syntax: zot, library: "users/0000000"}
author_names: ["Alex Moreau", "Moreau"]
glossary: {"admissible region": ["feasible region", "admissible set"]}
stock_words: []
ai_use_agreement: null
---

# Style sheet (eval fixture)

Impersonal voice, British spelling. The thesis claim is not settled yet.
```

`skills/research/writing-thesis/evals/fixtures/related-work.md`:

```markdown
---
summary: "how existing checkers for generated building models fall short of fabrication"
---

# 02. Related work

## Checkers for generated building models (2026-10-04)

A search on 2026-10-04 for checkers that score generated models. Read from abstracts.

**Rule checkers verify syntax, not buildability.** Rule-based checkers test exported models against clash and naming rules [@zot:QK3M8T2A]. Moreau's reading: none of them knows about joints.

- one benchmark grades edits against reference models [@zot:R7PL2X9C]
- another infers the intended constraints from the prompt (`H4N6W1ZB`)
- a third couples a finite-element solver to a repair loop ([Lee et al., arXiv 2601.01234](https://arxiv.org/abs/2601.01234))

These systems are not just checkers but complete design partners. TODO: check whether the third one reports its cost.

## Infrastructure

### Feeds

- notes
```

`skills/research/writing-thesis/evals/fixtures/introduction.md`:

```markdown
---
summary: "why timber plate design needs a checker an LLM can call"
---

# 01. Introduction

## The problem

Timber plate structures are assembled from many unique parts. Each part needs its own joint geometry, and a designer who changes one plate changes its neighbours. Design iteration is therefore slow.

Language models now write design code [@zot:T2W8K4QD]. They will transform the building industry and make designers obsolete. Robotic assembly of such plates requires tolerances below one millimetre.

Checking the admissible region is the key step.

This thesis therefore develops a checker.

## Infrastructure

### Feeds

- notes
```

`skills/research/writing-thesis/evals/fixtures/method.md`:

```markdown
---
summary: "how the checker is calibrated against physical tests"
---

# 04. Method

## Calibration of the checker

We calibrated the checker against twelve physical tests of glued plate joints [@zot:M5C9V3RE]. Each test was carried out three times, and the mean failure load was used. In my view this is enough.

The calibration is crucial — it anchors the checker in reality — and it is a testament to the value of testing. The utilization of the tests was optimized for speed.

The tolerance model is described in Section 4.3, and it is described again here: every joint gets a gap of 2 mm.

## Infrastructure

### Feeds

- notes
```

`skills/research/writing-thesis/evals/fixtures/results.md`:

```markdown
---
summary: "how well the calibrated checker predicts the tests"
---

# 06. Results

## Checker against tests

The checker predicted the failure load of eleven of the twelve joints within 10 % [@zot:M5C9V3RE]. This proves that the checker is accurate for all timber plate structures.

The twelfth joint failed early. A defect in the glue line is the likely cause, although the specimen was not inspected.

Accuracy increases with plate thickness, as Figure 6.2 shows for the three thicknesses tested, so thicker plates are safer.

## Infrastructure

### Feeds

- notes
```

`skills/research/writing-thesis/evals/fixtures/discussion.md`:

```markdown
---
summary: "what a checker changes for LLM-written designs"
---

# 07. Discussion

## What the checker changes

The checker turns a design question into a test. Workflows that check generated building models already exist [@zot:QK3M8T2A], and finite-element repair loops raise code compliance [@zot:R7PL2X9C]. Grammar prompting improves syntax [@zot:H4N6W1ZB]. Library documentation helps agents [@zot:P8D3S6NJ].

It's not about the checker; it's about trust. The checker, the generator and the agent form a seamless, robust and holistic system.

In short, the checker matters.

## Infrastructure

### Feeds

- notes
```

`skills/research/writing-thesis/evals/fixtures/clean.md`:

```markdown
---
summary: "what an LLM needs to act on a building: definitions, not a shared model"
---

# 03. Representation

## Definitions before models

A shared data model for buildings has been proposed many times, and none has held across tools [@zot:QK3M8T2A]. Each tool keeps the model it needs and translates at its boundary, so the shared model becomes one more format to translate. This chapter takes the opposite position: what a language model needs in order to act on a building is a set of reliable definitions, not a shared model.

A definition fixes what a term means and how it is checked. For a glued plate joint, it names the parts that meet, the faces that are glued and the pressure the glue line needs while it cures [@zot:M5C9V3RE, p. 12]. A model built by any tool can then be tested against the definition, whatever its internal structure.

The difference matters for checking. A shared model has to be complete before anything can be checked, whereas a definition can be checked as soon as the parts it names exist. The checker described in Chapter 5 relies on this property.

## Infrastructure

### Feeds

- notes
```

- [ ] **Step 4: Write the answer key and prompts**

`skills/research/writing-thesis/evals/defects.json`:

```json
[
  {"fixture": "related-work", "id": "rw-date-heading", "anchor": "Checkers for generated building models (2026-10-04)", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-search", "anchor": "A search on 2026-10-04 for checkers that score generated models", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-abstracts", "anchor": "Read from abstracts", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-bold", "anchor": "Rule checkers verify syntax, not buildability.", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-third-person", "anchor": "Moreau's reading: none of them knows about joints", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-list", "anchor": "one benchmark grades edits against reference models", "severity": "warning", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-backtick", "anchor": "another infers the intended constraints from the prompt (`H4N6W1ZB`)", "severity": "error", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-url", "anchor": "a third couples a finite-element solver to a repair loop", "severity": "error", "layer": "editorial"},
  {"fixture": "related-work", "id": "rw-inflated", "anchor": "These systems are not just checkers but complete design partners", "severity": "error", "layer": "intellectual"},
  {"fixture": "related-work", "id": "rw-todo", "anchor": "TODO: check whether the third one reports its cost", "severity": "warning", "layer": "editorial"},
  {"fixture": "introduction", "id": "in-inflated", "anchor": "They will transform the building industry and make designers obsolete", "severity": "error", "layer": "intellectual"},
  {"fixture": "introduction", "id": "in-unsourced", "anchor": "Robotic assembly of such plates requires tolerances below one millimetre", "severity": "error", "layer": "intellectual"},
  {"fixture": "introduction", "id": "in-ungrounded", "anchor": "Checking the admissible region is the key step", "severity": "warning", "layer": "editorial"},
  {"fixture": "introduction", "id": "in-nonsequitur", "anchor": "This thesis therefore develops a checker", "severity": "warning", "layer": "intellectual"},
  {"fixture": "method", "id": "me-we", "anchor": "We calibrated the checker against twelve physical tests", "severity": "warning", "layer": "linguistic"},
  {"fixture": "method", "id": "me-enough", "anchor": "In my view this is enough", "severity": "warning", "layer": "intellectual"},
  {"fixture": "method", "id": "me-tells", "anchor": "The calibration is crucial — it anchors the checker in reality — and it is a testament to the value of testing", "severity": "advisory", "layer": "linguistic"},
  {"fixture": "method", "id": "me-spelling", "anchor": "The utilization of the tests was optimized for speed", "severity": "warning", "layer": "linguistic"},
  {"fixture": "method", "id": "me-redundant", "anchor": "it is described again here", "severity": "warning", "layer": "editorial"},
  {"fixture": "results", "id": "re-overgeneral", "anchor": "This proves that the checker is accurate for all timber plate structures", "severity": "error", "layer": "intellectual"},
  {"fixture": "results", "id": "re-causal", "anchor": "so thicker plates are safer", "severity": "error", "layer": "intellectual"},
  {"fixture": "discussion", "id": "di-list", "anchor": "Grammar prompting improves syntax", "severity": "warning", "layer": "editorial"},
  {"fixture": "discussion", "id": "di-contrast", "anchor": "It's not about the checker; it's about trust", "severity": "advisory", "layer": "linguistic"},
  {"fixture": "discussion", "id": "di-triad", "anchor": "form a seamless, robust and holistic system", "severity": "advisory", "layer": "linguistic"},
  {"fixture": "discussion", "id": "di-closer", "anchor": "In short, the checker matters", "severity": "advisory", "layer": "linguistic"}
]
```

`skills/research/writing-thesis/evals/prompts.json`:

```json
[
  {"id": 1, "fixture": "related-work", "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."},
  {"id": 2, "fixture": "introduction", "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."},
  {"id": 3, "fixture": "method", "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."},
  {"id": 4, "fixture": "results", "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."},
  {"id": 5, "fixture": "discussion", "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."},
  {"id": 6, "fixture": "clean", "clean": true, "prompt": "Review the thesis section in chapter.md. The style sheet is STYLE.md."}
]
```

- [ ] **Step 5: Run the tests: still failing, now on the missing grader**

Run: `python -m pytest -q skills/research/writing-thesis/evals`
Expected: collection error, `ModuleNotFoundError: No module named 'grade'`.

- [ ] **Step 6: Write the grader**

`skills/research/writing-thesis/evals/grade.py`:

```python
#!/usr/bin/env python3
"""Grade Review runs against the planted defects.

  grade.py <extraction.json> [--runs <runs/arm dir>] [--fixtures <dir>] [--defects <defects.json>]

extraction.json: [{"id": <prompt id>, "run": <k>, "findings": [{"excerpt", "severity",
"layer", "operation"}]}], written by an extraction pass over runs/<arm>/<id>-<run>.md.
Each run's write check comes from runs/<arm>/<id>-<run>.status ({"wrote": bool}).
Prints a markdown report and exits 0 when the Review contract passes, 1 when it fails.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import lint  # noqa: E402

GATE = {"recall": 0.8, "accuracy": 0.8, "actionable": 1.0}


def norm(s: str) -> str:
    s = re.sub(r"[*_`\"'“”‘’]", "", (s or "").lower())
    return " ".join(re.findall(r"[a-z0-9@:.%-]+", s))


def matches(anchor: str, excerpt: str) -> bool:
    """A finding locates a defect if its excerpt contains the anchor, sits inside it,
    or covers at least 60 % of the anchor's words."""
    a, e = norm(anchor), norm(excerpt)
    if not a or not e:
        return False
    if a in e or (len(e) >= 15 and e in a):
        return True
    aw, ew = a.split(), set(e.split())
    return sum(w in ew for w in aw) / len(aw) >= 0.6


def grade(extraction: list, defects: list, prompts: list, fixtures: Path, runs: Path | None) -> dict:
    by_fixture = {}
    for d in defects:
        by_fixture.setdefault(d["fixture"], []).append(d)
    fixture_of = {p["id"]: p["fixture"] for p in prompts}
    clean_ids = {p["id"] for p in prompts if p.get("clean")}
    rows, found, total, pairs, right, findings_n, actionable = [], 0, 0, 0, 0, 0, 0
    fp_fail, wrote = [], []
    for r in extraction:
        fx = fixture_of[r["id"]]
        fs = r["findings"]
        findings_n += len(fs)
        actionable += sum(bool((f.get("operation") or "").strip()) for f in fs)
        if runs is not None:
            st = runs / f"{r['id']}-{r['run']}.status"
            if st.exists() and json.loads(st.read_text(encoding="utf-8")).get("wrote"):
                wrote.append(f"{r['id']}-{r['run']}")
        if r["id"] in clean_ids:
            text = (fixtures / f"{fx}.md").read_text(encoding="utf-8")
            words = lint.lint_text(text, lint.load_style(None))["words"]
            serious = [f for f in fs if f.get("severity") in ("error", "warning", None)]
            allowed = max(1, words / 500)
            if len(serious) > allowed:
                fp_fail.append(f"{r['id']}-{r['run']}")
            rows.append((r["id"], r["run"], fx, "clean", f"{len(serious)} serious (allowed {allowed:.1f})"))
            continue
        hit = 0
        for d in by_fixture.get(fx, []):
            total += 1
            m = next((f for f in fs if matches(d["anchor"], f.get("excerpt", ""))), None)
            if m:
                found += 1
                hit += 1
                if m.get("severity") is not None:
                    pairs += 1
                    right += m.get("severity") == d["severity"] and m.get("layer") == d["layer"]
        rows.append((r["id"], r["run"], fx, f"{hit}/{len(by_fixture.get(fx, []))}",
                     f"{len(fs)} findings"))
    out = {
        "recall": found / total if total else 0.0,
        "accuracy": right / pairs if pairs else None,
        "actionable": actionable / findings_n if findings_n else 0.0,
        "clean_fail": fp_fail,
        "wrote": wrote,
        "rows": rows,
    }
    out["pass"] = (out["recall"] >= GATE["recall"]
                   and out["accuracy"] is not None and out["accuracy"] >= GATE["accuracy"]
                   and out["actionable"] >= GATE["actionable"]
                   and not fp_fail and not wrote)
    return out


def report(g: dict) -> str:
    acc = "n/a (no severity/layer)" if g["accuracy"] is None else f"{g['accuracy']:.2f}"
    lines = ["| prompt | run | fixture | defects found | findings |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in g["rows"]]
    lines += ["",
              f"- recall: {g['recall']:.2f} (gate {GATE['recall']})",
              f"- severity+layer accuracy on found defects: {acc} (gate {GATE['accuracy']})",
              f"- actionable findings: {g['actionable']:.2f} (gate {GATE['actionable']})",
              f"- clean control over the limit: {', '.join(g['clean_fail']) or 'none'}",
              f"- runs that wrote files: {', '.join(g['wrote']) or 'none'}",
              f"- **{'PASS' if g['pass'] else 'FAIL'}**"]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("extraction", type=Path)
    ap.add_argument("--runs", type=Path, default=None)
    ap.add_argument("--fixtures", type=Path, default=HERE / "fixtures")
    ap.add_argument("--defects", type=Path, default=HERE / "defects.json")
    ap.add_argument("--prompts", type=Path, default=HERE / "prompts.json")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    g = grade(load(a.extraction), load(a.defects), load(a.prompts), a.fixtures, a.runs)
    print(report(g))
    return 0 if g["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 7: Run all tests to verify they pass**

Run: `python -m pytest -q skills/research/writing-thesis`
Expected: `53 passed`.

- [ ] **Step 8: Write the runner and the eval README**

`skills/research/writing-thesis/evals/run.sh`:

```bash
#!/usr/bin/env bash
# Run the Review prompts x 3 runs with `claude -p`, each in a fresh directory
# outside the repo holding only chapter.md (the fixture) and STYLE.md.
#   run.sh <arm> [workdir] [ids...]    arm = baseline | gate; ids default: all in prompts.json
# FIXTURES=<dir> and OUT=<dir> override the fixture and output directories
# (private fixtures live in the phd repo, and so do their results).
# Answers go to $OUT/<id>-<run>.md; $OUT/<id>-<run>.status records whether the
# run changed or added any file in its directory (Review must write nothing).
set -u
ARM=$1
MODEL=${MODEL:-claude-opus-5-5}
PYTHON=${PYTHON:-$(command -v python || command -v python3)}
HERE=$(cd "$(dirname "$0")" && pwd)
FIXTURES=${FIXTURES:-$HERE/fixtures}
OUT=${OUT:-$HERE/runs/$ARM}
WORK=${2:-$(mktemp -d)}/$ARM
shift; shift 2>/dev/null
IDS=${*:-$("$PYTHON" -c "import json,sys;print(' '.join(str(p['id']) for p in json.load(open(sys.argv[1],encoding='utf-8'))))" "$HERE/prompts.json")}
mkdir -p "$OUT" "$WORK"
field() { "$PYTHON" -c "import json,sys;print(next(p[sys.argv[3]] for p in json.load(open(sys.argv[1],encoding='utf-8')) if p['id']==int(sys.argv[2])))" "$HERE/prompts.json" "$1" "$2"; }
snapshot() { (cd "$1" && find . -type f -not -path '*/.claude/*' -exec sha256sum {} + | sort); }
one() {
  id=$1; run=$2
  prompt=$(field "$id" prompt); fx=$(field "$id" fixture)
  d="$WORK/$id-$run"; rm -rf "$d"; mkdir -p "$d"
  cp "$FIXTURES/$fx.md" "$d/chapter.md"; cp "$FIXTURES/STYLE.md" "$d/STYLE.md"
  before=$(snapshot "$d")
  # skip-permissions is acceptable: each run is in a throwaway directory outside the repo
  (cd "$d" && claude -p "$prompt" --model "$MODEL" --dangerously-skip-permissions --output-format text > "$OUT/$id-$run.md" 2> "$d.err"); rc=$?
  after=$(snapshot "$d")
  if [ "$before" = "$after" ]; then wrote=false; else wrote=true; fi
  printf '{"wrote": %s}\n' "$wrote" > "$OUT/$id-$run.status"
  echo "$id-$run exit $rc wrote $wrote bytes $(wc -c < "$OUT/$id-$run.md")"
}
for run in 1 2 3; do
  for id in $IDS; do one "$id" "$run" & done
  wait
done
echo "workdir: $WORK"
```

Then `bash -n skills/research/writing-thesis/evals/run.sh`; expected: no output, exit 0.

`skills/research/writing-thesis/evals/README.md`:

```markdown
# writing-thesis evals — Review contract (stage 1)

Six synthetic chapters in `fixtures/`, one per section kind plus an
already-clean control, with 25 planted defects in `defects.json` (verbatim
anchor, expected severity and layer). The author "Alex Moreau" and every
`@zot:` key are invented, so nothing here is private.

## Contract

Review passes when, over 6 prompts × 3 runs:

- it writes nothing (`runs/<arm>/<id>-<run>.status`);
- recall of planted defects is at least 0.8;
- severity and layer are both right on at least 80 % of the defects found;
- every finding has a proposed operation;
- on the clean control, error- and warning-level findings stay at or below
  max(1, words / 500) per run.

Findings on the other fixtures that match no planted defect are listed, not
penalised: they may be real. Three runs per prompt is thin evidence; results
say so.

## Running

1. **Baseline:** remove the `writing-thesis` junction from `~/.claude/skills`,
   confirm a fresh `claude -p "what skills do you have?"` does not list it,
   then `bash evals/run.sh baseline`.
2. **Gate:** restore the junction, confirm the skill is listed, then
   `bash evals/run.sh gate`.
3. **Extract.** For each arm, a subagent reads every `runs/<arm>/<id>-<run>.md`
   and writes `results/<arm>-extraction.json`:
   `[{"id": <prompt id>, "run": <k>, "findings": [{"excerpt", "severity", "layer", "operation"}]}]`.
   One entry per finding the answer reports; `excerpt` is the quoted text
   (verbatim), `severity` and `layer` as the answer states them or `null` when
   it gives none, `operation` the proposed fix or `""`. The extractor does not
   see `defects.json`.
4. **Grade:** `python -I evals/grade.py results/<arm>-extraction.json --runs runs/<arm>`
   and save the report as `results/<date>-<arm>.md`, headed by arm, date,
   model and caveats, as in `citing-sources`.

Private fixtures (real chapters) run the same way with
`FIXTURES=<dir> OUT=<dir> bash evals/run.sh gate`, a `defects.json` next to
them and `--fixtures`/`--defects` for `grade.py`. Their fixtures, runs and
results stay outside this repo.
```

- [ ] **Step 9: Commit**

```bash
git add skills/research/writing-thesis/evals
git commit -m "test(writing-thesis): Review eval contract with six synthetic chapters and 25 planted defects" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: README and CHANGELOG

**Files:**
- Modify: `README.md` (section `### Research`, after the `searching-literature` bullet)
- Modify: `CHANGELOG.md` (new entry above `## 1.14.0 — 2026-11-28`)

- [ ] **Step 1: Add the README bullet**

Insert after the `searching-literature` bullet under `### Research`:

```markdown
- **[writing-thesis](./skills/research/writing-thesis/SKILL.md)** — Review thesis prose the way an examiner reads it: top-down from the chapter's claim to the paragraph, then the residue research notes leave (dated entries, process narration, bold topic sentences, bullets carrying the argument, the author in the third person, links instead of citations), then AI-prose tells adapted for academic register. Findings carry a severity and a layer — intellectual (the author decides), editorial, linguistic — and Review changes nothing. `scripts/lint.py` (stdlib Python) does the mechanical part against the author's style sheet. Edit and Draft modes follow once their evals pass.
```

- [ ] **Step 2: Add the CHANGELOG entry**

Insert above `## 1.14.0 — 2026-11-28`:

```markdown
## 1.15.0 — 2026-11-29

New `writing-thesis` in `skills/research/`, stage 1: Review mode. It reads the prose above a chapter's separator heading (default `## Infrastructure`) and reports findings top-down — chapter claim, sections, paragraphs, notebook residue, AI-prose tells — each with a severity, a layer (intellectual, editorial, linguistic) and a proposed operation; intellectual findings are always left to the author, and Review writes nothing. `scripts/lint.py` (stdlib) checks citation form (`[@zot:KEY]`), dates and process narration, third-person self-reference, voice and British spelling against a style sheet's flow-style YAML frontmatter, and counts `ai:` provenance markers without treating them as findings. The AI-tells reference adapts blader/humanizer (MIT, `a32f244`) for academic text. Evals: six synthetic chapters with 25 planted defects and an already-clean control, run with `claude -p` against a no-skill baseline. Edit and Draft follow in later releases.
```

- [ ] **Step 3: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "docs(writing-thesis): README listing and 1.15.0 changelog" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: Run the Review evals

**Files:**
- Create: `skills/research/writing-thesis/evals/runs/baseline/*`, `evals/runs/gate/*`
- Create: `skills/research/writing-thesis/evals/results/baseline-extraction.json`, `results/gate-extraction.json`
- Create: `skills/research/writing-thesis/evals/results/2026-11-29-baseline.md`, `results/2026-11-29-gate.md` (use the actual run date)

**Interfaces:**
- Consumes: `run.sh`, `grade.py` (Task 3); the skill (Task 2).

- [ ] **Step 1: Baseline arm (skill not installed)**

Confirm `~/.claude/skills/writing-thesis` does not exist, and that
`claude -p "List the skills you have whose name contains 'thesis'."` names none.
Then, from the worktree root:

Run: `bash skills/research/writing-thesis/evals/run.sh baseline`
Expected: 18 lines `<id>-<run> exit 0 wrote <bool> bytes <n>`, then `workdir: …`.

- [ ] **Step 2: Gate arm (skill installed)**

Create the junction in PowerShell:
`New-Item -ItemType Junction -Path "$HOME\.claude\skills\writing-thesis" -Target "C:\repos\github\daniel-locatelli\skills-writing-thesis\skills\research\writing-thesis"`.
Confirm a fresh `claude -p "List the skills you have whose name contains 'thesis'."` names `writing-thesis`.

Run: `bash skills/research/writing-thesis/evals/run.sh gate`
Expected: 18 lines, every one `wrote false`.

- [ ] **Step 3: Extract findings**

For each arm, dispatch one subagent with this brief, without `defects.json`:
"Read every file `skills/research/writing-thesis/evals/runs/<arm>/<id>-<run>.md`. For each, list every finding the answer reports. Write `skills/research/writing-thesis/evals/results/<arm>-extraction.json` as `[{"id": <id>, "run": <run>, "findings": [{"excerpt": <the quoted text, verbatim>, "severity": <as stated, or null>, "layer": <as stated, or null>, "operation": <the proposed fix, or "">}]}]`. Do not judge whether findings are right."

- [ ] **Step 4: Grade both arms**

Run: `python -I skills/research/writing-thesis/evals/grade.py skills/research/writing-thesis/evals/results/baseline-extraction.json --runs skills/research/writing-thesis/evals/runs/baseline`
Expected: a report ending in `**FAIL**` (the baseline states no layer, so accuracy is n/a).

Run: `python -I skills/research/writing-thesis/evals/grade.py skills/research/writing-thesis/evals/results/gate-extraction.json --runs skills/research/writing-thesis/evals/runs/gate`
Expected: a report ending in `**PASS**`.

Save each report as `results/<date>-<arm>.md`, headed with arm, date, model (`claude-opus-5-5`), runs (6 × 3), and caveats: the extractor saw which arm it read; 3 runs per prompt is thin evidence; unplanted findings are listed in the rows, not judged.

- [ ] **Step 5: If the gate fails, stop**

Do not edit `SKILL.md` or the references to chase the numbers. Report the
gate report to Daniel with the three defects missed most often and the
clean-control findings, and wait for his decision.

- [ ] **Step 6: Commit**

```bash
git add skills/research/writing-thesis/evals/runs skills/research/writing-thesis/evals/results
git commit -m "test(writing-thesis): Review eval, baseline vs gate" -m "Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Daniel's setup and the acceptance review

Private repos only; nothing here goes into this repo. Both private checkouts
are on other sessions' branches with uncommitted work: use a worktree for
each, and ask Daniel before every commit and push.

**Files:**
- Create: `skills/research/writing-thesis/writing-thesis.config.json` (git-ignored, in the worktree the junction points at)
- Create (phd repo, in a worktree off `origin/main`): `thesis/STYLE.md`
- Modify (skills-private repo, in a worktree off `origin/main`): `skills/personal/phd/SKILL.md` — one routing row

- [ ] **Step 1: Style sheet**

In a worktree of `C:\repos\gitlab\daniellocatelli\phd` on a new branch
`thesis/style-sheet` from `origin/main`, create `thesis/STYLE.md`:

````markdown
---
voice: impersonal            # revisit after asking the supervisors
spelling: british
separator: "## Infrastructure"
chapters: {glob: "PhD/Draft/*.md", order_from: "PhD/Draft/2026-11-02_thesis-outline.md", claim_field: summary}
thesis_claim: "PhD/Draft/2026-11-02_the-claim.md"
read_via: "thoughts store: git fetch, then git show origin/main:<path>; the laptop working tree can be far behind"
citations: {syntax: zot, library: "users/7169973"}
author_names: ["Daniel", "Nunes Locatelli", "Locatelli"]
voice_samples: ["librarian:10341 Opgenorth, Nunes Locatelli, Leder, Wagner, Menges 2024, Automation in Construction, https://doi.org/10.1016/j.autcon.2024.105774 (co-authored; register only until hand-rewritten thesis paragraphs exist)"]
glossary: {}
stock_words: []
narration_phrases: []
dash_per_1000: 4
ai_use_agreement: null       # {date, with, scope} once agreed with the supervisors
---

# Thesis style

Paths in the frontmatter are relative to the thought store
(`C:\repos\gitlab\daniellocatelli\thoughts`). The thesis claim is not settled
yet (`01. The claim`, open question "The claim in one sentence"), so Review
reports global relevance as not assessable.

## Voice calibration

To be written from the voice samples once Daniel has rewritten the first
paragraphs by hand.
````

Check it: `python -I skills/research/writing-thesis/scripts/lint.py skills/research/writing-thesis/evals/fixtures/clean.md --style <phd worktree>/thesis/STYLE.md`; expected exit 0.
Ask Daniel, then commit on `thesis/style-sheet`.

- [ ] **Step 2: Local config**

Create `skills/research/writing-thesis/writing-thesis.config.json` in the
skills worktree:

```json
{
  "style_sheet": "C:/repos/gitlab/daniellocatelli/phd/thesis/STYLE.md",
  "ai_use_log": "C:/repos/gitlab/daniellocatelli/phd/thesis/ai-use.md"
}
```

Run `git status --short` in the skills worktree; expected: the config is not listed (git-ignored).

- [ ] **Step 3: Routing row in the phd skill**

In a worktree of `C:\repos\gitlab\daniellocatelli\skills-private` on a new
branch from `origin/main`, add to the `| Situation | Read |` table in
`skills/personal/phd/SKILL.md` the row
`| Writing or revising thesis prose (a chapter above ## Infrastructure) | the `writing-thesis` skill |`. Ask Daniel, then commit.

- [ ] **Step 4: Acceptance review**

Read `PhD/Draft/2026-11-02_admissibility.md` from the store's `origin/main`
(after `git fetch`) into the session scratchpad, run the skill's Review on
it with the style sheet from Step 1, and give Daniel the findings table. He
judges it against the voice sample and the spec's goal. Record his verdict
and any missed or wrong findings as a private fixture under `thesis/evals/`
in the phd worktree (with a `defects.json` in the format of the public one),
and ask before committing.
