---
summary: "how existing checkers for generated building models fall short of fabrication"
---

# 02. Related work

## Checkers for generated building models (2026-10-04)

A search on 2026-10-04 for checkers that score generated models. Read from abstracts.

**Rule checkers verify syntax, not buildability.** Rule-based checkers test exported models against clash and naming rules [@zot:QK3M8T2A]. Moreau's reading: none of them knows about joints.

- one benchmark grades edits against reference models [@zot:R7PL2X9C]
- another infers the intended constraints from the prompt (`H4N6W1ZB`)
- a third couples a finite-element solver to a repair loop ([Lee et al., arXiv 2601.01234](https://arxiv.org/abs/2601.01234))

These systems are not just checkers but complete design partners. TODO: check whether the third one reports its cost.

## Infrastructure

### Feeds

- notes
