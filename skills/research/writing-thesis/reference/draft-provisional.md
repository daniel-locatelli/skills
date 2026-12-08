# Drafting — provisional procedure

Not yet evaluated: the full Draft stage replaces this once its eval passes.
Use it whenever thesis prose has to be written or rewritten from notes.

## 1. The pile

The only sources are:
- the chapter's `## Infrastructure`;
- the thoughts its Feeds link to, one level deep, never further;
- anything else the author names in the request.

A Feeds link that cannot be read is a **named gap** ("could not read
`[[2026-10-20_panel-comparison]]`"). When two sources disagree, show both and
leave the choice to the author.

## 2. The claim

The section argues one claim. Take it from the author or from the chapter's
`summary`. If neither gives one, ask; offer at most three options labelled
*model proposal* and wait.

## 3. The draft

Write paragraph by paragraph, one point each, grounding every term before it
is used. Sort every claim into one of three kinds, and write it accordingly:

| Kind | Where it comes from | In the prose |
|---|---|---|
| `pile` | a note, a linked thought, or a citation in them | written normally, citing the work if the note does |
| `model inference` | your own step beyond the pile: a generalisation, a cause, a "therefore", a judgement of sufficiency or importance, a framing such as "this chapter argues…" | **not written as prose.** A visible `[model inference: …]` placeholder, in the paragraph where it would go |
| `unsupported` | nowhere | not written. Listed in the reply |

A detail the pile does not state (that every sample was treated the same way,
what a bare number measures) is a `model inference` too. Hedge as the pile does: one observation stays one observation. Citations:
only `[@zot:KEY]` keys found in the pile or by a lookup; otherwise a visible
`[cite needed: what]`.

## 4. Writing it down

- Each drafted paragraph gets `<!-- ai:draft YYYY-MM-DD -->` on its own line
  above it.
- Write into the file only when the author asked for that; otherwise give the
  draft in the reply.
- Never write below the separator.

## 5. The reply

After the draft, in this order:
1. **Claims** — a table: claim | kind | source.
2. **Your decisions** — every `[model inference: …]` and every gap, one
   question each.
3. An offer to Review the drafted section.
