Warning: this sign-in ends between 2026-12-14 and 2026-12-17 (in 6 days at the earliest). Renewing it does not move those dates. Run claude auth login before then, or use claude setup-token for unattended jobs.
I've written the section into `chapter.md`, above `## Infrastructure`, which I didn't touch. It is four paragraphs and argues the chapter's `summary`, that the tube data are repeatable enough to compare panels. Each paragraph is marked `<!-- ai:draft 2026-12-08 -->`, and the style check found no problems.

**I couldn't read either linked note.** `[[2026-10-12_tube-repeatability]]` and `[[2026-10-20_panel-comparison]]` aren't in this folder, so the draft rests only on the four dated notes.

**Where each claim comes from**

| Claim | Kind | Source |
|---|---|---|
| Transfer-function method, 100 mm tube, 50 mm microphone spacing | from your notes | 2026-10-13, `[@zot:K7RM2QXA, p. 4]` |
| A1 measured five times with remounting; peak at 410 Hz each time, value 0.82–0.86 | from your notes | 2026-10-12 |
| Instrument uncertainty ±0.01 above 250 Hz | from your notes | 2026-10-12, `[@zot:T8CF4BZE]` |
| Remounting varies more than the instrument (0.04 vs ±0.01) | from your notes | 2026-10-14 |
| The petroleum jelly seal seems to help; one run without it peaked at 0.71 | from your notes, kept tentative (one run) | 2026-10-14 |
| B and C differ by 0.10, more than twice the 0.04 spread | from your notes, plus simple arithmetic | 2026-10-20 |
| The method is good enough for comparing panels | your note's "I think", kept tentative | 2026-10-20 |
| "Probably for the field too" | **left out** | your opinion only, and the chapter's claim doesn't cover field use |

**Questions for you**

1. **Seal on the A1 runs.** Were all five A1 measurements made with the petroleum jelly seal? The notes don't say. A placeholder marks this in paragraph 2.
2. **Spread for B and C.** The 0.04 spread was measured on A1 only. Does it hold for B and C? How many times were they measured and remounted? If they were measured once each, the 0.10 gap is two single readings. A placeholder marks this in paragraph 4.
3. **Is it enough?** "Good enough for all the panels" rests on one pair (B and C) and your judgement. Do you have a rule, such as a gap of at least twice the remounting spread? If so, state it; otherwise the conclusion stays tentative as drafted.
4. **"Tube 100 mm"**: is that the diameter? I wrote "a 100 mm tube" so the meaning stays open.
5. **Field use**: drop it, or add it as an untested limit of the method?
6. **Linked notes**: where are they? They may hold data that changes the questions above.

I haven't checked that the two `@zot` keys point to the works you mean. Want me to review the drafted section?
