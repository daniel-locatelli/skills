"""Year filter and the three orders (spec: Pipeline, step 4 and 5). Unknowns sort last."""
from __future__ import annotations

from lit_work import PROVIDERS

RRF_K = 60


def filter_year(rows, year):
    if year is None:
        return list(rows)
    return [r for r in rows if r.year is not None and r.year >= year]


def _desc(v):
    return (v is None, -(v or 0))


def _title(r):
    return (r.title is None, (r.title or "").casefold())


def rrf(row) -> float:
    return sum(1 / (RRF_K + r) for r in (row.best_rank(p) for p in PROVIDERS) if r is not None)


def _relevance(r):
    return (-rrf(r), *_desc(r.cited_by), *_title(r), r.row_key)


def _cited(r):
    return (*_desc(r.cited_by), *_desc(r.year), *_title(r), r.row_key)


def _recent(r):
    return (*_desc(r.year), *_desc(r.cited_by), *_title(r), r.row_key)


ORDERS = {"relevance": _relevance, "cited": _cited, "recent": _recent}


def rank(rows, mode: str):
    return sorted(rows, key=ORDERS[mode])
