# Searching literature — design

Date: 2026-11-28 (revision 2, after two blind reviews)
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

Governing rule for every field the script reports: **an attempt that failed
to establish a fact is never reported as the opposite fact.** No published
version found is not "unpublished"; no Zotero match is not "absent"; a cut
list is not the whole graph.

## Audience

Public, in this repo, installed either as the whole Claude Code plugin or as
a single skill through `npx skills add`. So:

- Works alone: no import from another skill is required.
- Zotero is optional; many users will not have it.
- No personal data in the skill, its tests or its evals (no item keys,
  collection names, addresses).
- Keys are per user, set in the user's own environment.

## Sources

Two, with different strengths. Facts checked against the providers' docs and
zotero-meristema-graph on 2026-11-28.

| | OpenAlex | Semantic Scholar (S2) |
|---|---|---|
| Coverage | broad, incl. engineering and construction journals | strongest in CS/ML, thin on other venues |
| Citation lists | `filter=cites:<id>`, sortable `cited_by_count:desc`, `per_page` ≤ 100 | `/paper/{id}/citations` and `/references`, arrival order only, page ≤ 1000 |
| Preprint vs version of record | merged into one work; each location has `version` and `source.type` (`journal`, `repository`, `conference`, ...); a conference version and a journal version stay separate works | `externalIds` (DOI, ArXiv), `publicationTypes`, `venue` |
| Lookup by arXiv ID | only as `doi:10.48550/arXiv.<id>` | `ARXIV:<id>` |
| Search | `search=` over title, abstract, fulltext, keywords | relevance ranker, `/paper/search` |
| Without a key | $0.10/day per IP (about 100 searches or 1000 list calls), 10 req/s | shared public pool, throttled under load (Meristema measured 11 of 15 refused) |
| With a key | $1/day, 30 req/s; `Authorization: Bearer <key>` | 1 req/s; header `x-api-key` |

Crossref references are left out until a gap shows they are needed.

## Interface

`scripts/lit.py`, Python 3.10+, stdlib only. JSON on stdout by default;
`--table` prints a markdown table plus the provider status and warnings
lines.

    lit.py search "<query>" [--limit 25] [--from-year Y]
    lit.py refs <seed> [--limit 25] [--from-year Y]
    lit.py cites <seed> [--limit 25] [--from-year Y] [--sort cited|recent]
    lit.py snowball <seed> [--limit 25] [--from-year Y]
    lit.py published <seed>
    common: --no-zotero, --table

One hop per call; a second hop is the agent re-running on seeds the user
picks.

### Seeds

Accepted forms, normalized before any request:

- DOI: bare, `doi:` prefix, or `https://doi.org/` / `dx.doi.org` URL;
  lowercased for comparison.
- arXiv: new-style `2408.08054` and legacy `hep-th/9901001`, with any `vN`
  suffix stripped; `arxiv.org/abs/...` and `arxiv.org/pdf/....pdf` URLs;
  `10.48550/arXiv.<id>` DOIs are treated as arXiv IDs.
- Anything else → exit 2, `unsupported seed: <input>`.

The seed is resolved at each provider (OpenAlex `works/doi:...`, S2
`DOI:`/`ARXIV:`). It counts as resolved if either provider finds it.

### Pipeline

Every command runs the same stages, in order:

1. **Fetch bounded candidate sets.** `search`: 50 from each provider.
   `cites`: OpenAlex one page of 100 sorted most cited first; S2 one page of
   1000. `refs`: OpenAlex the seed's `referenced_works` hydrated in batches of
   100; S2 one page of 1000.
2. **Normalize** each record to the canonical work below.
3. **Deduplicate** (rules below). Inputs are sorted by provider, then
   provider ID before merging, so output never depends on response order.
4. **Filter** by `--from-year` (client side; S2 lists cannot filter).
5. **Rank.**
   - `search`: reciprocal rank fusion over the two providers' rankings,
     `score = Σ 1/(60 + rank)`; ties by `cited_by` desc, then title.
   - `refs`, `cites --sort cited` (default): `cited_by` desc, then year desc,
     then title.
   - `cites --sort recent`: year desc, then `cited_by` desc, then title.
6. **Cut** to `--limit`.
7. **Zotero check** on the rows that remain.
8. **Render.**

`truncated` is true when a provider's reported total exceeds what was
fetched, or when the cut dropped rows.

### `published`

Resolves the seed's arXiv ID, then looks for a version of record. Evidence
that counts, checked in this order:

1. OpenAlex: a location of the merged work whose `source.type` is `journal`
   or `conference`, or whose `version` is `publishedVersion`, with a DOI
   outside `10.48550`.
2. S2: `externalIds.DOI` outside `10.48550` and `publicationTypes`
   containing `JournalArticle` or `Conference`.
3. The arXiv record's `<arxiv:doi>` (set by the authors) when OpenAlex
   resolves that DOI to a `journal` or `conference` source.

