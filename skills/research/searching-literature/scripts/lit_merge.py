"""Works -> rows: conservative three-pass dedup (spec: Canonical work and dedup)."""
from __future__ import annotations

from dataclasses import dataclass, field

from lit_ids import content_words, names_match, tokens
from lit_work import PROVIDERS, Work


def _order(w: Work):
    return (PROVIDERS.index(w.provider), w.pid)


def conflict(a: Work, b: Work) -> bool:
    """Different arXiv IDs, or non-arXiv DOIs on both sides with none shared."""
    if a.arxiv and b.arxiv and a.arxiv != b.arxiv:
        return True
    return bool(a.dois and b.dois and not set(a.dois) & set(b.dois))


def _identifiers(w: Work) -> list[str]:
    ks = [f"doi:{d}" for d in w.dois]
    if w.arxiv:
        ks.append(f"arxiv:{w.arxiv}")
    if not w.pid.startswith("~"):
        ks.append(w.ref)
    return ks


@dataclass
class Row:
    works: list[Work]
    zotero: dict = field(default_factory=lambda: {"status": "skipped", "reason": "not checked"})

    def _first(self, attr):
        return next((getattr(w, attr) for w in self.works if getattr(w, attr) is not None), None)

    @property
    def title(self):
        return self._first("title")

    @property
    def first_author(self):
        return self._first("first_author")

    @property
    def year(self):
        return self._first("year")

    @property
    def venue(self):
        return self._first("venue")

    @property
    def arxiv(self):
        return self._first("arxiv")

    @property
    def dois(self) -> list[str]:
        return sorted({d for w in self.works for d in w.dois})

    def pids(self, provider: str) -> list[str]:
        return sorted({w.pid for w in self.works if w.provider == provider and not w.pid.startswith("~")})

    def count(self, provider: str) -> int | None:
        vals = [w.cited_by for w in self.works if w.provider == provider and w.cited_by is not None]
        return max(vals) if vals else None

    @property
    def cited_by(self) -> int | None:
        vals = [c for c in (self.count(p) for p in PROVIDERS) if c is not None]
        return max(vals) if vals else None

    def best_rank(self, provider: str) -> int | None:
        ranks = [w.rank for w in self.works if w.provider == provider]
        return min(ranks) if ranks else None

    @property
    def sources(self) -> list[str]:
        return [p for p in PROVIDERS if any(w.provider == p for w in self.works)]

    @property
    def canonical_key(self) -> str:
        if self.dois:
            return f"doi:{self.dois[0]}"
        if self.arxiv:
            return f"arxiv:{self.arxiv}"
        for p in PROVIDERS:
            if self.pids(p):
                return f"{p}:{self.pids(p)[0]}"
        return self.works[0].ref

    @property
    def row_key(self) -> str:
        return f"{self.canonical_key}#{self.works[0].ref}"

    @property
    def link(self) -> str | None:
        if self.dois:
            return f"https://doi.org/{self.dois[0]}"
        if self.arxiv:
            return f"https://arxiv.org/abs/{self.arxiv}"
        if self.pids("openalex"):
            return f"https://openalex.org/{self.pids('openalex')[0]}"
        if self.pids("semantic_scholar"):
            return f"https://www.semanticscholar.org/paper/{self.pids('semantic_scholar')[0]}"
        return None

    def view(self) -> dict:
        return {
            "title": self.title, "first_author": self.first_author, "year": self.year, "venue": self.venue,
            "ids": {"dois": self.dois, "arxiv": self.arxiv,
                    "openalex": self.pids("openalex"), "semantic_scholar": self.pids("semantic_scholar")},
            "link": self.link, "cited_by": self.cited_by,
            "citation_counts": {p: self.count(p) for p in PROVIDERS},
            "sources": self.sources, "zotero": dict(self.zotero),
        }


class _Groups:
    def __init__(self, works: list[Work]):
        self.works = sorted(works, key=_order)
        self.of = list(range(len(self.works)))
        self.members = {i: [i] for i in range(len(self.works))}

    def merge(self, i: int, j: int) -> bool:
        gi, gj = self.of[i], self.of[j]
        if gi == gj:
            return True
        if any(conflict(self.works[a], self.works[b]) for a in self.members[gi] for b in self.members[gj]):
            return False
        keep, drop = min(gi, gj), max(gi, gj)
        for m in self.members.pop(drop):
            self.of[m] = keep
            self.members[keep].append(m)
        return True


def dedup(works: list[Work]) -> tuple[list[Row], list[str]]:
    g = _Groups(works)
    warnings: list[str] = []
    # Pass 1 (identifiers). Pass 2 (OpenAlex merge) is already in the data: from_openalex keeps every
    # location's identifiers on one work, so a preprint record meets it here through a shared ID.
    seen: dict[str, int] = {}
    for i, w in enumerate(g.works):
        for k in _identifiers(w):
            if k not in seen:
                seen[k] = i
            elif not g.merge(seen[k], i):
                msg = f"{g.works[seen[k]].ref} and {w.ref} share {k} but conflict; kept apart"
                if msg not in warnings:
                    warnings.append(msg)
    # Pass 3 (title fallback), only after every identifier merge is done.
    buckets: dict[tuple, list[int]] = {}
    for i, w in enumerate(g.works):
        if w.first_author and w.year is not None and len(content_words(w.title)) >= 4:
            buckets.setdefault(tuple(tokens(w.title)), []).append(i)
    for idxs in buckets.values():
        for x, i in enumerate(idxs):
            for j in idxs[x + 1:]:
                a, b = g.works[i], g.works[j]
                if abs(a.year - b.year) <= 1 and names_match(a.first_author, b.first_author):
                    g.merge(i, j)
    rows = [Row(sorted((g.works[m] for m in members), key=_order))
            for _, members in sorted(g.members.items())]
    return rows, warnings
