Warning: this sign-in ends between 2026-12-14 and 2026-12-17 (in 6 days at the earliest). Renewing it does not move those dates. Run claude auth login before then, or use claude setup-token for unattended jobs.
I've added the section to `chapter.md`, between the chapter title and `## Infrastructure`. It's five paragraphs, each marked `<!-- ai:draft 2026-12-08 -->`, and nothing below the separator changed. The lint against `STYLE.md` came back clean: no errors, warnings or advisories, with the 5 draft markers counted.

The section's claim comes from the chapter's `summary`: "the impedance-tube data are repeatable enough to compare panels". I used only the Notes as sources. I couldn't find either Feeds link, `[[2026-10-12_tube-repeatability]]` or `[[2026-10-20_panel-comparison]]`, so anything in them is missing from the draft. Wherever a sentence needed a step your notes don't state, I left a visible `[model inference: …]` placeholder instead of writing it as fact.

## Claims

| Claim | Kind | Source |
|---|---|---|
| Transfer-function method, mic spacing 50 mm, 100 mm tube | pile | note 10-13, `[@zot:K7RM2QXA, p. 4]` |
| Tube manual quotes ±0.01 above 250 Hz | pile | note 10-12, `[@zot:T8CF4BZE]` |
| A1 measured five times, remounted each time; peak at 410 Hz, value 0.82–0.86 | pile | note 10-12 |
| Spread 0.04 > ±0.01, so remounting matters more than the instrument (stated for this disc only) | pile | note 10-14 |
| Without the petroleum-jelly seal the peak dropped to 0.71; the seal matters (hedged: one trial) | pile | note 10-14 |
| B and C differ by 0.10 at the peak, 2.5× the A1 spread | pile (arithmetic on the notes) | note 10-20 |
| B–C difference is unlikely to come from remounting | pile, made conditional on the A1 spread holding for B and C | note 10-20 ("I think…") |
| Opening framing; 100 mm is the inner diameter; what ±0.01 refers to; seal used for all A1 runs; A1 spread holds for B and C | model inference | placeholders in the text |
| Method is good enough "for all the panels" and "probably for the field" | unsupported | not written |

## Questions for you

1. **Opening sentence.** Do you want one that frames the section, and should it repeat the summary's wording?
2. **Tube size.** Is 100 mm the inner diameter?
3. **The ±0.01.** What does the manual's figure refer to: uncertainty of the absorption coefficient, repeatability, or something else?
4. **Seal.** Was the petroleum jelly used in all five A1 measurements?
5. **B and C.** Were they measured more than once, or does the argument rely on the spread from disc A1 also holding for them? The 10-20 note's conclusion depends on this.
6. **All panels and the field.** Your 10-20 note extends the result to every panel and probably to field measurements. The notes have one disc's repeatability and one pair of panels, so I left this out. Do you have evidence for it, or should the section stop at B versus C?
7. **Disc vs panel.** Is disc A1 a sample of the same kind as panels B and C? The draft treats them as comparable.
8. **Feeds.** Where are the two linked thoughts stored? If they add anything, the draft should be checked against them.

I can run a Review of this section once you've answered these.
