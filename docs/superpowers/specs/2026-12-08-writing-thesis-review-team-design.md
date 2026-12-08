# writing-thesis — Review by a team of agents: design

Status: agreed with Daniel 2026-12-08, not yet planned. Builds on the
readable-entries report (branch `feat/writing-thesis-readable-findings`,
10aa182).

## Why

A single-pass Review catches planted problems well (holdout2: recall 0.91,
labels 0.93), but nothing pushes back on what it flags. On both holdout2 clean
controls it reported 3–6 error- or warning-level findings per run against an
allowance of 1. Some were real gaps in the fixture and some were strictness.
On the first clean control the pre-change skill flagged as much (5, 4, 6),
so the format is not the cause. Daniel wants both more depth (more of the
argument's problems found) and more precision (fewer weak findings).

## Decisions

- **Every Review is a team Review.** There is no single-pass mode to choose.
- **Four reviewers raise findings, a defender contests them, a judge decides.**
- **The defender runs on Codex** when the author allows it, and on Claude
  otherwise or when Codex fails. The report's header says which.
- **The team must beat the single-pass Review** on the same fixtures before it
  replaces it (§ Evaluation).

## Roles

Each reviewer reads the whole chapter text above the separator, the style
sheet, the argument context (thesis and chapter claims) and the lint output.
Each gets its own role file in `reference/roles/` and nothing from the
others.

| Role | Asks | Owns |
|---|---|---|
| Supervisor | Does the chapter argue its claim, and does that claim serve the thesis? | chapter level, section order, missing steps, chapter fit |
| External examiner | Is every claim supported and no stronger than its evidence? Is the literature synthesised? | overclaims, non-sequiturs, unsourced numbers, sufficiency, listed sources |
| Domain expert | Are the technical statements right and reproducible? | physics, engineering and method errors, missing inputs, undefined terms |
| Editor | Does it read as a thesis, not as notes? | notebook residue, voice, spelling, citation form, AI tells; reads the lint output in context |

A reviewer may report outside its column. The judge merges duplicates.

**Defender.** Gets the chapter, the style sheet and the pooled findings (no
role names). For each finding it either concedes, or contests with the
strongest fair argument that the text is acceptable *for a doctoral thesis at
this stage*: the point is out of scope, already handled elsewhere in the text,
a matter of taste, or the claim is adequately hedged. It must quote the text
it relies on. It may not contest by appeal to what the author "probably
meant".

**Judge.** A fresh Claude agent. Gets the chapter, the findings and the
defence. For each finding it decides **keep**, **keep with change** (narrower
problem, lower severity or a different layer) or **drop**, with one sentence
of reason. It merges findings about the same passage and the same problem. It
does not add findings.

## Flow

1. Before reviewing: style sheet, chapter, argument context, lint, unchanged
   from today.
2. **Raise.** Four reviewer subagents in parallel (Agent tool). Each returns
   findings as JSON: `excerpt` (verbatim), `lines`, `problem`, `severity`,
   `layer`, `proposed_change`, `question` (intellectual only).
3. **Pool.** The main agent numbers the findings, drops exact duplicates and
   writes the pool to a temporary file outside the chapter's directory.
4. **Defend.** `scripts/defend.py` sends the chapter, style sheet and pool to
   Codex and returns JSON verdicts per finding (`concede` or `contest` with an
   argument and a quote). Claude plays the defender when Codex is not allowed,
   not installed, not logged in, or the call fails or times out.
5. **Judge.** One subagent returns the decision per finding.
6. **Report.** The main agent writes the readable report from the kept
   findings: header, Parts 1–4, Index. Two additions:
   - the header names the team and the defender's model, and any fallback;
   - after the Index, **Dropped after defence** lists each dropped finding in
     one line with the judge's reason, so nothing disappears silently.

Review still writes nothing to the chapter. Temporary files go in the
system temp directory and are deleted at the end.

## Codex as defender

- **Permission is a style-sheet setting**, private to the author:
  `external_models: {defender: codex}`. Absent or anything else → Claude. The
  chapter text goes to OpenAI only when this is set.
- **`scripts/defend.py`** (stdlib) in the public skill: runs `codex exec`
  read-only from an empty working directory, with a timeout, and validates
  that the reply parses as the verdict JSON. It follows `codex-opinion`'s
  handling of a timeout, an auth failure and an unusable reply, but does not
  depend on that private skill.
- Exit codes: 0 verdicts written, 2 Codex unavailable or not logged in, 3
  failed or unusable. On 2 or 3 the main agent falls back to Claude.

## Evaluation

Paired: the single-pass skill (10aa182) and the team run on the same
fixtures, 3 runs each, same model.

| Measure | Fixtures | Team must |
|---|---|---|
| Recall of planted problems | holdout2 (25) | stay ≥ 0.86 (at most 5 points below single pass, 0.91) and ≥ 0.8 |
| Severity + layer | holdout2 | stay ≥ 0.8 |
| Error/warning findings on clean chapters | holdout2 `clean.md`, holdout2b `clean.md` | at least halve the single-pass mean per run (3.7 and 5.3); target ≤ max(1, words/500) |
| Writes nothing | all | no file changed |
| Usefulness | Admissibility (private) | Daniel judges it more useful than the 36-finding Review |

- Reusing holdout2 is fair because both arms see the same chapters and
  neither was tuned on them. Any new fixture goes to a second model for review
  before it is committed and run.
- The defender's effect is measured separately: the extraction keeps the
  pooled (pre-defence) findings too, so recall before and after defence can be
  compared on the same runs.
- `extract.py` reads the Index as today; dropped findings are not in the
  Index, so they do not count against the clean control.
- Cost: about 24 team Reviews (18 holdout2, 3 + 3 clean). Eval runs need
  Codex installed and logged in on the machine running them, and the
  holdout style sheets set `external_models: {defender: codex}`.

## Out of scope

- Edit and Draft. Their eval contracts are unchanged.
- More than one round of debate (no reply from the reviewers to the defence).
- A single-pass mode kept alongside the team.
- Changing the clean-control threshold.

## Open

- Whether the judge should also see the reviewers' role names. Default: no,
  so it judges the argument, not the role.
