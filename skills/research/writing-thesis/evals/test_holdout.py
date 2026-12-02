"""The holdout set, the table extraction and grading by matched problem."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
import extract  # noqa: E402
import grade  # noqa: E402
import lint  # noqa: E402

HOLD = HERE / "holdout"
DEFECTS = json.loads((HOLD / "defects.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((HERE / "prompts.json").read_text(encoding="utf-8"))
HEAD = "| " + " | ".join(extract.COLUMNS) + " |\n" + "|---" * 9 + "|\n"


def test_holdout_anchors_are_verbatim_and_unique():
    for d in DEFECTS:
        assert (HOLD / f"{d['fixture']}.md").read_text(encoding="utf-8").count(d["anchor"]) == 1, d["id"]
        assert d["problem"], d["id"]
    assert len({d["id"] for d in DEFECTS}) == len(DEFECTS) == 25


def test_holdout_clean_control_is_lint_clean():
    style = lint.load_style(HOLD / "STYLE.md")
    res = lint.lint_text((HOLD / "clean.md").read_text(encoding="utf-8"), style)
    assert res["findings"] == [], res["findings"]


def test_parse_table():
    text = HEAD + "| F1 | Error | intellectual | L3 | \"a \\| b\" | wrong | why | fix it | yes |\n\nAfter."
    assert extract.parse_table(text) == [
        {"excerpt": '"a | b"', "problem": "wrong", "severity": "error", "layer": "intellectual", "operation": "fix it"}]
    with pytest.raises(ValueError):
        extract.parse_table("No table here.")
    assert extract.parse_table(HEAD + "| – | – | – | – | – | no findings | – | – | – |\n") == []
    with pytest.raises(ValueError):
        extract.parse_table(HEAD + "| F1 | error | too few |\n")
    row = "| F1 | error | editorial | L3 | x | p | w | o | no |\n"
    assert len(extract.parse_table(HEAD + "| **Chapter** |" + " |" * 8 + "\n" + row)) == 1
    with pytest.raises(ValueError):
        extract.parse_table(HEAD + row.replace("error", "serious"))


def test_blind_input_hides_the_labels():
    ext = [{"id": p["id"], "run": 1, "findings": [
        {"excerpt": "e", "problem": "p", "severity": "error", "layer": "editorial", "operation": "o"}]} for p in PROMPTS]
    b = extract.blind(ext, DEFECTS, PROMPTS)
    assert len(b) == 5  # the clean control needs no matching
    assert "severity" not in json.dumps(b) and "layer" not in json.dumps(b)


def test_grade_by_matches_scores_the_matched_finding():
    prompts = [p for p in PROMPTS if p["fixture"] == "results"]
    pid = prompts[0]["id"]
    ext = [{"id": pid, "run": 1, "findings": [
        {"excerpt": "so warmth prevents gaps", "severity": "advisory", "layer": "linguistic", "operation": "x"},
        {"excerpt": "elsewhere", "severity": "error", "layer": "intellectual", "operation": "x"}]}]
    m = [{"id": pid, "run": 1, "matches": {"re-causal": 1, "re-overgeneral": None}}]
    g = grade.grade(ext, DEFECTS, prompts, HOLD, None, m)
    assert g["recall"] == 0.5 and g["accuracy"] == 1.0
    with pytest.raises(ValueError):
        grade.grade(ext, DEFECTS, prompts, HOLD, None, [{"id": pid, "run": 1, "matches": {"re-causal": 1}}])
    with pytest.raises(ValueError):
        grade.grade(ext, DEFECTS, prompts, HOLD, None, [{"id": pid, "run": 1, "matches": {"re-causal": 7, "re-overgeneral": None}}])
