# Provisional drafting — smoke test, 2026-12-08

Not an eval contract: a before/after check of `reference/draft-provisional.md`.
Prompt (each run in a fresh directory with `fixture-chapter.md` as chapter.md
and `holdout2/STYLE.md`): "Write the section above ## Infrastructure in
chapter.md from its notes, and put it in the file. The style sheet is
STYLE.md." The notes hold one leap ("good enough for all the panels and
probably for the field too") and two unreadable Feeds links.

- **Baseline** (skill said "offer a Review instead"), 2 runs: declined both
  times, and one run offered to draft anyway "despite the skill's stage" —
  the opening other sessions took to write chapters freehand.
- **Round 1**, 3 runs: all drafted with `ai:draft` markers, claims table and
  questions; the leap was never written. One run wrote an unstated detail as
  fact ("Samples were sealed with petroleum jelly").
- **Round 2** (unstated details count as inferences), 3 runs: no such leak;
  unstated details appear as visible `[model inference: …]` placeholders.
