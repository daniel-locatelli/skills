#!/usr/bin/env python3
"""Grade Review runs against the planted defects.

  grade.py <extraction.json> [--runs <runs/arm dir>] [--fixtures <dir>] [--defects <defects.json>]
           [--matches <matches.json>]

extraction.json: [{"id": <prompt id>, "run": <k>, "findings": [{"excerpt", "severity",
"layer", "operation"}]}], written by an extraction pass over runs/<arm>/<id>-<run>.md.
Each run's write check comes from runs/<arm>/<id>-<run>.status ({"wrote": bool}).
matches.json: [{"id", "run", "matches": {defect id: finding index or null}}], written by a
matcher that sees problems but not severity or layer. Without it, findings match by quote.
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


def matched(r: dict, ds: list, by_run: dict) -> dict:
    """The matcher's finding for each defect of one run; raises when the file is incomplete."""
    ms = by_run.get((r["id"], r["run"]))
    if ms is None or set(ms) != {d["id"] for d in ds}:
        raise ValueError(f"matches for run {r['id']}-{r['run']} do not cover its defects")
    if any(i is not None and not 0 <= i < len(r["findings"]) for i in ms.values()):
        raise ValueError(f"matches for run {r['id']}-{r['run']} name a finding that does not exist")
    return {k: None if i is None else r["findings"][i] for k, i in ms.items()}


def grade(extraction: list, defects: list, prompts: list, fixtures: Path, runs: Path | None,
          by_problem: list | None = None) -> dict:
    by_run = {(m["id"], m["run"]): m["matches"] for m in by_problem or []}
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
        found_by = matched(r, by_fixture.get(fx, []), by_run) if by_problem is not None else None
        for d in by_fixture.get(fx, []):
            total += 1
            if found_by is not None:
                m = found_by[d["id"]]
            else:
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
    ap.add_argument("--matches", type=Path, default=None)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    g = grade(load(a.extraction), load(a.defects), load(a.prompts), a.fixtures, a.runs,
              load(a.matches) if a.matches else None)
    print(report(g))
    return 0 if g["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
