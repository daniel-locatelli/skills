"""SKILL.md stays a short core; details live in reference/ and load on demand."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_skill_md_is_short_and_references_real_files():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: searching-literature\ndescription: Use when ")
    body = text.split("---", 2)[2]
    assert len(body.split()) < 400, f"SKILL.md body is {len(body.split())} words"
    for rel in ("scripts/lit.py", "reference/reading-results.md"):
        assert rel in text and (ROOT / rel).exists(), rel
    for cmd in ("search", "refs", "cites", "snowball", "published", "--no-zotero", "--table"):
        assert f"lit.py {cmd}" in text or cmd in text, cmd


def test_reference_covers_every_state():
    ref = (ROOT / "reference" / "reading-results.md").read_text(encoding="utf-8")
    for state in ("`published`", "`not_found`", "`unknown`", "`present`", "`unavailable`", "`skipped`",
                  "`partial`", "`incomplete.value`", "`cut`", "`refused`",
                  "OPENALEX_API_KEY", "SEMANTIC_SCHOLAR_API_KEY"):
        assert state in ref, state
    assert "S2" not in ref
