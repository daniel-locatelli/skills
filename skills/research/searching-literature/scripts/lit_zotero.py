"""Optional Zotero presence check through using-zotero's zot.py (spec: Zotero check).

Never starts Zotero, never fails the run: any problem makes rows 'unavailable'.
"""
from __future__ import annotations

import importlib.util
import re
import sys
import urllib.parse
from pathlib import Path

REQUIRED = ("load_config", "find_doi", "get_json")
ARXIV_HOSTS = {"arxiv.org", "www.arxiv.org"}


def candidate_dirs(file: Path | None = None) -> list[Path]:
    """zot.py's folder in the repo layout (skills/zotero/using-zotero) and as a sibling installed skill."""
    f = Path(file or __file__).resolve()   # .../<skills>/research/searching-literature/scripts/lit_zotero.py
    return [f.parents[3] / "zotero" / "using-zotero" / "scripts",
            f.parents[2] / "using-zotero" / "scripts"]


def load_zot(dirs=None):
    for d in dirs or candidate_dirs():
        f = Path(d) / "zot.py"
        if f.is_file():
            if str(d) not in sys.path:
                sys.path.append(str(d))   # zot.py imports reading_list from its own folder
            spec = importlib.util.spec_from_file_location("lit_zot", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


def arxiv_url_match(url, arxiv: str) -> bool:
    if not url:
        return False
    try:
        u = urllib.parse.urlsplit(str(url))
    except ValueError:
        return False
    if (u.hostname or "").lower() not in ARXIV_HOSTS:
        return False
    esc = re.escape(arxiv)
    return bool(re.fullmatch(rf"/abs/{esc}(v\d+)?/?", u.path) or re.fullmatch(rf"/pdf/{esc}(v\d+)?(\.pdf)?", u.path))


def arxiv_text_match(text, arxiv: str) -> bool:
    if not text:
        return False
    pattern = rf"(?:arXiv:\s*|10\.48550/arXiv\.){re.escape(arxiv)}(?:v\d+)?(?![\d./])"
    return bool(re.search(pattern, str(text), re.I))


class Zotero:
    def __init__(self, zot, cfg: dict):
        self.zot, self.cfg = zot, cfg

    @classmethod
    def connect(cls, zot=None, dirs=None):
        if zot is None:
            try:
                zot = load_zot(dirs)
            except Exception:   # e.g. ModuleNotFoundError, SyntaxError inside zot.py
                return None, "using-zotero incompatible (import failed)"
        if zot is None:
            return None, "using-zotero not installed"
        missing = [n for n in REQUIRED if not hasattr(zot, n)]
        if missing:
            return None, f"using-zotero incompatible (no {', '.join(missing)})"
        try:
            cfg = zot.load_config()
        except Exception:
            return None, "using-zotero config unreadable"
        if not isinstance(cfg, dict):
            return None, "using-zotero config unreadable"
        cfg["autoLaunch"] = False
        return cls(zot, cfg), None

    def lookup(self, dois, arxiv) -> dict:
        for d in dois:
            hits = self.zot.find_doi(self.cfg, d)
            if hits:
                return {"status": "present", "key": hits[0]["key"]}
        if arxiv:
            hits = self.zot.find_doi(self.cfg, f"10.48550/arXiv.{arxiv}")
            if hits:
                return {"status": "present", "key": hits[0]["key"]}
            rows = self.zot.get_json(self.cfg, "/api/users/0/items/top",
                                     {"q": arxiv, "qmode": "everything"}, "arXiv search")
            for e in rows or []:
                data = e.get("data") or {}
                if (arxiv_url_match(data.get("url"), arxiv) or arxiv_text_match(data.get("extra"), arxiv)
                        or arxiv_text_match(data.get("DOI"), arxiv)):
                    key = data.get("key") or e.get("key")
                    if key:
                        return {"status": "present", "key": key}
        return {"status": "not_found"}


def enrich(rows, enabled: bool) -> None:
    if not enabled:
        for r in rows:
            r.zotero = {"status": "skipped", "reason": "--no-zotero"}
        return
    z, broken = Zotero.connect()
    for r in rows:
        if not r.dois and not r.arxiv:
            r.zotero = {"status": "skipped", "reason": "no supported identifiers"}
        elif broken:
            r.zotero = {"status": "unavailable", "reason": broken}
        else:
            try:
                r.zotero = z.lookup(r.dois, r.arxiv)
            except Exception:   # optional integration: any failure stops the check, never the run
                broken = "Zotero not reachable"
                r.zotero = {"status": "unavailable", "reason": broken}
