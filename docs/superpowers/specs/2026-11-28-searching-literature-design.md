# Searching literature — design

Date: 2026-11-28
Skill: `skills/research/searching-literature`

## Purpose

Find papers, not check them. Given a topic or a seed paper, list candidate
works with enough metadata to decide what to read, mark which are already in
the user's Zotero, and hand every hit on to `citing-sources` before it is
cited.

Origin: a related-work search for a timber-plate DSL (2026-11-27) done with
web search and arXiv lookups showed three gaps:

- Search-engine summaries made claims the records did not support; every
  claim had to be rechecked against the record.
- No citation graph: web search cannot list what cites a seed paper or what
  it cites, so snowballing was impossible.
- No published version: search does not say whether an arXiv preprint later
  appeared in a journal or proceedings.

`citing-sources` is a different job with a different trigger (it gates a
citation *before it is written*); this skill *discovers* papers. They stay
separate skills.

## Audience

Public, in this repo, installed either as the whole Claude Code plugin or as
a single skill through `npx skills add`. So:

- Works alone: no import from another skill is required.
- Zotero is optional; most users of the skill will have one, many will not.
- No personal data in the skill, its tests or its evals (no item keys,
  collection names, addresses).
- Keys are per user, set in the user's own environment.

## Sources

Two, with different strengths:

| | OpenAlex | Semantic Scholar |
|---|---|---|
| Coverage | broad, incl. engineering and construction journals | strongest in CS/ML, thin on other venues |
| Citation graph | `referenced_works`, `filter=cites:`; recent preprint links lag | arXiv-to-arXiv links current |
| Published versions | merges preprint and version of record; `locations` lists both | `externalIds` maps arXiv ID to DOI; `venue` |
| Search | broad, noisy title matching | better relevance ranking for CS |

Merge policy, the same as zotero-meristema-graph
(`src/providers/relationshipPolicy.ts`): citers are the union of both
providers' lists and `cited_by` is the larger count; references come from one
complete list (Semantic Scholar first, then OpenAlex), topped up from the
other. Crossref references are left out until a gap shows they are needed.

## Interface

`scripts/lit.py`, Python 3.10+, stdlib only. JSON on stdout by default;
`--table` prints a markdown table instead.

    lit.py search "<query>" [--limit 25] [--from-year Y]
    lit.py refs <seed> [--limit 25]
    lit.py cites <seed> [--limit 25]
    lit.py snowball <seed> [--limit 25]
    lit.py published <arxiv-id>
    common: --no-zotero, --table

- A seed is a DOI, an arXiv ID, or a doi.org / arxiv.org URL.
- `refs` ranks by cited-by count; `cites` by cited-by count, then year
  (newest first). One hop; a second hop is the agent re-running on seeds the
  user picks.
- `snowball` is `refs` plus `cites` for one seed, two lists.
- `published` checks, in order: the arXiv record's DOI field, Semantic
  Scholar `externalIds.DOI` and `venue`, the non-arXiv locations of the
  OpenAlex work. None → `"published": null, "note": "preprint only"`.

Row fields: `title, first_author, year, venue, link, cited_by, sources`, and
`zotero` when the check ran. `link` is `https://doi.org/<doi>`, else
`https://arxiv.org/abs/<id>`, else the provider page. Every JSON result
carries the note that rows are pointers, not citations.

## Dedup

Two rows are one work when, in order: DOIs match (case-insensitive); arXiv
IDs match, with `10.48550/arXiv.<id>` DOIs treated as arXiv IDs; normalized
titles match (lowercase, punctuation and stopwords dropped). A merged row
keeps the DOI over the arXiv ID for `link`, the union of `sources`, and the
larger `cited_by`.

## Zotero check (optional)

`lit.py` looks for `using-zotero/scripts/zot.py` beside itself: the repo
layout (`../../zotero/using-zotero/scripts`) or a sibling installed skill
(`../../using-zotero/scripts`), resolved from the script's real path so
symlinked installs work. If found, per row: `find_doi(doi)`, then
`find_doi("10.48550/arXiv.<id>")`, then an everything-search for the arXiv
ID (items saved by URL or with the ID in Extra). Result: the item key or
`missing`.

