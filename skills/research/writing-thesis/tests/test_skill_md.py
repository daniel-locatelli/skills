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
    for must in ("**Review** is released", "reference/draft-provisional.md", "write freehand", "## Who decides what", "## Red flags",
                 "[@zot:KEY]", "not assessable", "Review writes nothing", "never hide AI involvement",
                 "## Report", "**The problem.**", "**Proposed change.**", "**You decide.**", "## Index", "Part 4. Clean-up",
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
