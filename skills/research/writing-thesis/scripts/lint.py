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
