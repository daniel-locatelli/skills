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
