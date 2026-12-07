# Argument checks

Load for Review levels 1–3. The argument comes before the prose: a fluent
paragraph that makes no claim, or two, is still broken.

## The hierarchy

1. **Thesis claim and research questions** — from the style sheet's
   `thesis_claim:` file.
2. **Chapter claim** — the chapter's `claim_field:` (default `summary`).
3. **Section claim** — what the section must establish for the chapter.
4. **Paragraph claim** — one per paragraph.
5. **Evidence** — citations, data, figures, earlier sections.

Each level must serve the one above. When a level is missing or two levels
contradict each other, report it and stop at that level: the skill never
supplies a thesis or chapter claim.

## Chapter

- State the chapter's claim in one sentence from its text. Does it match the
  `summary:`? If not, which one is out of date — ask, do not choose.
- Does each section move that claim forward? A section that would survive
  being cut is a candidate for cutting or moving.
- Is the chapter's order the order the reader needs: each step resting only
  on what came before?

## Section

- **Synthesis, not a list.** A related-work section that gives one source per
  sentence or bullet ("A does X. B does Y. C does Z.") reports reading; it
  does not argue. Synthesis groups sources by what they establish and where
  they stop: "A and B establish X under condition P [@zot:A; @zot:B]; neither
  tests Q, which is the gap this chapter addresses." The synthesis sentence is
  a new claim, so it is an **intellectual** proposal for the author.
- **Redundancy.** The same point made twice, or a sentence that announces
  what the next one says.
- **Missing steps.** A conclusion that needs a premise the section never
  states ("therefore" with nothing before it).

## Paragraph

- **One claim.** The first sentence states it; the rest support, qualify or
  illustrate it. A paragraph that changes subject halfway holds two claims.
- **Grounding.** Every technical term is defined or explained before a
  sentence leans on it. The reader is the examiner: expert in the field, not
  in this thesis's vocabulary.
- **Hedging matches the evidence.**
  - Overclaiming: "proves", "always", "all structures", "will transform"
    from a limited study → narrow to what was shown.
  - Underclaiming: stacked qualifiers on a result the data support ("may
    possibly suggest") → state it.
  - Causation from correlation: "A rises with B, so B causes A" → error.
- **Sourced.** Every factual claim that is not common knowledge in the field,
  and not shown in this thesis, carries a citation or a pointer to the section
  that shows it.

## Meaning checklist

When an operation rewords a claim, compare before and after on: negation;
hedging and certainty; causation versus correlation; experimental conditions;
scope and generalisability; attribution (who claimed or did what);
quantities and units; which claim each citation supports. Any change on this
list is an intellectual change, whatever the operation was called.

## Evidence

A citation's key confirms which work is meant, not that the work supports the
sentence. When the support is not visible — no abstract, annotation or note
says so — report "support not verified" rather than assuming it.
