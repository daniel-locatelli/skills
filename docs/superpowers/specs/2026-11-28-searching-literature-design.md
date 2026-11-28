# Searching literature — design

Date: 2026-11-28 (revision 3, after two rounds of blind review)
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

The skill finds candidate literature. It does not promise exhaustive
coverage: every list is drawn from a bounded set of what the providers
return.

## Audience

Public, in this repo, installed either as the whole Claude Code plugin or as
a single skill through `npx skills add`. So:

- Works alone: no import from another skill is required.
- Zotero is optional; many users will not have it.
- No personal data in the skill, its tests or its evals (no item keys,
  collection names, addresses).
- Keys are per user, set in the user's own environment.

## Sources

Two literature providers, with different strengths, and the arXiv API for
one step of `published`. Facts checked against the providers' docs and
zotero-meristema-graph on 2026-11-28.

| | OpenAlex | Semantic Scholar |
|---|---|---|
| Coverage | broad, incl. engineering and construction journals | strongest in CS/ML, thin on other venues |
| Citation lists | `filter=cites:<id>`, sortable (`cited_by_count:desc`, `publication_date:desc`), filterable by year, `per_page` ≤ 100 | `/paper/{id}/citations` and `/references`, arrival order only, no year filter, page ≤ 1000 |
| Preprint vs version of record | merged into one work; each location has `version` and `source.type` (`journal`, `repository`, `conference`, ...); a conference version and a journal version stay separate works | `externalIds` (DOI, ArXiv), `publicationTypes`, `venue` |
| Lookup by arXiv ID | only as `doi:10.48550/arXiv.<id>` | `ARXIV:<id>` |
| Search | `search=` over title, abstract, fulltext, keywords | relevance ranker, `/paper/search` |
| Authors | display name only | display name only |
| Without a key | $0.10/day per IP (about 100 searches or 1000 list calls), 10 req/s | shared public pool, throttled under load (Meristema measured 11 of 15 requests refused) |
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
    lit.py published <arxiv-seed>
    common: --no-zotero, --table

One hop per call; a second hop is the agent re-running on seeds the user
picks.

### Seeds

Accepted forms, normalized before any request:

- DOI: bare, `doi:` prefix, or `https://doi.org/` / `dx.doi.org` URL;
  lowercased for comparison.
- arXiv: new-style `2408.08054` and legacy `hep-th/9901001`, with any `vN`
  suffix stripped; `arxiv.org/abs/...` and `arxiv.org/pdf/...(.pdf)` URLs;
  `10.48550/arXiv.<id>` DOIs are treated as arXiv IDs.
- Anything else → exit 2, `unsupported seed: <input>`.
- `published` takes only an arXiv seed (an arXiv ID, URL or `10.48550` DOI).
  A journal DOI → exit 2, `published takes an arXiv ID; <input> is a DOI`.

Every seed and query is percent-encoded where it enters a URL; a legacy
arXiv ID's `/` is encoded in path segments.

The seed is resolved at each provider (OpenAlex `works/doi:...`, Semantic
Scholar `DOI:` / `ARXIV:`).

### Pipeline

Every list command runs the same stages, in order:

1. **Fetch bounded candidate sets**, recording each record's rank in its
   provider's response before anything is sorted.
   - `search`: 50 from each provider. With `--from-year`, both providers
     filter on the server (OpenAlex `publication_year:>Y-1`, Semantic
     Scholar `year=Y-`).
   - `cites`: OpenAlex one page of 100, sorted to match `--sort`
     (`cited_by_count:desc` or `publication_date:desc`) and filtered by
     year on the server; Semantic Scholar one page of 1000 in arrival order.
   - `refs`: OpenAlex the seed's `referenced_works`, hydrated in batches of
     100 up to 300 works; Semantic Scholar one page of 1000.
2. **Normalize** each record to the canonical work below.
3. **Deduplicate** (rules below).
4. **Filter** by `--from-year` on the client as well (Semantic Scholar lists
   cannot filter). A work with no year fails an explicit `--from-year`.
