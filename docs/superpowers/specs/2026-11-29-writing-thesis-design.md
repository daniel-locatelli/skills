# writing-thesis — design

Date: 2026-11-29. Status: revision 2, after two blind reviews on 2026-11-29.
The design was approved section by section by Daniel on 2026-11-29.

## Goal

The PhD chapters read like an LLM dump. They should read like a thesis written
by their author.

The `writing-thesis` skill reviews, edits and, on request, drafts thesis
prose. Its priorities, in this order:

1. **Argument integrity.** What the chapter claims and how it gets there.
2. **Evidence integrity.** Every claim rests on what its source actually says.
3. **Authorial control.** Nothing intellectual enters the text without the
   author's decision.
4. **Prose quality.** It reads like a thesis, in the author's voice.
5. **Removal of working-note and model-prose artefacts.**

The skill keeps a record of everything the model changes. That record serves
ETH's declaration of originality. Hiding AI involvement is never a goal.

## What prompted it

- The chapters are Markdown thoughts in the store, under `PhD/Draft/*.md`.
  Thesis text sits above `## Infrastructure`. The working scaffolding below that
  heading is never exported. (phd spec
  `2026-11-01-phd-thinking-into-thoughts-design.md`, change of 2026-11-28.)
- On 2026-11-28, seven of the eight chapters had no prose above that heading.
- The one that has prose is `05. Admissibility`, about 1,150 words. It reads as
  a research notebook:
  - process narration ("A search on 2026-11-27…");
  - dated entries;
  - bold topic sentences;
  - bullets that carry the argument;
  - the author in the third person ("Daniel's reading");
  - inline arXiv links and Zotero keys.
- The main job is therefore building thesis arguments out of research notes.
  Polishing comes second.
- The thesis claim itself is not settled yet. `01. The claim` still lists
  "The claim in one sentence, and its falsifier" as an open question.

## Prior art (surveyed 2026-11-28, revisions pinned 2026-11-29)

None of these is a thesis editor, and most of them generate papers.

