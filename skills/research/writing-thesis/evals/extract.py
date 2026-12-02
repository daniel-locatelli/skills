#!/usr/bin/env python3
"""Turn gate answers into an extraction, and prepare the blind matching step.

  extract.py table <runs dir> <extraction.json> [--empty 6-2 ...]
      Parse the skill's nine-column findings table in every <id>-<run>.md.
      An answer without a parsable table stops the script: nothing is skipped.
      --empty names answers that were read and report no findings in prose.
  extract.py blind <extraction.json> <defects.json> <blind.json> [--prompts FILE]
      Write what the matcher may see: excerpts and problems, no severity or layer.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLUMNS = ["id", "severity", "layer", "location", "excerpt", "problem",
           "why it matters", "proposed operation", "author judgement"]

SEVERITIES = ("error", "warning", "advisory")
LAYERS = ("intellectual", "editorial", "linguistic")


def cells(line: str) -> list[str]:
    """Split a table row on unescaped pipes."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def parse_table(text: str) -> list[dict]:
    findings, inside, none = [], False, False
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            inside = False
            continue
        c = cells(line)
        if [x.lower() for x in c] == COLUMNS:
            inside = True
        elif inside and not all(re.fullmatch(r":?-+:?", x) for x in c):
            if len(c) != len(COLUMNS):
                raise ValueError(f"{len(c)} cells, expected {len(COLUMNS)}: {line[:80]}")
            if not any(c[1:]):
                continue  # a label row ("Chapter") that splits the table
            if [x for x in c if x not in ("–", "—", "-", "")] == ["no findings"]:
                none = True
                continue
            row = dict(zip(COLUMNS, c))
            findings.append({"excerpt": row["excerpt"], "problem": row["problem"],
                             "severity": row["severity"].strip("*` ").lower(),
                             "layer": row["layer"].strip("*` ").lower(),
                             "operation": row["proposed operation"]})
            f = findings[-1]
            if f["severity"] not in SEVERITIES or f["layer"] not in LAYERS:
                raise ValueError(f"unknown severity or layer: {line[:80]}")
    if not findings and not none:
        raise ValueError("no findings table")
    return findings


def blind(extraction: list, defects: list, prompts: list) -> list:
    fixture_of = {p["id"]: p["fixture"] for p in prompts if not p.get("clean")}
    return [{"id": r["id"], "run": r["run"],
             "defects": [{k: d[k] for k in ("id", "anchor", "problem")}
                         for d in defects if d["fixture"] == fixture_of[r["id"]]],
             "findings": [{"i": i, "excerpt": f["excerpt"], "problem": f["problem"]}
                          for i, f in enumerate(r["findings"])]}
            for r in extraction if r["id"] in fixture_of]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("table")
    t.add_argument("runs", type=Path)
    t.add_argument("out", type=Path)
    t.add_argument("--empty", nargs="*", default=[])
    b = sp.add_parser("blind")
    b.add_argument("extraction", type=Path)
    b.add_argument("defects", type=Path)
    b.add_argument("out", type=Path)
    b.add_argument("--prompts", type=Path, default=HERE / "prompts.json")
    a = ap.parse_args(argv)
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    if a.cmd == "table":
        data = []
        for p in sorted(a.runs.glob("*-*.md")):
            pid, run = p.stem.split("-")
            try:
                fs = [] if p.stem in a.empty else parse_table(p.read_text(encoding="utf-8"))
                data.append({"id": int(pid), "run": int(run), "findings": fs})
            except ValueError as e:
                print(f"{p.name}: {e}", file=sys.stderr)
                return 1
    else:
        data = blind(load(a.extraction), load(a.defects), load(a.prompts))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(data)} runs, {sum(len(r['findings']) for r in data)} findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
