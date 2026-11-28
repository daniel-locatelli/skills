"""Seed parsing and the text normalization dedup relies on (spec: Seeds, Normalization)."""
from __future__ import annotations

import re
import unicodedata
import urllib.parse
from dataclasses import dataclass

ARXIV_DOI_PREFIX = "10.48550/arxiv."
NEW_ID = re.compile(r"^\d{4}\.\d{4,5}$")
OLD_ID = re.compile(r"^[a-z-]+(\.[a-z]{2})?/\d{7}$", re.I)
ARXIV_URL = re.compile(r"^https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf)/(?P<id>.+?)(?:\.pdf)?/?$", re.I)
DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.I)
DOI_SHAPE = re.compile(r"^10\.\d{4,9}/\S+$")
# The stopword list citing-sources uses (cite.py STOP).
STOPWORDS = frozenset({"using", "with", "from", "based", "towards", "toward", "their", "this", "that",
                       "into", "for", "and", "the"})


class BadInput(Exception):
    """Input the CLI refuses: exit 2."""


@dataclass(frozen=True)
class Seed:
    input: str
    doi: str | None = None     # a non-arXiv DOI, lowercased
    arxiv: str | None = None   # an arXiv ID without version


def normalize_doi(s: str) -> str:
    return DOI_PREFIX.sub("", s.strip()).strip().lower()


def canon_arxiv(s: str) -> str | None:
    """'2408.08054v2' -> '2408.08054'; legacy 'math.gt/0309136' -> 'math.GT/0309136'; None if not an arXiv ID."""
    s = re.sub(r"^arxiv:\s*", "", s.strip(), flags=re.I)
    s = re.sub(r"v\d+$", "", s)
    if NEW_ID.match(s):
        return s
    if OLD_ID.match(s):
        archive, _, number = s.partition("/")
        head, dot, cls = archive.partition(".")
        return f"{head.lower()}{dot}{cls.upper()}/{number}"
    return None


def split_doi(doi: str) -> tuple[str | None, str | None]:
    """A normalized DOI -> (non-arXiv DOI, arXiv ID); (None, None) if it is not DOI-shaped."""
    if doi.startswith(ARXIV_DOI_PREFIX):
        return None, canon_arxiv(doi[len(ARXIV_DOI_PREFIX):])
    return (doi if DOI_SHAPE.match(doi) else None), None


def parse_seed(text: str) -> Seed:
    s = text.strip()
    m = ARXIV_URL.match(s)
    if m:
        arx = canon_arxiv(urllib.parse.unquote(m.group("id")))
        if arx:
            return Seed(text, arxiv=arx)
    elif DOI_PREFIX.match(s) or s.startswith("10."):
        doi, arx = split_doi(normalize_doi(s))
        if doi or arx:
            return Seed(text, doi=doi, arxiv=arx)
    else:
        arx = canon_arxiv(s)
        if arx:
            return Seed(text, arxiv=arx)
    raise BadInput(f"unsupported seed: {text}")


def tokens(s: str | None) -> list[str]:
    """NFKD, combining marks dropped, casefolded, split on every non-alphanumeric run."""
    if not s:
        return []
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).casefold()
    return re.sub(r"[\W_]+", " ", s).split()


def content_words(title: str | None) -> list[str]:
    return [w for w in tokens(title) if len(w) >= 3 and w not in STOPWORDS]


def names_match(a: str | None, b: str | None) -> bool:
    """Equal token lists, or one the exact reverse of the other; names under two tokens never match."""
    ta, tb = tokens(a), tokens(b)
    if len(ta) < 2 or len(tb) < 2:
        return False
    return ta == tb or ta == tb[::-1]
