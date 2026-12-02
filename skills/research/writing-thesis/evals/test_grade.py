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
