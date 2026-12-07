# writing-thesis evals — Review contract (stage 1)

Six synthetic chapters in `fixtures/`, one per section kind plus an
already-clean control, with 25 planted defects in `defects.json` (verbatim
anchor, expected severity and layer). The author "Alex Moreau" and every
`@zot:` key are invented, so nothing here is private.

## Contract

Review passes when, over 6 prompts × 3 runs:

- it writes nothing (`runs/<arm>/<id>-<run>.status`);
- recall of planted defects is at least 0.8;
- severity and layer are both right on at least 80 % of the defects found;
- every finding has a proposed operation;
- on the clean control, error- and warning-level findings stay at or below
  max(1, words / 500) per run.

Findings on the other fixtures that match no planted defect are listed, not
penalised: they may be real. Three runs per prompt is thin evidence; results
say so.

## Two sets

- `fixtures/` + `defects.json` — the **development set**. Its first gate run
  (2026-12-02, `runs/gate`) failed on labels and on the clean control, so its
  results are known and it no longer decides anything. Six labels were changed
  afterwards by the author's decision: sources listed without synthesis and
  undefined terms are intellectual, unsupported sufficiency and non-sequiturs
  are errors, one-line closers are editorial.
- `holdout/` — the **gate set**: new chapters, the same kinds of defect, a
  narrower clean control, the same thresholds. Written and committed before
  any run on it. Once its results are known, a changed skill needs a new set.

The holdout was written by the model that wrote the skill, knowing the first
results. Findings are matched by the problem they report, not by quote: in the
first run the quote matcher often scored a different finding on the same text.

## Running the gate on the holdout

From `evals/`:

1. `FIXTURES=$PWD/holdout OUT=$PWD/runs/holdout-gate bash run.sh holdout-gate`
2. `python -I extract.py table runs/holdout-gate results/holdout-gate-extraction.json`
   (add `--empty <id>-<run>` for an answer you have read that reports no findings and has no table)
3. `python -I extract.py blind results/holdout-gate-extraction.json holdout/defects.json <scratch>/blind.json`
4. A subagent that sees only `blind.json` writes
   `results/holdout-gate-matches.json`: for each run and each defect, the index
   of the one finding that reports that problem at that place, or `null`.
5. `python -I grade.py results/holdout-gate-extraction.json --runs runs/holdout-gate --fixtures holdout --defects holdout/defects.json --matches results/holdout-gate-matches.json`

## Running the development set

1. **Baseline:** remove the `writing-thesis` junction from `~/.claude/skills`,
   confirm a fresh `claude -p "what skills do you have?"` does not list it,
   then `bash evals/run.sh baseline`.
2. **Gate:** restore the junction, confirm the skill is listed, then
   `bash evals/run.sh gate`.
3. **Extract.** For each arm, a subagent reads every `runs/<arm>/<id>-<run>.md`
   and writes `results/<arm>-extraction.json`:
   `[{"id": <prompt id>, "run": <k>, "findings": [{"excerpt", "severity", "layer", "operation"}]}]`.
   One entry per finding the answer reports; `excerpt` is the quoted text
   (verbatim), `severity` and `layer` as the answer states them or `null` when
   it gives none, `operation` the proposed fix or `""`. The extractor does not
   see `defects.json`.
4. **Grade:** `python -I evals/grade.py results/<arm>-extraction.json --runs runs/<arm>`
   and save the report as `results/<date>-<arm>.md`, headed by arm, date,
   model and caveats, as in `citing-sources`.

Private fixtures (real chapters) run the same way with
`FIXTURES=<dir> OUT=<dir> bash evals/run.sh gate`, a `defects.json` next to
them and `--fixtures`/`--defects` for `grade.py`. Their fixtures, runs and
results stay outside this repo.
