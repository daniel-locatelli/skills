# AI-prose tells in academic writing

Adapted from [blader/humanizer](https://github.com/blader/humanizer) at
revision `a32f244` (MIT License, Copyright (c) 2025 Siqi Chen; notice below),
rewritten for thesis prose. The patterns are ranked as there: the first five
justify a finding on one sighting; a pattern marked *weak alone* needs other
tells in the same passage.

These are **advisory** findings about the text, never claims about who wrote
it. The goal is a clear argument. Removing tells never replaces disclosure:
AI involvement is declared, whatever the prose looks like.

## Strong — one sighting is enough

1. **Not X but Y.** "It's not about the checker; it's about trust." The
   negative half rebuts a claim no one made. Keep a contrast only when the
   reader plausibly holds X, or both halves carry information.
   → "The checker matters because designers trust a result they can test."
2. **One-line closers.** "In short, the checker matters." A paragraph or
   section that ends by restating itself. End on the last substantive point.
   The operation is a cut, so the layer is editorial.
3. **Sayings that sound deep.** "At its core", "the real question is",
   "X is the language of Y". Replace with the specific claim.
4. **Staged run-up.** "The answer is simple:", "Here is the key point:".
   State the point.
5. **Arguing with no one.** "This is not to say…", "One might be tempted
   to…" with no source holding the view. In a thesis, an objection is worth
   stating only when someone holds it: cite them.

## Rhythm by rule

6. **Forced triads.** "seamless, robust and holistic". Three items because
   three sounds complete. Keep the items the claim needs.
7. **Repeated openings.** Consecutive sentences or paragraphs that start the
   same way. *Weak alone.*
8. **Dashes as the universal connector.** "crucial — it anchors the checker
   in reality — and…". Use a full stop, a comma or parentheses; the lint
   reports density.
9. **Stacked qualifiers.** "could potentially arguably suggest". One hedge,
   matched to the evidence (`argument.md`). Calibrated hedges are good
   academic practice, not a tell. *Weak alone.*

Not adapted: humanizer's passive-voice pattern. In an impersonal thesis the
passive is the norm; flag it only when it hides an actor the reader needs
("it was decided" — by whom?).

## Inflation and borrowed authority

10. **Stock words.** delve, tapestry, pivotal, crucial, seamless, showcase,
    underscore, testament, realm, intricate, meticulous, multifaceted,
    paramount, groundbreaking. The lint lists them; the style sheet can add
    more. *Weak alone.*
11. **Inflated significance.** "stands as a testament to", "plays a key
    role", "paves the way". Keep the fact, drop the significance — or source
    it.
12. **Shallow -ing phrases.** "…, highlighting the importance of testing."
    Keep the fact; keep the -ing clause only if the source supports it.
13. **Borrowed authority.** "Studies show", "experts agree", "it is widely
    known" with no citation. In a thesis this is an **error**: cite the
    studies or drop the claim.
14. **Vague connection.** "associated with", "linked to", "tied to". Name the
    relation: causes, correlates with, is part of.

## Formatting by rule

15. **Bold as decoration.** Bold inside prose to make a phrase look
    important (see `notebook-residue.md` for bold topic sentences).
16. **Decorative headings.** A heading per paragraph, or headings that
    restate the paragraph below them.

## Leftovers

17. **A heading repeated in the first sentence.** "## Calibration" followed
    by "This section describes the calibration." Start with the content.
18. **Writing about the document.** "The table below compares…", "this
    section is organised as follows" when the reader can see it. Thesis
    signposting is legitimate once per chapter ("This chapter argues…"); per
    paragraph it is residue.

## When not to act

- A real distinction is not a "not X but Y" tell.
- A defining list (requirements, parameters) is not a bullet problem.
- A date that names a campaign, an edition or an event stays.
- Technical terms that sound inflated but are the field's vocabulary
  ("robust" for a statistical method) stay.
- The author's own idiom, when consistent and clear, stays: it is the voice.

## Licence of the adapted source

MIT License

Copyright (c) 2025 Siqi Chen

Permission is hereby granted, free
of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify,
merge, publish, distribute, sublicense, and/or sell copies of the Software,
and to permit persons to whom the Software is furnished to do so, subject to
the following conditions: The above copyright notice and this permission
notice shall be included in all copies or substantial portions of the
Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