5. **Rank.** Unknown counts and years sort last. The last tiebreaker is
   always the canonical key (see Canonical work).
   - `search`: reciprocal rank fusion, `score = Σ 1/(60 + rank)`, one term
     per provider using the work's best rank in that provider's response;
     then `cited_by` desc, title, canonical key.
   - `refs`, `cites --sort cited` (default): `cited_by` desc, year desc,
     title, canonical key.
   - `cites --sort recent`: year desc, `cited_by` desc, title, canonical
     key.
6. **Cut** to `--limit`.
7. **Zotero check** on the rows that remain.
8. **Render.**

Sorting and filtering act on the fetched candidate set. Where a provider
cannot sort or filter on the server (Semantic Scholar lists), a highly
ranked work outside its first page is missed; `incomplete` says when that
can have happened.

### `published`

Answers one question: does a version of record of this arXiv preprint
exist, according to the records?

Sources asked: the arXiv API (the authors' `<arxiv:doi>` field), OpenAlex
(`works/doi:10.48550/arXiv.<id>`), Semantic Scholar (`ARXIV:<id>`).

**Candidates.** Each source can name a candidate DOI outside `10.48550`:

- arXiv: the `<arxiv:doi>` field.
- OpenAlex: a location of the merged work that has its own DOI and whose
  own `source.type` is `journal` or `conference` and whose own `version` is
  not `submittedVersion` or `acceptedVersion`. DOI, source type and version
  must come from the same location.
- Semantic Scholar: `externalIds.DOI` when `publicationTypes` contains
  `JournalArticle` or `Conference`.

**Confirmation.** A candidate becomes evidence only when OpenAlex resolves
that DOI (`works/doi:<candidate>`) to a work whose primary location has
`source.type` `journal` or `conference`. An OpenAlex location candidate is
confirmed by the same check. A DOI on its own is never evidence: Zenodo,
SSRN, Research Square and other repositories mint DOIs for preprints.

**States:**

- `published`: at least one confirmed candidate. All confirmed ones are
  listed; when they are different DOIs (e.g. a conference paper and a later
  journal paper), all are kept and a warning says so.
- `not_found`: all three sources answered, none named a candidate, or every
  candidate was checked and failed confirmation. Wording: "no version of
  record found", never "unpublished".
- `unknown`: no confirmed candidate, and at least one source failed, was
  refused, or a candidate could not be checked. Unconfirmed candidates are
  listed with the reason.

The result reports what the providers record. It does not establish peer
review.

If arXiv does not know the ID and neither provider resolves it → exit 1.

## Canonical work and dedup

Every key is always present; unknown values are `null` or an empty list.

    {"title", "first_author", "year", "venue",
     "ids": {"dois": [], "arxiv": null, "openalex": [], "semantic_scholar": []},
     "link", "cited_by",
     "citation_counts": {"openalex": null, "semantic_scholar": null},
     "sources": [], "zotero": {"status": ...}}

- `ids.dois`: non-arXiv DOIs, lowercased. An arXiv DOI is never kept as a
  DOI; it becomes `ids.arxiv`.
- `ids.arxiv`: one ID or `null`.
- `ids.openalex`, `ids.semantic_scholar`: every provider record ID that was
  merged in.
- Canonical key: `doi:<first of sorted dois>`, else `arxiv:<id>`, else
  `openalex:<first>`, else `semantic_scholar:<first>`.
- `first_author`: the display name as the provider gives it, or `null`. No
  "et al.".
- `cited_by`: the larger of the provider counts, used for ranking only; the
  per-provider counts stay in `citation_counts`. A count a provider did not
  report is `null`, never `0`.
- `link`: `https://doi.org/<first of sorted dois>`, else
  `https://arxiv.org/abs/<id>`, else the provider page.
- `sources`: the providers that returned this work *for this operation*
  (in this search, or as citing / cited by the seed). Metadata only ever
  comes from those same records.

Merged-row metadata: the OpenAlex value for title, year, venue and authors
when present, else Semantic Scholar. Missing stays missing.

**Conflicts.** Two records conflict when they carry different arXiv IDs, or
when each carries a non-arXiv DOI and no DOI is shared. Conflicting records
never merge, by any rule.

**Passes.** Records are first sorted by (provider, provider ID). Then three
passes run over all records, each finishing before the next starts:

1. Shared identifier: a DOI, the arXiv ID, an OpenAlex ID or a Semantic
   Scholar ID.
2. OpenAlex merge: one OpenAlex work lists both records' identifiers on its
   locations.
3. Title fallback, only if all hold: both records have a first author and a
   year; normalized titles are equal and have at least four content words;
   the family names match; years within one; no conflict.

Merging is by groups: a record joins a group only if it conflicts with no
member, so a chain of plausible pairs cannot build an inconsistent group.

**Normalization** (title fallback):

- Title: Unicode NFKD, combining marks dropped, casefolded, every
  non-alphanumeric run replaced by one space. Content words: tokens of three
  or more characters not in the stopword list in `lit.py` (the citing-sources
  list: using, with, from, based, towards, toward, their, this, that, into,
  for, and, the).
- Family name: neither provider gives a structured family name, so the
  display name is normalized like a title and split into tokens. Names
  match when the last token of either name is a token of the other (this
  holds across "Given Family" and "Family Given" orders). Anything else
  (initials only, an institution) does not match, and the title fallback
  does not merge.

False negatives (a duplicate row) are preferred to false merges.

## Zotero check (optional)

`lit.py` looks for `using-zotero/scripts/zot.py` beside itself: the repo
layout (`../../zotero/using-zotero/scripts`) or a sibling installed skill
(`../../using-zotero/scripts`), resolved from the script's real path so
symlinked installs work. It imports the module in process and uses
`load_config`, `find_doi` and `get_json` only.

Per row: `find_doi(doi)` for each DOI, then
`find_doi("10.48550/arXiv.<id>")`, then an everything-search for the arXiv
ID. A search hit counts only when its URL matches
`arxiv.org/(abs|pdf)/<id>(vN)?` or its Extra or DOI field holds
`arXiv:<id>` or `10.48550/arXiv.<id>` as a whole token, never as a
substring.

| State | Meaning |
|---|---|
| `present` + `key` | an identifier match |
| `not_found` | Zotero answered, no identifier match. Not proof of absence: an item without identifiers is not found. |
| `unavailable` + reason | zot.py missing, incompatible (a required function absent), or Zotero not reachable |
| `skipped` | `--no-zotero` |

- Never starts Zotero: auto-launch is switched off for these calls.
- If a call fails partway through, that row and every later row are
  `unavailable`; the run goes on.
- Zotero calls are local and do not count against the network time budget.
- No fuzzy title matching in this version.

## Output contract

List commands (`search`, `refs`, `cites`):

    {
      "schema_version": 1,
      "command": "cites",
      "query": null,
      "seed": {"input": "2408.08054", "ids": {...}, "resolved_by": ["openalex", "semantic_scholar"]},
      "providers": {
        "openalex": {"status": "ok", "fetched": 100, "reported_total": 312, "more": true},
        "semantic_scholar": {"status": "refused", "fetched": 0, "reported_total": null, "more": null, "reason": "HTTP 429"}
      },
      "results": [ <canonical work> ],
      "partial": true,
      "incomplete": {"value": true, "reasons": ["openalex: 312 reported, 100 fetched", "semantic_scholar: refused"]},
      "cut": {"value": true, "kept": 25, "before_cut": 97},
      "warnings": ["semantic_scholar: HTTP 429"],
      "note": "Discovery results, not verified citations. Look each up with citing-sources before citing it."
    }

- `query` is `null` for seed commands; `seed` is `null` for `search`.
- Provider `status`, for the requested operation:
  - `ok`: it completed;
  - `not_found`: the provider answered but does not know the seed;
  - `partial`: some records came back, then a failure;
  - `failed`: no usable records, an error;
  - `refused`: HTTP 429, not retried;
  - `skipped`: deliberately not asked.
- `partial` (top level): an attempted provider ended `partial`, `failed` or
  `refused`. `skipped` and `not_found` do not count: the provider answered,
  or was not needed.
- `incomplete`: retrieval did not collect everything the providers hold.
  Reasons: a reported total above what was fetched; a further page exists
  (`more`); the time budget stopped requests; OpenAlex reference IDs left
  unhydrated (past 300, or the hydration call failed); a provider not `ok`.
  `incomplete: false` means only that every fetched list was consumed, not
  that the graph is complete.
- `cut`: the deliberate `--limit` cut, kept apart from `incomplete`.
- An empty `results` is a successful answer only when at least one provider
  that resolved the seed returned its list `ok`. If the seed resolved but no
  provider returned its list → exit 1 (`lookup failed: no provider returned
  the citations`).

`snowball`: `results`, `providers`, `partial`, `incomplete` and `cut` move
into two branches, `references` and `citations`, each with its own copy:

    {"schema_version": 1, "command": "snowball", "query": null, "seed": {...},
     "references": {"providers": {...}, "results": [...], "partial": ..., "incomplete": {...}, "cut": {...}},
     "citations":  {"providers": {...}, "results": [...], "partial": ..., "incomplete": {...}, "cut": {...}},
     "warnings": [...], "note": "..."}

A branch where no provider returned its list has `"status": "failed"` and no
results. Exit 0 if the other branch has a result; exit 1 if neither does.

`published`:

    {"schema_version": 1, "command": "published", "seed": {...},
     "sources": {"arxiv": {...}, "openalex": {...}, "semantic_scholar": {...}},
     "status": "published | not_found | unknown",
     "evidence": [{"doi", "venue", "year", "source_type", "version", "named_by": ["arxiv", "openalex", ...]}],
     "unconfirmed": [{"doi", "named_by", "reason"}],
     "warnings": [...], "note": "Reported by the records; not a statement about peer review."}

`sources` uses the same status values as `providers`.

Table mode: `|` escaped, line breaks in fields collapsed to spaces, missing
fields shown as `—`, then the provider status line, the `incomplete` and
`cut` lines, and every warning.

## Exit codes

- 0: a result, including an empty or partial one (see the empty-list rule).
- 1: `lookup failed: <reason>` on stderr: the seed resolved nowhere, or no
  provider returned the requested list.
- 2: bad input (unsupported seed, non-arXiv seed for `published`, bad flag).

## Network

- Deadline on a monotonic clock: 120 s for the whole run, best effort. Each
  request's timeout is the smaller of 20 s and the time left; pacing and
  retry waits count against it. No request starts with under 1 s left. A
  socket timeout bounds each wait on the network, not a whole slow
  transfer, so the deadline can overrun slightly; SKILL.md says so.
- Past the deadline, remaining requests are not sent; their provider ends
  `partial` or `failed` with reason `time budget`.
- HTTP 429: one retry when `Retry-After` is a number of seconds ≤ 10 and fits
  in the time left; otherwise (longer, HTTP-date, missing) no retry and the
  provider is `refused`.
- 5xx and network errors: one retry after 2 s, then `failed`.
- 401/403: `failed`, reason `key rejected` when a key was sent.
- 404 on a seed lookup: that provider is `not_found` for the seed.
- Malformed JSON or XML: `failed`, reason `unexpected response`.
- Semantic Scholar requests are spaced 1 s apart, with or without a key (the
  key's rate is 1 request per second).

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

**Credentials:**

- Keys travel only in headers (`Authorization: Bearer` to api.openalex.org,
  `x-api-key` to api.semanticscholar.org), never in URLs.
- Headers are added as unredirected headers, so urllib does not forward
  them when a redirect leaves the provider's host.
- Error messages are built from the HTTP status, the host and a fixed
  reason only; never from a request object, a header or a response body.
- Fixtures are recorded with no key set and hold response bodies only.
- A test sets a known key and asserts it appears in no stdout, stderr,
  warning or fixture, and that a cross-host redirect drops it.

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
- How to read the results: `published` `not_found` vs `unknown`; Zotero
  `not_found` vs `unavailable`; `partial`, `incomplete` and `cut`; lists are
  candidates from bounded fetches, not the whole graph.
- Environment table above.

## Testing

`tests/` with pytest, fixtures recorded from both APIs and arXiv with keys
absent, a `net` router like citing-sources' conftest, `ZOTERO_AUTOLAUNCH=0`
always.

Deterministic cases:

| Case | Expected |
|---|---|
| Seed forms (DOI URL, `doi:`, arXiv `v2`, `.pdf` URL, legacy ID, `10.48550` DOI) | same normalized seed |
| Legacy arXiv ID in a URL path | `/` percent-encoded |
| Unsupported seed | exit 2 |
| `published` with a journal DOI | exit 2 |
| Same title, different DOIs | two rows |
| Same title, different first authors | two rows |
| Short generic title ("Editorial") without IDs | two rows |
| Title match, one record without author or year | two rows |
| "Family Given" vs "Given Family" display names, same work | one row |
| Chain A~B, B~C, A conflicts with C | no group with A and C |
| B matches A by title and C by DOI | B joins C (identifier pass first) |
| Provider responses in swapped order | identical output |
| OpenAlex merged work with arXiv and journal DOI | one row, both IDs kept |
| `published`, OpenAlex journal location with `publishedVersion` and its own DOI, confirmed | `published` |
| `published`, journal location whose version is `acceptedVersion` | not evidence |
| `published`, `publishedVersion` on a repository location | not evidence |
| `published`, only a Zenodo DOI | `not_found` |
| `published`, Semantic Scholar candidate that OpenAlex resolves to a repository | `not_found`, candidate listed |
| `published`, two confirmed different DOIs | `published`, both, warning |
| `published`, arXiv API fails, no evidence | `unknown` |
| `published`, candidate whose confirmation call fails | `unknown`, candidate unconfirmed |
| Missing author, year or count | valid row, `null`, count not `0` |
| Missing year with `--from-year` | filtered out |
| Provider returns zero results, `ok` | empty list, exit 0 |
| Provider `not_found` for the seed, other `ok` | `partial: false` |
| Provider `skipped` | `partial: false` |
| Seed resolved, every list fetch fails | exit 1, not an empty list |
| Snowball: references `ok`, citations refused everywhere | citations branch `failed`, exit 0 |
| One provider 429 with `Retry-After: 60` | `refused`, no sleep, partial |
| Both providers fail | exit 1 |
| Semantic Scholar `next` offset present, no total | `incomplete`, reason `more` |
| 450 OpenAlex reference IDs | 300 hydrated, `incomplete`, reason unhydrated |
| Cut below candidates | `cut.value: true`, separate from `incomplete` |
| Equal score, count, year and title | ordered by canonical key |
| RRF: a work ranked by both providers beats one ranked by one at the same rank | holds |
| Zotero fails on row 3 | rows 3+ `unavailable` |
| Zotero search hit whose URL contains the ID only as a substring | `not_found` |
| zot.py absent / lacks `find_doi` | `unavailable`, discovery continues |
| Key set | header sent, key absent from URLs, stdout, stderr and fixtures |
| Redirect to another host | key header not forwarded |
| Deadline with 0.5 s left | no new request, `time budget` |
| `|` and newline in a title | valid table |

`tests/test_live.py` behind `LIT_LIVE=1`: one call per command against the
real APIs, asserting only the schema and statuses, not specific results.

## Evals

Run by hand, not release gates: rankings and graphs change. Each run records
relevance of the top 10, duplicate rows seen, `published` correctness,
request count and run time. No claim about a discipline is made until its
case has been run.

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

- One timber or structural-engineering case (search and seed), where
  Semantic Scholar is thin and OpenAlex should carry the result.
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
- Citation contexts and Semantic Scholar's influential-citation flag.
- Fuzzy Zotero matching; automatic Zotero import.
- Automatic multi-hop, embeddings, LLM reranking, full text, a database.
- General version discovery for non-arXiv preprints.
- Making the Meristema Zotero plugins public (to clarify with Daniel).