A DOI alone is not evidence: Zenodo, SSRN, Research Square and other
repository DOIs exist for preprints.

States:

- `published`: at least one item of evidence; all items are listed.
- `not_found`: every provider answered and none gave evidence. Wording:
  "no version of record found", never "unpublished".
- `unknown`: no evidence, and at least one provider failed or was refused.

## Canonical work and dedup

Each row keeps every identifier it was seen with:

    {"title", "first_author", "year", "venue",
     "ids": {"doi", "arxiv", "openalex", "s2"},
     "link", "cited_by", "citation_counts": {"openalex", "semantic_scholar"},
     "sources"}

- `first_author`: the display name as the provider gives it, `null` when the
  record has no authors. No "et al.".
- `cited_by`: the larger of the provider counts, used for ranking only; the
  per-provider counts stay in `citation_counts`. A count a provider did not
  report is `null`, never `0`.
- `link`: `https://doi.org/<doi>` when a non-arXiv DOI is known, else
  `https://arxiv.org/abs/<id>`, else the provider page. The arXiv ID stays in
  `ids` either way.

Two records are the same work when, in order:

1. They share a DOI (case-insensitive) or an arXiv ID.
2. OpenAlex lists both identifiers on locations of one work (its
   preprint–version-of-record merge).
3. Title fallback, only if all hold: each normalized title has at least four
   content words and they are equal; same first-author family name; years
   within one; no conflicting identifiers.

Identifiers conflict when the two records carry different non-arXiv DOIs or
different arXiv IDs. Conflicting records never merge, by any rule. Merging is
by groups: a record joins a group only if it conflicts with no member, so a
chain of plausible pairs cannot build an inconsistent group.

Metadata of a merged row: the OpenAlex value for title, year, venue and
authors when present, else S2. Missing stays missing.

## Zotero check (optional)

`lit.py` looks for `using-zotero/scripts/zot.py` beside itself: the repo
layout (`../../zotero/using-zotero/scripts`) or a sibling installed skill
(`../../using-zotero/scripts`), resolved from the script's real path so
symlinked installs work. It imports the module in process and uses
`load_config`, `find_doi` and `get_json` only.

Per row: `find_doi(doi)`, then `find_doi("10.48550/arXiv.<id>")`, then an
everything-search for the arXiv ID, keeping hits whose URL, Extra or DOI
field carries that ID.

| State | Meaning |
|---|---|
| `present` + `key` | an identifier match |
| `not_found` | Zotero answered, no identifier match. Not proof of absence: an item without identifiers is not found. |
| `unavailable` + reason | zot.py missing, incompatible (a required function absent), or Zotero not reachable |
| `skipped` | `--no-zotero` |

- Never starts Zotero: auto-launch is switched off for these calls.
- If a call fails partway through, that row and every later row are
  `unavailable`; the run goes on.
- No fuzzy title matching in this version.

## Output contract

    {
      "schema_version": 1,
      "command": "cites",
      "query": null,
      "seed": {"input": "2408.08054", "ids": {...}, "resolved_by": ["openalex", "semantic_scholar"]},
      "providers": {
        "openalex": {"status": "ok", "fetched": 100, "reported_total": 312},
        "semantic_scholar": {"status": "refused", "reason": "HTTP 429"}
      },
      "results": [ <canonical work + "zotero": {"status": ...}> ],
      "partial": true,
      "truncated": true,
      "warnings": ["semantic_scholar: HTTP 429"],
      "note": "Discovery results, not verified citations. Look each up with citing-sources before citing it."
    }

- Provider `status`: `ok`, `failed`, `refused` (429 not retried), or
  `skipped` (not asked, because the command did not need it).
- `partial`: some provider did not answer `ok`.
- `snowball`: `results` is replaced by `references` and `citations`, each a
  list, with `truncated` per list.
- `published`: `results` is replaced by `status` (`published`, `not_found`,
  `unknown`) and `evidence`, a list of
  `{"provider", "doi", "venue", "source_type", "version", "year"}`.
- An empty `results` with every provider `ok` is a successful answer: the
  seed resolved and no links are indexed.

Table mode: `|` escaped, line breaks in fields collapsed to spaces, missing
fields shown as `—`, then the provider status line and every warning.

## Exit codes

- 0: a result, including an empty or partial one.
- 1: `lookup failed: <reason>` on stderr: the seed resolved nowhere, or no
  provider answered.
- 2: bad input (unsupported seed, bad flag).

## Network

- Timeout 20 s per request; 120 s for the whole run. Past the budget,
  remaining requests are not sent and their provider is `failed` with
  reason `time budget`.
- HTTP 429: one retry when `Retry-After` is a number of seconds ≤ 10;
  otherwise (longer, HTTP-date, missing) no retry and the provider is
  `refused`. No retry ever overshoots the time budget.
