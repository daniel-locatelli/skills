"""SKILL.md stays a short core; cite.py output details live in reference/ and load on demand."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_skill_md_is_short_and_references_real_files():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: citing-sources\ndescription: Use before writing any citation")
    assert "including a passing mention in casual chat" in text.split("---", 2)[1]
    body = text.split("---", 2)[2]
    assert len(body.split()) < 500, f"SKILL.md body is {len(body.split())} words"
    for rel in ("scripts/cite.py", "reference/cite-py.md"):
        assert rel in text and (ROOT / rel).exists(), rel
    for must in ("cite.py doi", "cite.py arxiv", "cite.py find", "SIBLINGS",
                 "(unverified, not found)", "https://doi.org/<doi>", "## Red flags"):
        assert must in text, must


def test_reference_covers_output_and_environment():
    ref = (ROOT / "reference" / "cite-py.md").read_text(encoding="utf-8")
    for must in ("`citation`", "`short`", "`link`", "`record`", "`siblings`", "--all",
                 "lookup failed", "check failed", "CITE_MAILTO", "OPENALEX_API_KEY"):
        assert must in ref, must
