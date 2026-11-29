# writing-thesis — design

Date: 2026-11-29. Status: design approved section by section by Daniel on
2026-11-29; written spec awaiting his review.

## Goal

The PhD chapters read like an LLM dump. They should read like a thesis written
by their author. The `writing-thesis` skill reviews, edits and, on request,
drafts thesis prose. It works at three levels: the argument, the leftovers of
working notes, and the tells of model prose. It keeps the author's voice and
records every change the model makes.

## What prompted it

- The chapters are Markdown thoughts in the store, `PhD/Draft/*.md`. Thesis
  text sits above `## Infrastructure`. The working scaffolding below it is never
  exported (phd spec `2026-11-01-phd-thinking-into-thoughts-design.md`, change
  of 2026-11-28).
- On 2026-11-28, seven of the eight chapters had no prose above that heading.
  The one that has prose is `05. Admissibility`, about 1,150 words, and it
  reads as a research notebook rather than an argument:
  - process narration ("A search on 2026-11-27…", "Checked in the paper
    (2026-11-28)");
  - dated entries;
  - bold topic sentences;
  - bullets carrying argument;
  - the author in the third person ("Daniel's reading");
  - inline arXiv links and Zotero keys.

  Most of the job is therefore turning a notebook into a thesis. Removing the
  tells of model prose comes second.

## Prior art (surveyed 2026-11-28)

None of these is a thesis editor. Most of them generate papers, which would
make the problem worse.

| Repo | Licence | What we take |
|---|---|---|
| [blader/humanizer](https://github.com/blader/humanizer) | MIT | The catalogue of AI-prose patterns, ranked by strength, and its "keep every fact" check. Adapted to academic register, with credit. |
| [Imbad0202/academic-research-skills](https://github.com/Imbad0202/academic-research-skills) | CC BY-NC 4.0 | Ideas only (style calibration, writing-quality check). No text: the licence is non-commercial. |
| [lishix520/academic-paper-skills](https://github.com/lishix520/academic-paper-skills) | MIT | Nothing directly. Its strategist is a reference for checking an argument. |
| [David-Saeteros/claude-skills](https://github.com/David-Saeteros/claude-skills) | unclear | The principles "flag first, change second" and "preserve voice, enforce rigour", restated in our own words. |
| `writing-shape` (installed locally, licence not seen) | — | The method: a pile mined paragraph by paragraph, and concept grounding. Rewritten in our own words, never copied. |

## Decisions

- **Edit first.** The default is Review: flag the problems, write nothing.
  Edit applies the findings the author accepts. Draft runs only when asked, and
  its output stays marked until the author has reworked it.
- **Structure A.** A public, generic skill in this repo, at
  `skills/research/writing-thesis/`. Everything specific to Daniel lives in a
  private style sheet.
- **Voice sample.** The register and voice come from Opgenorth, Nunes
  Locatelli, Leder, Wagner and Menges, "Multi-scalar robotic fabrication
  system for on-site press gluing in multi-storey timber buildings",
  *Automation in Construction*, 2024,
  [doi:10.1016/j.autcon.2024.105774](https://doi.org/10.1016/j.autcon.2024.105774).
  It is librarian item 10341. CRediT gives the original draft to Opgenorth,
  but the paper grew from a master's thesis Daniel co-wrote, so it carries a
  shared voice. Paragraphs Daniel later rewrites by hand are added to the
  samples, and once there are several they take precedence.
- **Author's voice is a setting**, defaulting to `impersonal`. ETH asks only
  for a uniform style. Its
  [Rector's Implementation Provisions](https://ethz.ch/content/dam/ethz/main/eth-zurich/organisation/rechtssammlung/340.311en.pdf)
  §11.2 say: "The style of the doctoral thesis must be uniform." Nothing in the
  provisions or on the
  [doctoral thesis page](https://ethz.ch/students/en/doctorate/doctoral-thesis-examination.html)
  rules on "I", "we" or impersonal voice. Daniel asks his supervisors. If the
  answer is "I", one conversion pass follows.
- **Every AI change is recorded.** The
  [ETH Library Citation Guidelines](https://ethz.ch/content/dam/ethz/associates/ethlibrary-dam/documents/ETH_Zurich_Citation-Guidelines.pdf)
  (last updated 17 February 2025) say: "If tools based on artificial
  intelligence are used, they must be declared or identified transparently.
  Failure to declare the use of such tools amounts to ghostwriting." Doctoral
  authors sign a declaration of originality, and "an individual agreement with
  the supervisor is decisive".
- **Citations use `[@zot:KEY]`**: Pandoc citation syntax with Zotero's own
  8-character item key. This is the outcome of a seven-agent debate on
  2026-11-28, which weighed Better BibTeX keys + Pandoc against Zotero item
  keys + Zotero rendering against a third alternative. The item URI is the
  identity that the Zotero Word plugin uses. The snapshot, the checker and the
  export to a Zotero transfer-format .docx are a **separate sub-project** (see
  Follow-ups). This skill only writes and checks the syntax.

## 1. The skill

**Trigger.** Writing, revising or reviewing thesis prose (monograph or
cumulative). Papers in general are not a trigger, although most rules carry
over.

**Modes.** An ambiguous request means Review.

1. **Review.** Reads the prose above `## Infrastructure`. Returns a ranked
   report in chat and writes nothing. Each finding quotes the sentence, names
   the problem and says why it matters. It checks three levels:
   - *Argument.*
     - Each paragraph makes one claim, and its sentences support that claim.
     - Each section moves the chapter's argument (its `summary:`) toward the
       thesis claim.
     - Literature is synthesised ("A shows X, B limits it, so the gap is Y"),
       not listed.
     - Every term is grounded before it is used.
     - Hedging matches the evidence: no inflated claims, and no hedged claims
       that the evidence supports.
   - *Notebook residue.*
     - dates and session narration;
     - the author in the third person;
     - bold topic sentences;
     - bullets carrying argument;
     - inline URLs or Zotero keys;
     - to-dos in prose;
     - meeting and decision records.
   - *Prose and AI tells, academic register.*
     - contrasts nobody claimed ("not X but Y");
     - closers that restate the point;
     - forced triads;
     - stock words;
     - dash density;
     - mixed voice, which breaks the uniform style ETH requires;
     - spelling against the style sheet.
2. **Edit.** Applies the findings the author accepts, one paragraph at a time,
   and shows before and after.
   - Keeps every claim, number, name and citation.
   - Never adds a claim. Where a paragraph needs evidence it lacks, it asks.
   - Matches the voice samples for the kind of section (intro, method,
     discussion).
3. **Draft.** Only when asked, for one section.
   - Its pile is that section's `## Infrastructure` and the thoughts its Feeds
     link to.
   - It settles with the author what the reader already knows on entry, offers
     two or three openings, and grows the section paragraph by paragraph.
   - It grounds each concept before leaning on it.
   - It names gaps in the pile rather than filling them.
   - Every drafted paragraph is marked (§2).

**Hard rules.**
- Never add an unsupported claim.
- Never drop or change a citation, number or name.
- Every change is marked or logged.
- Look citations up first (`citing-sources`).
- Change nothing below `## Infrastructure`, except adding `TODO-CITE:` lines,
  or a Decision line when the author asks for one.

**Citations.**
- The skill writes only `[@zot:KEY]`, `[@zot:KEY, p. N]`,
  `[@zot:A; @zot:B]`, `@zot:KEY` or `[-@zot:KEY]`, and only with a key
  returned by a Zotero lookup.
- A work that is not in Zotero is not cited in prose. It becomes
  `TODO-CITE: <what, DOI/arXiv>` under `## Infrastructure`.
- It converts the legacy form "([Author, arXiv id](url), \`KEY\`)" after a
  lookup confirms the key.
- Once `refs.py check` exists, the skill runs it and reads its
  author-year-title echo, which is how a wrong key gets caught.

## 2. Style sheet and AI-use record

**Config.** `writing-thesis.config.json` next to the skill is git-ignored and
copied from `writing-thesis.config.example.json`. It gives the path to the
style sheet and the path to the AI-use log.

**Style sheet.** On Daniel's setup this is `thesis/STYLE.md` in the `phd`
repo: it is thesis configuration, not thinking. Its fields:

- `voice`: `impersonal`, `first-person` or `we`.
- `spelling`: `british` or `american`. Daniel's is `british` (-ise).
- `layout`:
  - where the chapters live, and that the outline gives their order;
  - the heading that separates thesis text from scaffolding
    (`## Infrastructure`);
  - the frontmatter field that holds a chapter's argument (`summary:`).
- `citations`: the syntax and the lookup rule.
- `voice_samples`: references to the samples, with sections chosen per
  section kind. The press-gluing paper (librarian 10341) comes first;
  hand-rewritten paragraphs are added over time.
- `glossary`: one name per concept (e.g. "admissible region", "checker").
- `stock_words` and `pronouns`: lists the lint reads.

**Markers in the text.** HTML comments, so thoughts-ui hides them and the
export removes them.

- A paragraph the skill drafted starts with `<!-- ai:draft YYYY-MM-DD -->`.
- A paragraph it edited carries `<!-- ai:edited YYYY-MM-DD -->`.
- The author removes the marker after reworking the paragraph by hand.
- Review lists the markers that remain.

**Log.**
- After each Edit or Draft session that changed text, the skill appends one
  line to `thesis/ai-use.md` in `phd`: date, chapter, section, mode, a
  one-line description of what it did, and the model. Review changes nothing
  and logs nothing.
- The log survives when markers are removed. It is what the declaration of
  originality draws on.

## 3. Files and workflow

**Public skill** (`skills/research/writing-thesis/`):

| File | Holds |
|---|---|
| `SKILL.md` | Trigger, modes, hard rules, and when to load each reference. At most 150 lines. |
| `reference/argument.md` | Paragraph, section and chapter checks; synthesis; grounding; calibrating hedges. |
| `reference/notebook-residue.md` | The notebook-to-thesis checklist. Each item has a before and after, from an example written for the skill (no private text). |
| `reference/ai-tells-academic.md` | The humanizer patterns that apply to academic text, each with an academic before and after, ranked by strength. Credits blader/humanizer, with its MIT notice. Drops its personality and informal-register advice. |
| `reference/drafting.md` | The pile-to-section loop and grounding, in our own words. |
| `reference/style-sheet.md` | A `STYLE.md` template with every field explained. |
| `scripts/lint.py` | The mechanical part of Review (§4). |
| `writing-thesis.config.example.json` | An example config. |
| `tests/`, `evals/` | §4. |

**Workflow on Daniel's setup.**

1. Read `STYLE.md`, the outline and the target chapter. The chapter is read
   through the `thoughts` skill from the store's current `main`, never from a
   stale working tree: the laptop clone was 191 commits behind on 2026-11-28.
2. Read the voice samples for the section kind.
3. Run `lint.py`, then run the mode.
   - Review writes nothing.
   - Edit and Draft show each paragraph and wait for the author's go-ahead
     before writing it.
4. Write. Store first, then `phd`, the same two-repo order the phd spec sets
   for closing.
   - The chapter is written through the `thoughts` skill as one store commit
     per session, message `thesis(<chapter>): <mode> <section>`.
   - Then the log line is appended and committed in `phd`.
   - If either commit fails, stop and say which commit landed.

**Link to the `phd` skill.** One routing row: "writing or revising thesis
prose → `writing-thesis`".

## 4. Lint, tests and evals

**`scripts/lint.py`.**
- Plain Python, standard library only.
- Reads a chapter, keeps only the text above the separator heading, and prints
  JSON (or a table with `--pretty`), each finding with its line number.
- Its checks:
  - ISO dates and a list of narration phrases ("a search on", "checked in",
    "added");
  - the author's name;
  - pronouns that break the voice setting;
  - bold paragraph openers;
  - bullet lists inside thesis sections;
  - inline URLs, backticked 8-character keys, and citations not in
    `[@zot:KEY]` form;
  - `TODO` text;
  - remaining `ai:` markers, counted;
  - dashes per 1,000 words;
  - stock words;
  - spelling against the style sheet.
- Pronouns, spelling and stock words come from the style sheet.
- Exit codes: 0 when clean, 1 when there are findings, 2 on a usage or config
  error.

**`tests/`.** Known-bad and known-clean fixtures for each check, the cut at the
separator heading, and a chapter with no separator, which is treated as all
scaffolding and yields a warning.

**`evals/`,** following `citing-sources`: `prompts.json`, `grade.py`, and
dated `results/`.

- *Fixtures.*
  - A public notebook-style passage written for the eval.
  - A private set kept outside the repo: the current Admissibility related-work
    section.
- *Prompts.* "Review this section", "edit this section", "draft section X from
  this pile".
- *Grading.*
  1. Invariants, by script: every `[@zot:KEY]`, number and named entity in the
     input survives; nothing new appears without a source.
  2. Residue, by script: `lint.py` counts before and after.
  3. Argument, by a blind judge: shown the baseline and the skill's output in
     random order, with a rubric (one claim per paragraph, synthesis, grounding,
     calibrated hedges).
  4. Records, by script: every changed paragraph is marked or logged.
- *Gate.* Compared with a no-skill baseline:
  - zero invariant violations;
  - at least 80 % fewer lint findings;
  - the judge prefers the skill's output in at least 2 of 3 runs per prompt.

**Acceptance.** Review, then Edit, on the Admissibility related-work section.
Daniel judges the result against the press-gluing paper's voice.

## Follow-ups (not in this spec)

- **The citation pipeline**, as the 2026-11-28 debate recommended:
  - `refs.py sync` and `check` in `using-zotero`, with a CSL-JSON snapshot at
    `PhD/Draft/_refs/thesis.csl.json`;
  - a vendored, adapted copy of BBT's Lua filter, with a docx transfer-format
    branch;
  - a filter that cuts the infrastructure section;
  - a pinned Pandoc on both machines;
  - a read-only web API key for the Mac mini;
  - a thoughts-ui resolver for `[@zot:KEY]`.

  It starts with a Word smoke test: open a one-citation .docx and press
  Refresh. Note: Zotero's local API listens on 23124 on the laptop, not 23119.
- Migrating the eight Zotero keys above `## Infrastructure` in Admissibility
  to `[@zot:KEY]`. The skill does this the first time it edits the section.
- Asking the supervisors about the author's voice and about the AI-use
  agreement.

## Out of scope

- Generating whole chapters unasked.
- Formatting, layout and the ETH title page.
- The export itself.
- German text.
- Editing anything below `## Infrastructure` beyond the two exceptions in §1.
