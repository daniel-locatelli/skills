# Reading lit.py results

## States

| Field | Means | Does not mean |
|---|---|---|
| `published`: `published` | a journal or conference location carrying that DOI is the published version | peer review |
| `published`: `not_found` | every source answered; no version of record found | "unpublished" |
| `published`: `unknown` | a source failed, or a candidate could not be checked | anything either way |
| `zotero`: `present` | an item with one of these identifiers; `key` names it | |
| `zotero`: `not_found` ("missing" in `--table`) | Zotero answered; no item with these identifiers | absent (an item without identifiers is missed) |
| `zotero`: `unavailable` | Zotero or using-zotero could not be used | absent |
| `zotero`: `skipped` | `--no-zotero`, or the row has no DOI or arXiv ID | absent |
| `partial` | a provider failed or refused | |
| `incomplete.value` | the providers hold more than was fetched; `reasons` says where | the whole graph, even when false: fetches are bounded |
| `cut` | `--limit` dropped rows | |

A provider's status is one of `ok`, `not_found` (it does not know the seed),
`partial`, `failed` (reason `key rejected` when a key was set), `refused`
(rate limit, HTTP 429) and `skipped`.

## Bounds

Lists are candidates from bounded fetches: 50 per provider for `search`, 100
from OpenAlex and 1000 from Semantic Scholar for `cites`, the first 300
OpenAlex references and 1000 from Semantic Scholar for `refs`; `snowball`
runs both with `--limit` rows each. `--limit` is 1–100, default 25. Say so
when it matters.

`published`'s `seed` is `{input, arxiv}`; list commands' `seed` is
`{input, ids, resolved_by}`.

## Environment (optional, set by the user)

| Variable | Holds | Without it |
|---|---|---|
| `OPENALEX_API_KEY` | free key from openalex.org | $0.10/day of requests per IP, about 100 searches |
| `SEMANTIC_SCHOLAR_API_KEY` | key on request at semanticscholar.org/product/api | shared public pool, often refused (`refused` in the output) |

Recommend both to a user who searches often. The run budget is about 120
seconds of network time, best effort; a slow transfer can overrun it.

Zotero: if `using-zotero` is installed next to this skill and Zotero is
running, each row gets a `zotero` state. The check never starts Zotero.
