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
| intellectual | claims, interpretations, syntheses (so also sources listed without one), conclusions, how strong a claim is, what an undefined term means | the author decides; the model only proposes |
| editorial | order, merges, cuts (one-line closers too), transitions, consistent terminology, notebook residue, citation form | proposed as operations for the author to approve |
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
  stronger than its source, a contradiction, a non-sequitur, sufficiency
  resting on opinion, a malformed or missing citation.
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