- 5xx and network errors: one retry after 2 s, then `failed`.
- 401/403: `failed`, reason `key rejected` when a key was sent.
- 404 on a seed lookup: that provider did not resolve the seed.
- Malformed JSON: `failed`, reason `unexpected response`.
- Without `SEMANTIC_SCHOLAR_API_KEY`, S2 requests are spaced 1 s apart; with
  it, also 1 s (the key's rate).

## Environment

Set by the user in their own environment. Never asked for in chat, never
printed, never set by the agent.

| Variable | Holds | Without it |
|---|---|---|
| `OPENALEX_API_KEY` | OpenAlex API key, free at openalex.org | $0.10/day per IP |
| `SEMANTIC_SCHOLAR_API_KEY` | Semantic Scholar API key, on request at semanticscholar.org/product/api | shared public pool, often refused |

No contact address is sent: OpenAlex no longer documents a `mailto` pool and
the skill does not call Crossref. User-Agent:
`searching-literature/1.0 (+https://github.com/daniel-locatelli/skills)`.

Keys travel only in headers (`Authorization: Bearer` to api.openalex.org,
`x-api-key` to api.semanticscholar.org), never in URLs, so error messages,
warnings and recorded fixtures cannot carry them. A test asserts that no
output and no fixture contains a key value.

## SKILL.md

- Trigger: find related work, papers on a topic, what cites / is cited by a
  paper, snowballing, whether a preprint was published.
- Three levels, kept apart:
  1. Discovery (this skill): a possibly relevant work exists.
  2. Bibliographic verification (`citing-sources`, or without it the DOI or
     arXiv page): authors, title, venue, year, identifiers.
  3. Claim verification: the work supports the statement. Read the paper;
     an abstract is not enough for methods, numbers or limitations, and a
     search snippet is never enough.
- Workflow: search or seed → table → user picks → optional second hop →
  optional `zot.py add`.
- How to read the states: `not_found` and `unknown` in `published` and
  `zotero`, `partial` and `truncated`.
- Environment table above.

## Testing

`tests/` with pytest, fixtures recorded from both APIs with keys absent, a
`net` router like citing-sources' conftest, `ZOTERO_AUTOLAUNCH=0` always.

Deterministic cases:

| Case | Expected |
|---|---|
| Seed forms (DOI URL, `doi:`, arXiv `v2`, `.pdf` URL, legacy ID, `10.48550` DOI) | same normalized seed |
| Unsupported seed | exit 2 |
| Same title, different DOIs | two rows |
| Same title, different first authors | two rows |
| Short generic title ("Editorial") without IDs | two rows |
| Chain A~B, B~C, A conflicts with C | no group with A and C |
| Provider responses in swapped order | identical output |
| OpenAlex merged work with arXiv and journal DOI | one row, both IDs kept |
| `published` with journal location | `published`, evidence listed |
| `published` with only a Zenodo DOI | `not_found` |
| `published` with one provider refused, no evidence | `unknown` |
| Missing author, year or count | valid row, `null`, count not `0` |
| Provider returns zero results | `ok`, empty list, exit 0 |
| One provider 429 with `Retry-After: 60` | `refused`, no sleep, partial result |
| Both providers fail | exit 1 |
| Seed resolved, no references indexed | empty list, exit 0 |
| Cut below provider total | `truncated: true` |
| Zotero fails on row 3 | rows 3+ `unavailable` |
| zot.py absent / lacks `find_doi` | `unavailable`, discovery continues |
| Key set | header sent, key absent from URLs, output and fixtures |
| `|` and newline in a title | valid table |
| RRF: a work ranked by both providers beats one ranked by one at the same rank | holds |

`tests/test_live.py` behind `LIT_LIVE=1`: one call per command against the
real APIs, asserting only the schema and statuses, not specific results.

## Evals

Run by hand, not release gates: rankings and graphs change.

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

Added during implementation, each record checked with cite.py before it is
written down:

- One timber or structural-engineering case (search and seed), where S2 is
  thin and OpenAlex should carry the result.
- One case outside engineering and CS.
- `published`: one preprint with a version of record, one without.

Zotero, opt-in (`LIT_ZOTERO_LIVE=1`): the user passes identifiers they know
are in their library in `LIT_ZOTERO_IDS`, plus one made-up DOI; the test
expects `present` for theirs and `not_found` for the made-up one. Nothing
about any library is stored in the repo.

## Release

`.claude-plugin/plugin.json` skills list and version 1.14.0 (also in
`marketplace.json`), README Research section, `skills/research/README.md`,
CHANGELOG. Then the skills page on the website repo
(`github/daniel-locatelli/daniellocatelli`).

## Out of scope

- A third provider (Crossref references, OpenCitations).
- Citation contexts and S2's influential-citation flag.
- Fuzzy Zotero matching; automatic Zotero import.
- Automatic multi-hop, embeddings, LLM reranking, full text, a database.
- Making the Meristema Zotero plugins public (to clarify with Daniel).
