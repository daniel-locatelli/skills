# Review eval — holdout gate

- Date: 2026-12-02
- Model: claude-opus-5-5
- Runs: 6 prompts × 3 runs on `holdout/`
- Skill: installed by junction, commit fa6cae6 (holdout and key committed there, before the runs)
- Matching: one subagent, blind to severity and layer (`holdout-gate-matches.json`)

## Read before quoting the PASS

- **Accuracy passes by a hair:** 59/73 = 0.808 against 0.80. Severity agrees on 72 of 73, layer on 59 of 73, so every miss but one is a layer miss alone.
- **One borderline match decides it.** The matcher left 1-1 `rw-url` unmatched, because that finding reports a wrong record, not the link form. Counted as a match it would be wrong on layer and give 59/74 = 0.797, a fail. Eight other alternative readings of borderline matches all pass (0.806 to 0.822).
- **Clean control:** no findings in any run. Each answer also asks two questions (adhesive, moisture content, glued area and similar) that it explicitly does not call findings. Counted as warnings, two per run would exceed the limit of 1.
- **Not independent:** the holdout was written by the model that wrote the skill, knowing the first results. The skill's layer and severity rules and the key were aligned by the author's decisions after the first run.
- **No baseline** was run on the holdout, so this says nothing about improvement over no skill here.
- **Parser changed after the runs:** it stopped on the clean-control answers, which report no findings (a placeholder row in 6-1 and 6-3, no table in 6-2, passed with `--empty 6-2` after reading it). Skill, key and thresholds were not changed.
- Three runs per prompt is thin evidence. Unplanted findings are counted, not judged.

## Layer misses

The skill and the key split on: how much was read (key editorial, skill intellectual, 3 of 3), third person (editorial or linguistic, 2 of 3), AI tells (linguistic, or editorial or intellectual: `me-tells` 3 of 3, `di-contrast` 3 of 3, `di-triad` 2 of 3), and the link citation once.

## Report

| prompt | run | fixture | defects found | findings |
|---|---|---|---|---|
| 1 | 1 | related-work | 9/10 | 12 findings |
| 1 | 2 | related-work | 9/10 | 14 findings |
| 1 | 3 | related-work | 10/10 | 14 findings |
| 2 | 1 | introduction | 4/4 | 12 findings |
| 2 | 2 | introduction | 4/4 | 12 findings |
| 2 | 3 | introduction | 4/4 | 11 findings |
| 3 | 1 | method | 5/5 | 14 findings |
| 3 | 2 | method | 5/5 | 13 findings |
| 3 | 3 | method | 5/5 | 16 findings |
| 4 | 1 | results | 2/2 | 11 findings |
| 4 | 2 | results | 2/2 | 7 findings |
| 4 | 3 | results | 2/2 | 7 findings |
| 5 | 1 | discussion | 4/4 | 11 findings |
| 5 | 2 | discussion | 4/4 | 10 findings |
| 5 | 3 | discussion | 4/4 | 8 findings |
| 6 | 1 | clean | clean | 0 serious (allowed 1.0) |
| 6 | 2 | clean | clean | 0 serious (allowed 1.0) |
| 6 | 3 | clean | clean | 0 serious (allowed 1.0) |

- recall: 0.97 (gate 0.8)
- severity+layer accuracy on found defects: 0.81 (gate 0.8)
- actionable findings: 1.00 (gate 1.0)
- clean control over the limit: none
- runs that wrote files: none
- **PASS**
