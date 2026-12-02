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

## Running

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