- Never starts Zotero: the check runs with zot's auto-launch off and reports
  `unchecked (Zotero not running)`.
- `zot.py` absent or the first call fails → the `zotero` field is omitted and
  one warning says why. The run never fails over Zotero.
- `--no-zotero` skips it.

## Environment

Set by the user in their own environment. Never asked for in chat, never
printed, never set by the agent.

| Variable | Holds | Without it |
|---|---|---|
| `CITE_MAILTO` | contact address for the OpenAlex polite pool (shared with citing-sources) | public pool |
| `OPENALEX_API_KEY` | OpenAlex API key | OpenAlex's small keyless budget per IP |
| `SEMANTIC_SCHOLAR_API_KEY` | Semantic Scholar API key, sent as `x-api-key` | shared public rate; the script paces requests |

User-Agent: `searching-literature/1.0 (+https://github.com/daniel-locatelli/skills)`,
plus `mailto:` only when `CITE_MAILTO` is set.

## Errors

- One provider fails → continue with the other; the result lists
  `warnings`, e.g. `["semantic-scholar: HTTP 429"]`.
- Both fail, or the seed resolves nowhere → exit 1,
  `lookup failed: <reason>` on stderr (the citing-sources convention).
- HTTP 429 → one retry after `Retry-After`, capped at 10 s.

## SKILL.md

- Trigger: find related work, papers on a topic, what cites / is cited by a
  paper, snowballing, whether a preprint was published.
- The rule: a row is a pointer. Before citing one, look it up with
  `citing-sources`; without that skill, open the DOI or arXiv page and copy
  the fields from it. Never cite a claim from a search snippet; read the
  record or the abstract.
- Workflow: search or seed → table → user picks → optional second hop →
  optional `zot.py add`.
- Environment table above.

## Testing

- `tests/` with pytest: fixtures recorded from both APIs, a `net` router
  like citing-sources' conftest, `ZOTERO_AUTOLAUNCH=0` always.
- Units: seed parsing, dedup rules, merge policy, ranking, `published` order,
  one-provider failure, both failing, zot absent / unreachable, key header
  sent and never printed.
- `tests/test_live.py` behind `LIT_LIVE=1`.

## Evals

Cases from the 2026-11-27 search, records checked with cite.py on
2026-11-28:

- `cites 2408.08054` — Du et al. (2024), *Text2BIM*,
  https://arxiv.org/abs/2408.08054 — should list Nithyanantham et al. (2026),
  *BIM-Edit*, https://arxiv.org/abs/2606.20146.
- `search "LLM-designed libraries for agents"` — should find Orlanski et al.
  (2026), *Can Agents Design Libraries for Agents?*,
  https://arxiv.org/abs/2609.36730.
- `search "DSL vs Python for LLM code generation"` — should find
  Mazrouei (2025), *Anka*, https://arxiv.org/abs/2512.23214, and Joel et al.
  (2024), *A Survey on LLM-based Code Generation for Low-Resource and
  Domain-Specific Programming Languages*, https://arxiv.org/abs/2410.03981.
- `published`: one preprint with a known version of record and one without,
  both chosen and checked during implementation.
- Opt-in local Zotero check (`LIT_ZOTERO_LIVE=1`): the four papers above
  other than Text2BIM report present; it checks by identifier only and
  contains nothing from a particular library.

## Release

`.claude-plugin/plugin.json` skills list and version 1.14.0 (also in
`marketplace.json`), README Research section, `skills/research/README.md`,
CHANGELOG. Then the skills page on the website repo
(`github/daniel-locatelli/daniellocatelli`).

## Later, out of scope

- Crossref references as a third provider.
- Citation contexts and Semantic Scholar's influential-citation flag.
- Making the Meristema Zotero plugins public (to clarify with Daniel).
