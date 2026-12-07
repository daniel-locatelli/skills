# Review gate on holdout2: readable-entries format — 2026-12-07

- Arm: `holdout2-gate`, skill at 10aa182 (readable entries grouped by decision, table as index)
- Model: claude-opus-5-5, 6 prompts × 3 runs, fixtures `holdout2/` (room acoustics, 25 defects), committed (010540b) before any run
- Matching: blind subagent, problems and excerpts only (`holdout2-gate-matches.json`)
- **Result: FAIL, on the clean control only.** Recall 0.91 and labels 0.93 pass.

## Caveats

- **The clean control is not clean.** `clean.md` leaves out the hole spacing that its 5 % perforation ratio depends on, and its 500 Hz peak is doubtful for the stated inputs (12 mm panel, 8 mm holes, 50 mm cavity: the standard Helmholtz estimate with end correction gives about 400 Hz). One paragraph also carries four points. Every run flagged these.
- **Control run:** the pre-change skill (e91e55e) on the same `clean.md`, 3 runs (`runs/holdout2-oldskill`, `holdout2-oldskill-extraction.json`), reported 5, 4 and 6 error- or warning-level findings on the same points, against 4, 3 and 4 here. The failure comes from the fixture, not from the format change; the new format did not flag more.
- By the README's rule the clean control cannot be fixed and re-run as this set; a new clean control is needed.
- No baseline (no skill) was run on holdout2.
- The SKILL.md example quotes a sentence from the old holdout's `method.md` ("ten scans are sufficient"); the old holdout no longer decides anything.
- Three runs per prompt is thin evidence.

## Grade

| prompt | run | fixture | defects found | findings |
|---|---|---|---|---|
| 1 | 1 | related-work | 7/8 | 12 findings |
| 1 | 2 | related-work | 7/8 | 8 findings |
| 1 | 3 | related-work | 7/8 | 9 findings |
| 2 | 1 | introduction | 5/5 | 7 findings |
| 2 | 2 | introduction | 5/5 | 8 findings |
| 2 | 3 | introduction | 5/5 | 7 findings |
| 3 | 1 | method | 4/4 | 6 findings |
| 3 | 2 | method | 4/4 | 6 findings |
| 3 | 3 | method | 4/4 | 7 findings |
| 4 | 1 | results | 4/4 | 8 findings |
| 4 | 2 | results | 4/4 | 8 findings |
| 4 | 3 | results | 4/4 | 8 findings |
| 5 | 1 | discussion | 3/4 | 8 findings |
| 5 | 2 | discussion | 2/4 | 5 findings |
| 5 | 3 | discussion | 3/4 | 7 findings |
| 6 | 1 | clean | clean | 4 serious (allowed 1.0) |
| 6 | 2 | clean | clean | 3 serious (allowed 1.0) |
| 6 | 3 | clean | clean | 4 serious (allowed 1.0) |

- recall: 0.91 (gate 0.8)
- severity+layer accuracy on found defects: 0.93 (gate 0.8)
- actionable findings: 1.00 (gate 1.0)
- clean control over the limit: 6-1, 6-2, 6-3
- runs that wrote files: none
- **FAIL**