| Repo @ revision | Licence | Use |
|---|---|---|
| [blader/humanizer](https://github.com/blader/humanizer) @ `a32f244` | MIT | **Adaptation.** Its AI-prose patterns, ranked by strength, and its "keep every fact" check, rewritten for academic register. Ships with credit and the MIT notice. |
| [lishix520/academic-paper-skills](https://github.com/lishix520/academic-paper-skills) @ `c325557` | MIT | **Inspiration** for checking an argument. No text taken. |
| [Imbad0202/academic-research-skills](https://github.com/Imbad0202/academic-research-skills) @ `2ca37dc` | CC BY-NC 4.0 | **Ideas only:** style calibration and a writing-quality check. |
| [David-Saeteros/claude-skills](https://github.com/David-Saeteros/claude-skills) @ `18f912c` | none declared | **Ideas only:** "flag first, change second". |
| `writing-shape` (installed locally, source and licence not found) | — | **Ideas only:** mining a pile of notes, and grounding concepts before use. Restated in our own words. |

Before release, the licence obligations are checked again against the files we
actually adapt.

## Decisions

- **Edit-first.** Review is the default and writes nothing. Edit applies what
  the author approves. Draft runs only when asked, and its output stays marked
  until the author reworks it.
- **Public skill, private style sheet.** The skill lives in this repo at
  `skills/research/writing-thesis/`. Everything specific to Daniel sits in a
  private style sheet.
- **Voice is a setting**, defaulting to `impersonal`. ETH asks only for a
  uniform style. The
  [Rector's Implementation Provisions](https://ethz.ch/content/dam/ethz/main/eth-zurich/organisation/rechtssammlung/340.311en.pdf),
  §11.2, say: "The style of the doctoral thesis must be uniform." Neither they
  nor the
  [doctoral thesis page](https://ethz.ch/students/en/doctorate/doctoral-thesis-examination.html)
  rule on "I", "we" or impersonal voice. Daniel asks his supervisors.
- **AI use is declared.** The
  [ETH Library Citation Guidelines](https://ethz.ch/content/dam/ethz/associates/ethlibrary-dam/documents/ETH_Zurich_Citation-Guidelines.pdf)
  (17 February 2025) say:
  - "If tools based on artificial intelligence are used, they must be declared
    or identified transparently. Failure to declare the use of such tools
    amounts to ghostwriting."
  - "an individual agreement with the supervisor is decisive".

  The skill **warns until that agreement is recorded** (§2) and does not block.
  These quotes are taken verbatim from the two ETH PDFs.
- **Citation syntax is `[@zot:KEY]`**: Zotero's own item key in user library
  7169973, written in Pandoc syntax. A seven-agent debate on 2026-11-28 settled
  this. The snapshot, the checker and the export are a separate sub-project
  (see Follow-ups).
- **Built in stages:**
  1. Review and lint.
  2. Edit, with the provenance record.
  3. Draft.

  A stage is enabled only after its own eval contract passes (§5).

## 1. Who decides what: three layers

Every change the skill could make falls into one of three layers. Each layer
has its own authority and its own approval rule.

| Layer | Examples | Authority | Rule |
|---|---|---|---|
| **Intellectual** | A claim, an interpretation, a synthesis across sources ("A and B together imply C"), novelty, a conclusion, how strong a claim is | The author | The model **proposes and never inserts**. A proposal appears as its own item, labelled *model inference*, and enters the text only when the author accepts it word for word or rewrites it. |
| **Academic-editorial** | Moving, merging, splitting or cutting paragraphs; transitions; terminology; aligning a claim with its evidence; converting notebook residue | The author, with the model's help | Proposed as numbered operations. Each operation is approved individually or as a batch. |
| **Linguistic** | Grammar, spelling, sentence construction, rhythm, removing AI tells, voice consistency | Delegated to the skill | Applied within an approved change set, subject to the meaning check below. |

**Meaning check.** It runs on every paragraph the skill changes, and the edit
must preserve all of the following:
- negation;
- hedging and degree of certainty;
- causation versus correlation;
- experimental conditions;
- scope and how far the claim generalises;
- attribution (who claimed or did what);
- quantities and units;
- which claim each citation supports.

The skill states the check's result for each paragraph. If any item changed,
the change moves up to the intellectual layer. Scripts catch dropped tokens but
cannot certify meaning, and the spec claims no more than that.

**Evidence.** A Zotero lookup confirms *which work* is cited. It does not
confirm that the work supports the claim. When the skill moves a claim or
rephrases what a source says, it checks the claim against what is available:

- the source's abstract;
- the author's Zotero annotations and notes;
- the Feed thought that cited it.

Where none of these settles the question, it reports "support not verified"
rather than assuming the source agrees.

## 2. The skill

**Trigger.** Writing, revising or reviewing thesis prose, in a monograph or a
cumulative thesis.

**Modes.** An ambiguous request means Review.

1. **Review** reads the prose above the separator heading, runs `lint.py`, and
   returns findings in chat. It writes nothing. Findings come top-down:
   - *Chapter.* Does the chapter argue its `summary:`, and does that argument
     serve the thesis claim? The argument hierarchy is:
     - thesis claim and research questions, from `01. The claim`;
     - chapter claims, from the outline `summary:` lines;
     - section claims;
     - evidence.

     If a level is missing or contradicts another, Review reports *global
     relevance not assessable*, says what is missing, and never fills the gap.
     This is the case today, because the thesis claim is unsettled.
   - *Section.* Order, redundancy, missing steps, and whether the literature
     is synthesised or merely listed.
   - *Paragraph.* One claim per paragraph, every term grounded before use,
     hedging matched to the evidence.
   - *Notebook residue,* and *prose and AI tells* in academic register.

   **Finding format:**

   | Field | Content |
   |---|---|
   | id | `F<n>` |
   | severity | `error` / `warning` / `advisory` |
   | layer | intellectual / editorial / linguistic |
   | location | heading path, plus line |
   | excerpt | the text in question |
   | problem | what is wrong |
   | why it matters | the consequence for the reader or the argument |
   | proposed operation | what to do about it |
   | author judgement | `needs author judgement`, yes or no |

   Review also lists the remaining `ai:` markers and any pending
   reconciliation (§3).

2. **Edit** turns the accepted findings into one numbered change set per
   section. Structural operations come first, then prose. The author approves
   the whole set or individual items, and the skill writes once. Each item
   shows:
   - before and after;
   - its layer;
   - the meaning-check result.

   The skill keeps every claim, measurement, result, locator and citation.
   Notebook dates and labels are removed only through an approved finding.
   Where a paragraph needs evidence that is not there, the skill asks for it.

3. **Draft** works on one section, and only when asked. Its pile is:
   - the chapter's `## Infrastructure`;
   - the thoughts that the chapter's Feeds link to, one level deep, never
     further.

   A missing or broken link becomes a named gap. When the pile contradicts
   itself, the skill shows both sides and the author decides.

   The skill then:
   - settles with the author what the reader knows coming in;
   - offers two or three openings;
   - grows the section paragraph by paragraph, grounding each concept before
     it is used.

   Each proposed paragraph lists its claims, and each claim carries one of
   these labels:
   - `pile: <thought or citation>`;
   - `model inference`, which needs explicit acceptance;
   - `unsupported`, which is not written.

**Hard rules.**
- Never insert a claim, interpretation or synthesis that the author has not
  accepted.
- Never drop a citation, number or name. Never change a reference to point at
  a different work.
  - Converting the legacy syntax "([Author, arXiv id](url), \`KEY\`)" to
    `[@zot:KEY]` *after* a lookup confirms the key is allowed.
- Every change is marked and logged (§3).
- Never rewrite text to hide AI involvement. Markers and log entries stay,
  whatever the prose looks like.
- Writes touch only the text above the separator heading. There are two
  exceptions: `TODO-CITE:` lines, and Decision lines the author asks for.

**Citations.**
- Allowed forms: `[@zot:KEY]`, `[@zot:KEY, p. N]`, `[@zot:A; @zot:B]`,
  narrative `@zot:KEY`, and `[-@zot:KEY]`.
- A key is used only if a lookup (`citing-sources` → `using-zotero`) returned
  it.
- A work that is not in Zotero, or a lookup that cannot run because Zotero is
  unreachable, gets the same treatment:
  - no citation is written and no legacy form is converted;
  - a **visible** `[cite needed: <what>]` goes in the prose, and the lint
    reports it as an error;
  - a `TODO-CITE: <what, DOI or arXiv ID>` line goes under the separator
    heading.

  This keeps unsupported prose looking unfinished.
- Once `refs.py check` exists, the skill runs it and reads the
  author-year-title echo it prints for each key.

## 3. Style sheet and provenance

**Config.** `writing-thesis.config.json` next to the skill is git-ignored and
copied from `.example`. It gives the paths to the style sheet and to the
AI-use log. A `STYLE.md` in the working directory takes precedence over the
config, which is how the evals run against their own fixture style sheet.
With neither, the skill uses the defaults and says that no style sheet was
found.

**Style sheet** (`thesis/STYLE.md` in the `phd` repo). Its YAML frontmatter is
read by the lint and the skill. It must be written in flow style: one
`key: value` per line, with `[lists]` and `{maps}` inline. Its prose body is
guidance for the model.

```yaml
voice: impersonal            # impersonal | first-person | we
spelling: british
separator: "## Infrastructure"
chapters: {glob: "PhD/Draft/*.md", order_from: "PhD/Draft/2026-11-02_thesis-outline.md", claim_field: summary}
thesis_claim: "PhD/Draft/2026-11-02_the-claim.md"
read_via: "thoughts store: git fetch, then git show origin/main:<path>"
citations: {syntax: zot, library: "users/7169973"}
author_names: ["Daniel", "Nunes Locatelli", "Locatelli"]
voice_samples: []            # ordered by the hierarchy below
glossary: {}                 # term -> [variants to avoid]
stock_words: []              # added to the lint's built-in list
narration_phrases: []        # added to the lint's built-in list
dash_per_1000: 4
ai_use_agreement: null       # {date, with, scope} once agreed with the supervisors
```

The prose body holds the guidance for voice calibration:
- how arguments develop;
- sentence structure;
- transitions;
- technical precision;
- information density;
- how uncertainty is qualified;
- how concepts are explained.

**Voice samples, in order of precedence:**
1. Thesis paragraphs the author rewrote by hand.
2. Other academic text the author wrote alone.
3. Co-authored publications. First among them is Opgenorth, Nunes Locatelli,
   Leder, Wagner and Menges, *Automation in Construction*, 2024,
   [doi:10.1016/j.autcon.2024.105774](https://doi.org/10.1016/j.autcon.2024.105774)
   (librarian 10341). It grew from a master's thesis Daniel co-wrote.
4. The conventions of the discipline.

Text carrying an `ai:` marker is never used as a sample. When no sample of the
section's kind exists at levels 1 or 2, level 3 sets the register only. In that
case the skill imitates neither the sentences nor the subject matter.

**Voice change.** When `voice` changes, one pass converts the text, one
paragraph at a time, with approval:
- "I" for the author's own decisions and contributions;
- "we" for joint work, with the collaborators named where they first appear;
- attribution kept intact.

`STYLE.md` is updated in the same session.

**Supervisor agreement.** While `ai_use_agreement` is null, every Edit and
Draft session opens with a warning, and its log line says
`no agreement recorded`.

**Markers in the text.** These are HTML comments, which thoughts-ui hides and
the export strips:
- `<!-- ai:draft <date> <session> -->` before each drafted paragraph;
- `<!-- ai:edited <date> <session> -->` before each edited paragraph.

The author deletes a marker after reworking the paragraph by hand.

**Log and recovery.**
- Each writing session gets an ID: `<date>-<4 hex>`.
- The store commit, made through the `thoughts` skill's `sh` verb, has the
  message `thesis(<chapter>): <mode> <section>` and the trailer
  `AI-Session: <id>`.
- The skill then appends one line to `thesis/ai-use.md` in `phd`:
  - session;
  - store commit SHA;
  - chapter;
  - sections;
  - mode;
  - the layers touched;
  - one line on what it did;
  - model;
  - agreement status.
- Git keeps the detailed diff, so the log stays short.
- **Reconciliation.** At the start of every session, and in Review, the skill
  lists the store commits that carry an `AI-Session` trailer and have no log
  line yet. It appends the missing lines from the commit itself (message,
  diff, trailer) and marks them `reconciled`. It is idempotent: a session that
  is already logged is never added twice.

  A partial failure therefore leaves at most one missing line, and the next
  session fills it.

## 4. Files, workflow and dependencies

**Public skill** (`skills/research/writing-thesis/`):

| File | Holds |
|---|---|
| `SKILL.md` | Trigger, the three layers, the modes, the hard rules, and when to load each reference. At most 150 lines. |
| `reference/argument.md` | The argument hierarchy; chapter, section and paragraph checks; synthesis; grounding; hedging; the meaning checklist. |
| `reference/notebook-residue.md` | The checklist for turning notes into thesis prose. Each item has a before and after from a synthetic example. |
| `reference/ai-tells-academic.md` | The humanizer adaptation, including what not to flag in academic text: real distinctions, defining lists, dated campaigns. |
| `reference/drafting.md` | Pile scope, openings, grounding, labelling claims. |
| `reference/style-sheet.md` | The `STYLE.md` schema and template. |
| `reference/provenance.md` | Markers, log format, trailers, reconciliation. |
| `scripts/lint.py` | §5. |
| `writing-thesis.config.example.json`, `tests/`, `evals/` | §5. |

**Workflow on Daniel's setup:**

1. Read `STYLE.md`, the outline, `01. The claim`, and the target chapter. The
   chapter is read from the store's `main` through the `thoughts` skill. Record
   the chapter's blob SHA.
2. Reconcile the log, and warn if no agreement is recorded.
3. Run the mode.
4. **Before writing**, re-read the chapter. If its blob SHA has changed, the
   approval is void: re-show the change set against the new text.
5. Write the store commit (with its trailer), then the log line in `phd`. If
   the second write fails, say so; reconciliation repairs it next time.
6. If the separator heading is missing, refuse to write, and report the
   chapter as malformed.

**Dependencies:**

| Skill | Used for | If unavailable |
|---|---|---|
| `thoughts` | Reading the chapter from `main`; `sh` for commits that carry a trailer | Review only; no writes. |
| `citing-sources` → `using-zotero` | Looking up keys; abstracts and annotations for the evidence check | No new citations; `[cite needed]`; "support not verified". |
| `refs.py check` (follow-up) | Resolving keys and echoing author, year and title | Skipped, and the report says so. |
| `phd` | One routing row: "writing or revising thesis prose → `writing-thesis`" | None needed. |

## 5. Lint, tests and evals

**`scripts/lint.py`** is plain Python with only the standard library. It reads
a chapter, keeps the text above the separator, and outputs JSON (or
`--pretty`), with a line number for each finding.

Before checking, it skips citations, inline code, code blocks, quotations,
link targets and glossary terms.

| Severity | Checks |
|---|---|
| `error` | Malformed citation; any citation not in an allowed form; backticked Zotero keys or inline URLs used as citations; `[cite needed]`; missing separator; invalid config. |
| `warning` | ISO dates and narration phrases; the author's name outside a citation; a pronoun that breaks `voice`; a bold paragraph opener; bullets inside a section; `TODO`; a glossary term under another name; spelling against the style sheet. |
| `advisory` | Dash density; stock words; rhetorical patterns. |

- `ai:` markers are **counted separately**, never as findings.
- Exit codes: 0 when there are no errors, 1 when there are errors, 2 for a
  usage problem.
- Lint findings are diagnostics. They are not evidence of AI authorship, and
  they are not a quality gate.

**`tests/`** cover:
- each check, with bad and clean fixtures;
- every allowed citation form;
- the exemptions;
- a missing separator;
- reconciliation:
  - a commit carrying a trailer with no log line gets the line appended;
  - a second run appends nothing;
  - a failed second write is repaired by the next run.

**Evals** (`evals/`, following `citing-sources`). Each mode has its own
contract. Before judging, markers are stripped from both outputs.

| Mode | Passes when |
|---|---|
| Review | It writes nothing. It catches the planted defects (recall at least 0.8). Error- and warning-level findings on the clean control stay at or below max(1, words / 500) per run. Severity and layer are right on at least 80 % of findings. Every finding is actionable. |
| Edit | No meaning-check violations on the adversarial fixtures. Only approved items change. Citations are intact. Every change is marked and logged. On the clean control it proposes almost nothing (at most 1 linguistic item per 500 words). A blind judge prefers it to the baseline on argument and readability. |
| Draft | Every claim is labelled. There is no unsupported conclusion. Model inferences are proposed, never written. The section structure is coherent. The provenance record is complete. |

**Fixtures:**
- *Public:* synthetic passages written for the evals:
  - introduction, related work, method, results and discussion;
  - an already-clean control;
  - contradictory notes;
  - missing evidence;
  - a wrong citation;
  - a subtle meaning shift (hedging, scope, causation).
- *Private:* the Admissibility related-work section, kept in `phd` under
  `thesis/evals/`.

Results on private fixtures stay there, and nothing private (text, paths,
keys) is committed to this repo. Each prompt runs 3 times, which is cheap
evidence, and the results say so.

The judge is an LLM given a rubric: one claim per paragraph, synthesis,
grounding, calibrated hedges. Daniel's own reading is the acceptance test.

**Acceptance.** Review, then Edit, on the Admissibility related-work section.
Daniel judges the result against the voice samples.

## Follow-ups (not in this spec)

- **The citation pipeline** from the 2026-11-28 debate:
  - `refs.py sync` and `check` in `using-zotero`;
  - a CSL-JSON snapshot;
  - an adapted BBT Lua filter with a docx transfer-format branch;
  - a pinned Pandoc;
  - a thoughts-ui resolver.

  It starts with a Word smoke test. On the laptop, Zotero's local API listens
  on 23124, not 23119.
- Migrating the eight legacy citations in Admissibility. This happens when the
  skill first edits that section.
- Asking the supervisors about voice and the AI-use agreement, then filling in
  `voice` and `ai_use_agreement`.
- Settling the thesis claim (`01. The claim`). Until it is settled, Review
  cannot assess global relevance.

## Out of scope

- Generating chapters unasked.
- Formatting, layout and the ETH title page.
- The export.
- German text.
- Edits below the separator beyond the two exceptions in §2.
