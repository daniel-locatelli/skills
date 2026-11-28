# Reading cite.py output

## Fields

`doi` and `arxiv` print JSON:

| Field | Holds |
|---|---|
| `citation` | full reference with link; use as printed in lists, bibliographies, docstrings |
| `short` | `Pastrana et al. (2023)`; in prose, add a linked venue tag |
| `link` | `https://doi.org/<doi>`, else `https://arxiv.org/abs/<id>` |
| `record` | every field from the source record |
| `siblings` | other works by the first author near that year |

`--all` lists every sibling. Exit 1 prints `lookup failed: <reason>` on stderr.

`find "<author>" <year> [keywords...]` prints up to 3 OpenAlex authors matching
the name, each with `count` and `works` (`title`, `year`, `link`), ranked by
keyword overlap. It is a finder only: run `doi`/`arxiv` on the hit and cite
from that record.

## SIBLINGS

`SIBLINGS: n other works by <author> in <y-1>-<y+1>`, with up to 5 ranked by
title overlap. Example: looking up
[Pastrana et al. (2023), *Computer-Aided Design* 155](https://doi.org/10.1016/j.cad.2022.103435)
lists [*JAX FDM*](https://arxiv.org/abs/2307.12407) (ICML 2023 workshop), the
pair that was once merged into a nonexistent "JAX FDM, *Automation in
Construction* 2023".

Sibling entries are pointers (title, year, link from OpenAlex; OpenAlex dates
can differ from Crossref's). Run `doi`/`arxiv` on one before citing it. If the
note says `check failed`, run the `find` it suggests before citing.

## Optional environment (user-set only)

| Variable | Effect |
|---|---|
| `CITE_MAILTO` | Crossref/OpenAlex polite pool |
| `OPENALEX_API_KEY` | OpenAlex gives keyless requests a small budget shared per IP |

Never set them yourself; without them the script works at the public rate.
