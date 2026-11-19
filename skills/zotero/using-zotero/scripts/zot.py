#!/usr/bin/env python3
"""zot.py — read and write a running Zotero (7–10) through its local API.

No zotero.org account, no plugin. Reads need nothing; writes need a local API
key (`authorize`) and the Zotero-Server-ID header — both handled here.

Exit codes: 0 ok · 1 error · 2 guard refused (message names the fix) · 3 not found.
Output: one JSON object on stdout (`--pretty` renders lists as a table).
"""
from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import reading_list as rl  # scripts/reading_list.py, next to this file

SKILL_ROOT = Path(__file__).resolve().parents[1]
KEY_RE = re.compile(r"^[A-Z0-9]{8}$")
IMPORTED = ("imported_file", "imported_url")
TIMEOUT = 30
LAUNCH_TIMEOUT = 60
_launched = False   # one launch attempt per run, never a loop
_notes: list[str] = []  # surfaced as warnings on the result
ENABLE_HINT = ("local API is disabled: Zotero → Settings → Advanced → "
               "'Allow other applications on this computer to communicate with Zotero'")


class ZotError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


# --- config -----------------------------------------------------------------

def load_config() -> dict:
    path = Path(os.environ.get("ZOTERO_CONFIG") or SKILL_ROOT / "zotero.config.json")
    cfg = {"port": 23119, "dataDir": None, "appName": "Claude Code", "keyFile": "~/.config/zotero-local-api.key"}
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ZotError(1, f"{path} is not valid JSON: {e}")
        cfg.update({k: v for k, v in loaded.items() if not k.startswith("_")})
    cfg["port"] = int(cfg["port"])
    cfg["keyFile"] = str(Path(os.path.expanduser(cfg["keyFile"])))
    cfg["_configPath"] = str(path)
    return cfg


# --- http -------------------------------------------------------------------

class Response:
    def __init__(self, status, headers, body: bytes):
        self.status, self.headers, self.body = status, headers, body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    def json(self):
        try:
            return json.loads(self.body)
        except json.JSONDecodeError:
            raise ZotError(1, f"Zotero returned non-JSON ({self.status}): {self.text[:200]}")


def request(cfg, method, path, *, query=None, data=None, form=None, headers=None, timeout=TIMEOUT) -> Response:
    url = path if path.startswith("http") else f"http://127.0.0.1:{cfg['port']}{path}"
    if query:
        url += "?" + urllib.parse.urlencode(query)
    hdrs = dict(headers or {})
    body = None
    if form is not None:
        body = urllib.parse.urlencode(form).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    elif isinstance(data, (bytes, bytearray)):
        body = bytes(data)
        hdrs.setdefault("Content-Type", "application/octet-stream")
    elif data is not None:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return Response(r.status, r.headers, r.read())
    except urllib.error.HTTPError as e:
        return Response(e.code, e.headers, e.read())
    except TimeoutError as e:  # urllib wraps connect errors only; a read timeout escapes bare
        raise ZotError(1, f"timed out after {timeout}s talking to Zotero on port {cfg['port']}: {e}")
    except urllib.error.URLError as e:
        local = not path.startswith("http")
        if local and isinstance(e.reason, ConnectionRefusedError) and autolaunch_enabled(cfg) and not _launched:
            ensure_running(cfg)
            return request(cfg, method, path, query=query, data=data, form=form, headers=headers, timeout=timeout)
        raise ZotError(1, f"cannot reach Zotero on port {cfg['port']}: {e.reason}. Is Zotero running on this "
                          f"machine? Is 'port' right in {cfg['_configPath']} (Zotero's default is 23119)?")


# --- launching a closed Zotero ---------------------------------------------

def autolaunch_enabled(cfg) -> bool:
    env = os.environ.get("ZOTERO_AUTOLAUNCH", "").strip().lower()
    if env in ("0", "false", "no", "off"):
        return False
    return bool(cfg.get("autoLaunch", True))


def zotero_command(cfg) -> list[str]:
    """How to start Zotero here: `zoteroPath` from the config, else the platform's usual install."""
    configured = cfg.get("zoteroPath")
    if configured:
        exe = Path(os.path.expanduser(configured))
        if not exe.exists():
            raise ZotError(1, f"'zoteroPath' in {cfg.get('_configPath', 'the config')} does not exist: {exe}")
        return [str(exe)]
    if sys.platform == "win32":
        roots = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        for root in filter(None, roots):
            exe = Path(root) / "Zotero" / "zotero.exe"
            if exe.exists():
                return [str(exe)]
    elif sys.platform == "darwin":
        if Path("/Applications/Zotero.app").exists() or Path("~/Applications/Zotero.app").expanduser().exists():
            return ["open", "-g", "-a", "Zotero"]
    else:
        found = shutil.which("zotero")
        if found:
            return [found]
    raise ZotError(1, f"Zotero is not running and no Zotero executable was found; set 'zoteroPath' in "
                      f"{cfg.get('_configPath', 'zotero.config.json')} (or start Zotero by hand)")


def launch_zotero(cfg) -> list[str]:
    """Start Zotero detached, so it outlives this script. Returns the command used."""
    cmd = zotero_command(cfg)
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen(cmd, **kw)
    return cmd


def ensure_running(cfg) -> None:
    """Launch Zotero once and wait until its local server answers /connector/ping."""
    global _launched
    _launched = True
    cmd = launch_zotero(cfg)
    wait = float(cfg.get("launchTimeout", LAUNCH_TIMEOUT))
    deadline = time.monotonic() + wait
    url = f"http://127.0.0.1:{cfg['port']}/connector/ping"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    _notes.append(f"Zotero was not running; launched Zotero ({cmd[0]})")
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(0.5)
    raise ZotError(1, f"Zotero was not running; launched Zotero ({' '.join(cmd)}) but it did not answer on port "
                      f"{cfg['port']} within {wait:g}s. Check that it opened, and that 'port' in "
                      f"{cfg.get('_configPath', 'the config')} matches its HTTP server port")


def get_json_with_headers(cfg, path, query=None, what="request"):
    r = request(cfg, "GET", path, query=query)
    if r.status == 404:
        raise ZotError(3, f"{what}: not found")
    if r.status == 403:
        raise ZotError(2, ENABLE_HINT)
    if r.status != 200:
        raise ZotError(1, f"{what}: {r.status} {r.text[:200]}")
    return r.json(), r.headers


def get_json(cfg, path, query=None, what="request"):
    return get_json_with_headers(cfg, path, query, what)[0]


def listing(rows: list, headers, limit: int) -> dict:
    """count/total/warnings for a capped list read. `Total-Results` is the web API header
    for the unpaged size; if this Zotero omits it, warn whenever the cap was hit."""
    raw = headers.get("Total-Results")
    total = int(raw) if raw and str(raw).isdigit() else None
    if total is None:
        warn = [f"showing {len(rows)}; no Total-Results header, there may be more; raise --limit"]
        return {"count": len(rows), "total": None, "warnings": warn if len(rows) >= limit else []}
    warn = [f"showing {len(rows)} of {total}; raise --limit"]
    return {"count": len(rows), "total": total, "warnings": warn if total > len(rows) else []}


# --- guards -----------------------------------------------------------------

def ping(cfg) -> str:
    r = request(cfg, "GET", "/connector/ping")
    if r.status != 200:
        raise ZotError(1, f"/connector/ping returned {r.status}")
    return r.headers.get("X-Zotero-Version", "unknown")


def server_id(cfg) -> str:
    r = request(cfg, "GET", "/api/")
    if r.status == 403:
        raise ZotError(2, ENABLE_HINT)
    sid = r.headers.get("Zotero-Server-ID")
    if r.status != 200 or not sid:
        raise ZotError(1, f"/api/ returned {r.status} without a Zotero-Server-ID header")
    return sid


def file_url_to_path(url: str) -> str:
    p = urllib.parse.unquote(urllib.parse.urlparse(url.strip()).path)
    if re.match(r"^/[A-Za-z]:", p):
        p = p[1:]
    return p


def _norm(p: str) -> str:
    return p.replace("\\", "/").rstrip("/").casefold()


def data_dir_guard(cfg) -> tuple[bool, str]:
    """The trap: a plugin dev profile on the same port, serving a *copy* of the library
    with the same server ID. Only the served file paths tell them apart."""
    want = cfg.get("dataDir")
    if not want:
        return False, "config has no 'dataDir'; set it to Zotero's data directory (Settings → Advanced → Files and Folders)"
    r = request(cfg, "GET", "/api/users/0/items", query={"itemType": "attachment", "limit": 5})
    if r.status != 200:
        return False, f"could not list attachments ({r.status})"
    files = [i for i in r.json() if i["data"].get("linkMode") in IMPORTED]
    if not files:
        return True, "library has no file attachments; data-dir guard skipped"
    keys = [f["key"] for f in files]
    for key in keys:  # any one attachment may be missing from disk; the first that resolves decides
        r = request(cfg, "GET", f"/api/users/0/items/{key}/file/view/url")
        if r.status != 200:
            continue
        served = file_url_to_path(r.text)
        if not served.strip():  # a failed web snapshot: no file at all, which says nothing about the profile
            continue
        if not _norm(served).startswith(_norm(want) + "/"):
            root = served.split("/storage/")[0]
            return False, (f"Zotero on port {cfg['port']} serves files from '{root}' but config dataDir is '{want}' "
                           f"— a different profile (plugin dev instance?) owns this port")
        return True, f"data dir ok: {want}"
    return False, f"tried {keys}: no attachment resolved; is Zotero's storage on disk?"


def load_key(cfg) -> dict | None:
    p = Path(cfg["keyFile"])
    if not p.exists():
        return None
    raw = p.read_text(encoding="utf-8").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"key": raw, "remember": None}


def consume_single_use_key(cfg) -> None:
    """A `remember: false` key is deleted server-side by the first validated write; drop our
    copy too, so `doctor` reports the key as missing instead of a 401 on the next write."""
    entry = load_key(cfg)
    if entry and entry.get("remember") is False:
        Path(cfg["keyFile"]).unlink(missing_ok=True)


def write_headers(cfg) -> dict:
    """The guard chain every write runs. Exit 2 with the fix named on any failure."""
    ping(cfg)
    sid = server_id(cfg)
    ok, msg = data_dir_guard(cfg)
    if not ok:
        raise ZotError(2, f"refusing to write: {msg}")
    entry = load_key(cfg)
    if not entry or not entry.get("key"):
        raise ZotError(2, f"no local API key at {cfg['keyFile']}: run `zot.py authorize` (Zotero open; click Always Allow)")
    return {"Zotero-Server-ID": sid, "Zotero-API-Key": entry["key"]}


def check_write(r: Response, what: str) -> None:
    if r.status == 401:
        raise ZotError(2, f"{what}: Zotero rejected the API key (a plain 'Allow' key is single-use) — "
                          f"run `zot.py authorize` and click Always Allow")
    if r.status == 412:
        raise ZotError(1, f"{what}: 412 {r.text.strip()} — stale version or server ID; run `zot.py doctor` and retry")
    if r.status == 428:
        raise ZotError(1, f"{what}: 428 {r.text.strip()} (a precondition header is missing — bug in zot.py)")
    if r.status >= 400:
        raise ZotError(1, f"{what}: {r.status} {r.text.strip()[:300]}")


# --- shared -----------------------------------------------------------------

def normalize_doi(doi: str) -> str:
    doi = doi.strip()
    doi = re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/", "", doi, flags=re.I)
    return re.sub(r"^doi:\s*", "", doi, flags=re.I).lower()


def item_doi(data: dict) -> str:
    doi = data.get("DOI") or ""
    if not doi:
        m = re.search(r"^DOI:\s*(\S+)", data.get("extra") or "", re.M | re.I)
        if m:
            doi = m.group(1)
    return normalize_doi(doi) if doi else ""


def summary(entry: dict) -> dict:
    d = entry["data"]
    creators = "; ".join(c.get("lastName") or c.get("name", "") for c in d.get("creators", []))
    return {"key": d["key"], "itemType": d.get("itemType"), "title": d.get("title", ""), "creators": creators,
            "date": d.get("date", ""), "DOI": d.get("DOI", ""), "collections": d.get("collections", []),
            "tags": [t["tag"] for t in d.get("tags", [])]}


def resolve_collection(cfg, name_or_key: str) -> str:
    cols = get_json(cfg, "/api/users/0/collections", what="collections")
    if KEY_RE.match(name_or_key) and any(c["key"] == name_or_key for c in cols):
        return name_or_key
    hits = [c for c in cols if c["data"]["name"].casefold() == name_or_key.casefold()]
    if not hits:
        raise ZotError(3, f"no collection named '{name_or_key}' (run `zot.py collections`)")
    if len(hits) > 1:
        raise ZotError(1, f"collection name '{name_or_key}' is ambiguous: {[c['key'] for c in hits]} — use the key")
    return hits[0]["key"]


def find_doi(cfg, doi: str) -> list[dict]:
    want = normalize_doi(doi)
    # No `limit`: the local API then returns every match, so an existing DOI is never cut off.
    rows = get_json(cfg, "/api/users/0/items/top", {"q": want, "qmode": "everything"}, "doi search")
    return [e for e in rows if item_doi(e["data"]) == want]


def file_attachments(cfg, key: str) -> list[dict]:
    d = get_json(cfg, f"/api/users/0/items/{key}", what=f"item {key}")["data"]
    if d.get("itemType") == "attachment":
        return [d]
    kids = get_json(cfg, f"/api/users/0/items/{key}/children", what="children")
    return [k["data"] for k in kids if k["data"].get("itemType") == "attachment"]


class _Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("p", "div", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")


def strip_html(s: str) -> str:
    p = _Text()
    p.feed(s or "")
    return re.sub(r"\n{3,}", "\n\n", "".join(p.parts)).strip()


CSL_TYPES = {"article-journal": "journalArticle", "journal-article": "journalArticle",
             "paper-conference": "conferencePaper", "proceedings-article": "conferencePaper",
             "book": "book", "monograph": "book",
             "chapter": "bookSection", "book-chapter": "bookSection",
             "thesis": "thesis", "dissertation": "thesis",
             "report": "report",
             "posted-content": "preprint"}
DOI_FIELD_TYPES = {"journalArticle", "conferencePaper"}


def fetch_csl(doi: str) -> dict:
    req = urllib.request.Request(f"https://doi.org/{urllib.parse.quote(doi)}",
                                 headers={"Accept": "application/vnd.citationstyles.csl+json",
                                          "User-Agent": "zot.py (Python urllib)"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        raise ZotError(3 if e.code == 404 else 1, f"doi.org returned {e.code} for {doi}")
    except urllib.error.URLError as e:
        raise ZotError(1, f"cannot reach doi.org: {e.reason}")
    try:
        csl = json.loads(body)
    except ValueError:
        raise ZotError(1, f"doi.org returned non-JSON for {doi}")
    if not isinstance(csl, dict):
        raise ZotError(1, f"doi.org returned a non-object CSL body for {doi}")
    return csl


def _first(v):
    return v[0] if isinstance(v, list) and v else v


def _join(v):
    return ", ".join(v) if isinstance(v, list) else v


def csl_to_zotero(csl: dict) -> dict:
    ztype = CSL_TYPES.get(csl.get("type"), "document")
    item = {"itemType": ztype, "title": " ".join(str(csl.get("title", "")).split()), "creators": [],
            "tags": [], "collections": []}
    for role in ("author", "editor"):
        for a in csl.get(role) or []:
            if a.get("family"):
                item["creators"].append({"creatorType": role, "firstName": a.get("given", ""), "lastName": a["family"]})
            elif a.get("name") or a.get("literal"):
                item["creators"].append({"creatorType": role, "name": a.get("name") or a.get("literal")})
    issued = csl.get("issued") or csl.get("published-print") or csl.get("published-online") or {}
    parts = (issued.get("date-parts") or [[]])[0]
    if parts:
        item["date"] = "-".join(str(p) if i == 0 else f"{int(p):02d}" for i, p in enumerate(parts))
    container = _first(csl.get("container-title"))
    if csl.get("URL"):
        item["url"] = csl["URL"]
    if csl.get("abstract"):
        item["abstractNote"] = re.sub(r"<[^>]+>", "", csl["abstract"]).strip()
    if csl.get("language"):
        item["language"] = csl["language"]
    fields: dict
    if ztype == "journalArticle":
        fields = {"publicationTitle": container, "volume": csl.get("volume"), "issue": csl.get("issue"),
                  "pages": csl.get("page"), "ISSN": _join(csl.get("ISSN"))}
    elif ztype == "conferencePaper":
        fields = {"proceedingsTitle": container, "pages": csl.get("page"), "publisher": csl.get("publisher")}
    elif ztype == "book":
        fields = {"publisher": csl.get("publisher"), "place": csl.get("publisher-place"), "ISBN": _join(csl.get("ISBN"))}
    elif ztype == "bookSection":
        fields = {"bookTitle": container, "pages": csl.get("page"), "publisher": csl.get("publisher")}
    else:
        fields = {"publisher": csl.get("publisher")}
    item.update({k: v for k, v in fields.items() if v})
    doi = normalize_doi(csl.get("DOI") or "")
    if doi:
        if ztype in DOI_FIELD_TYPES:
            item["DOI"] = doi
        else:
            item["extra"] = f"DOI: {doi}"
    return item


# --- verbs ------------------------------------------------------------------

def cmd_doctor(cfg, args) -> dict:
    out = {"ok": True, "port": cfg["port"], "config": cfg["_configPath"], "checks": {}, "warnings": []}
    out["checks"]["zotero"] = ping(cfg)
    out["checks"]["serverId"] = server_id(cfg)
    ok, msg = data_dir_guard(cfg)
    out["checks"]["dataDir"] = msg
    if not ok:
        out["ok"] = False
    elif msg.startswith("library has no"):
        out["warnings"].append(msg)
    entry = load_key(cfg)
    if not entry:
        out["checks"]["key"] = f"none at {cfg['keyFile']} — reads work; run `zot.py authorize` before any write"
    elif entry.get("remember") is False:
        out["checks"]["key"] = "present but single-use (plain Allow) — not probed so it is not consumed; prefer Always Allow"
    else:
        r = request(cfg, "POST", "/api/users/0/items", data=[],
                    headers={"Zotero-Server-ID": out["checks"]["serverId"], "Zotero-API-Key": entry["key"]})
        if r.status == 400:
            out["checks"]["key"] = "valid"
        else:
            out["checks"]["key"] = ("rejected — run `zot.py authorize`" if r.status == 401 else f"unexpected {r.status}")
            out["ok"] = False
    return out


def cmd_search(cfg, args) -> dict:
    q = {"q": args.query, "limit": args.limit}
    if args.everything:
        q["qmode"] = "everything"
    rows, headers = get_json_with_headers(cfg, "/api/users/0/items/top", q, "search")
    return {"ok": True, **listing(rows, headers, args.limit), "items": [summary(e) for e in rows]}


def cmd_doi(cfg, args) -> dict:
    hits = find_doi(cfg, args.doi)
    if not hits:
        return {"ok": True, "found": False, "doi": normalize_doi(args.doi), "_exit": 3}
    return {"ok": True, "found": True, "key": hits[0]["key"], "item": summary(hits[0])}


def cmd_item(cfg, args) -> dict:
    e = get_json(cfg, f"/api/users/0/items/{args.key}", what=f"item {args.key}")
    kids = get_json(cfg, f"/api/users/0/items/{args.key}/children", what="children")
    return {"ok": True, "item": e["data"], "children": [k["data"] for k in kids]}


def cmd_collections(cfg, args) -> dict:
    cols = get_json(cfg, "/api/users/0/collections", what="collections")
    rows = [{"key": c["key"], "name": c["data"]["name"], "parent": c["data"].get("parentCollection") or None,
             "numItems": c["meta"].get("numItems", 0)} for c in cols]
    return {"ok": True, "collections": sorted(rows, key=lambda r: (r["parent"] or "", r["name"].casefold()))}


def cmd_collection(cfg, args) -> dict:
    key = resolve_collection(cfg, args.name)
    rows, headers = get_json_with_headers(cfg, f"/api/users/0/collections/{key}/items/top",
                                          {"limit": args.limit}, "collection items")
    return {"ok": True, "collection": key, **listing(rows, headers, args.limit),
            "items": [summary(e) for e in rows]}


def cmd_annotations(cfg, args) -> dict:
    out = []
    for att in file_attachments(cfg, args.key):
        for k in get_json(cfg, f"/api/users/0/items/{att['key']}/children", what="annotations"):
            a = k["data"]
            if a.get("itemType") != "annotation":
                continue
            out.append({"attachment": att["key"], "sortIndex": a.get("annotationSortIndex", ""),
                        "page": a.get("annotationPageLabel", ""), "type": a.get("annotationType", ""),
                        "text": a.get("annotationText", ""), "comment": a.get("annotationComment", ""),
                        "color": a.get("annotationColor", "")})
    out.sort(key=lambda a: (a["attachment"], a["sortIndex"]))
    return {"ok": True, "count": len(out), "annotations": out}


def cmd_notes(cfg, args) -> dict:
    kids = get_json(cfg, f"/api/users/0/items/{args.key}/children", what="notes")
    notes = [{"key": k["data"]["key"], "text": strip_html(k["data"].get("note", ""))}
             for k in kids if k["data"].get("itemType") == "note"]
    return {"ok": True, "count": len(notes), "notes": notes}


def cmd_file(cfg, args) -> dict:
    atts = [a for a in file_attachments(cfg, args.key) if a.get("linkMode") in IMPORTED]
    if not atts:
        raise ZotError(3, f"{args.key} has no file attachment")
    r = request(cfg, "GET", f"/api/users/0/items/{atts[0]['key']}/file/view/url")
    if r.status != 200:
        raise ZotError(1, f"file/view/url: {r.status} {r.text[:200]}")
    return {"ok": True, "attachment": atts[0]["key"], "path": file_url_to_path(r.text), "md5": atts[0].get("md5")}


def cmd_authorize(cfg, args) -> dict:
    ping(cfg)
    sid = server_id(cfg)
    print(f"Zotero is asking whether to allow '{cfg['appName']}' — click Always Allow in the Zotero window.", file=sys.stderr)
    r = request(cfg, "POST", "/api/local/authorize", data={"appName": cfg["appName"]},
                headers={"Zotero-Server-ID": sid}, timeout=180)
    if r.status == 403:
        raise ZotError(2, "authorization denied in Zotero (or the local API is disabled)")
    if r.status == 429:
        raise ZotError(1, f"too many authorization prompts; retry after {r.headers.get('Retry-After')} s")
    if r.status != 200:
        raise ZotError(1, f"authorize: {r.status} {r.text[:200]}")
    body = r.json()
    remember = bool(body.get("remember"))
    p = Path(cfg["keyFile"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"key": body["key"], "remember": remember}), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    warnings = [] if remember else ["key is single-use (you clicked Allow, not Always Allow): the first write consumes it"]
    return {"ok": True, "keyFile": str(p), "remember": remember, "warnings": warnings}


def post_objects(cfg, headers: dict, kind: str, objs: list[dict], what: str) -> list[str]:
    """Multi-object write to /api/users/0/<kind> (items or collections): the new keys, in order."""
    r = request(cfg, "POST", f"/api/users/0/{kind}", data=objs, headers=headers)
    check_write(r, what)
    consume_single_use_key(cfg)
    res = r.json()
    if res.get("failed"):
        raise ZotError(1, f"{what}: Zotero rejected {len(res['failed'])} of {len(objs)} {kind}: "
                          + "; ".join(f"[{i}] {f['code']} {f['message']}" for i, f in res["failed"].items()))
    return [res["success"][str(i)] for i in range(len(objs))]


def post_items(cfg, headers: dict, items: list[dict], what: str) -> list[str]:
    return post_objects(cfg, headers, "items", items, what)


def patch_item(cfg, headers: dict, key: str, version: int, patch: dict, what: str) -> dict:
    r = request(cfg, "PATCH", f"/api/users/0/items/{key}", data=patch,
                headers={**headers, "If-Unmodified-Since-Version": str(version)})
    check_write(r, what)
    consume_single_use_key(cfg)
    return get_json(cfg, f"/api/users/0/items/{key}", what=f"re-read {key}")["data"]  # never trust the 204 alone


def cmd_add(cfg, args) -> dict:
    path = Path(args.json)
    if not path.is_file():
        raise ZotError(1, f"no such file: {path}")
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ZotError(1, f"{path} is not valid JSON: {e}")
    if isinstance(items, dict):
        items = [items]
    if not items:
        raise ZotError(1, "no items in the JSON file")
    if len(items) > 50:
        raise ZotError(1, "more than 50 items; split the file")
    headers = write_headers(cfg)
    col = resolve_collection(cfg, args.collection) if args.collection else None
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    for it in items:
        if not isinstance(it, dict) or not it.get("itemType"):
            raise ZotError(1, "every item needs an itemType (journalArticle, conferencePaper, book, bookSection, document, …)")
        if col:
            it["collections"] = sorted(set(it.get("collections", [])) | {col})
        if tags:
            have = {t.get("tag") for t in it.get("tags", [])}
            it["tags"] = it.get("tags", []) + [{"tag": t} for t in tags if t not in have]
    keys = post_items(cfg, headers, items, "add")
    written = [summary(get_json(cfg, f"/api/users/0/items/{k}", what=f"re-read {k}")) for k in keys]
    return {"ok": True, "keys": keys, "items": written}


def cmd_tag(cfg, args) -> dict:
    headers = write_headers(cfg)
    e = get_json(cfg, f"/api/users/0/items/{args.key}", what=f"item {args.key}")
    d = e["data"]
    have = {t["tag"] for t in d.get("tags", [])}
    new = [{"tag": t} for t in args.tags if t not in have]
    if not new:
        return {"ok": True, "key": args.key, "tags": sorted(have), "warnings": ["nothing to add"]}
    after = patch_item(cfg, headers, args.key, e["version"], {"tags": d.get("tags", []) + new}, "tag")
    got = {t["tag"] for t in after.get("tags", [])}
    missing = [t for t in args.tags if t not in got]
    if missing:
        raise ZotError(1, f"tag: re-read shows tags missing: {missing}")
    return {"ok": True, "key": args.key, "tags": sorted(got), "warnings": []}


def file_into(cfg, headers: dict, entry: dict, col: str, what: str) -> list[str] | None:
    """Add the item to collection `col`; its collections after the re-read, or None when it was
    already there (nothing written)."""
    d = entry["data"]
    if col in d.get("collections", []):
        return None
    after = patch_item(cfg, headers, d["key"], entry["version"], {"collections": d.get("collections", []) + [col]}, what)
    if col not in after.get("collections", []):
        raise ZotError(1, f"{what}: re-read of {d['key']} does not show the collection")
    return after["collections"]


def cmd_file_into(cfg, args) -> dict:
    headers = write_headers(cfg)
    col = resolve_collection(cfg, args.collection)
    e = get_json(cfg, f"/api/users/0/items/{args.key}", what=f"item {args.key}")
    after = file_into(cfg, headers, e, col, "file-into")
    if after is None:
        return {"ok": True, "key": args.key, "collections": e["data"]["collections"],
                "warnings": ["already in that collection"]}
    return {"ok": True, "key": args.key, "collections": after, "warnings": []}


def cmd_from_doi(cfg, args) -> dict:
    return csl_to_zotero(fetch_csl(normalize_doi(args.doi)))  # bare item JSON: `> item.json` then `add --json`


def cmd_attach(cfg, args) -> dict:
    headers = write_headers(cfg)
    path = Path(args.file)
    if not path.is_file():
        raise ZotError(1, f"no such file: {path}")
    parent = get_json(cfg, f"/api/users/0/items/{args.key}", what=f"item {args.key}")["data"]
    if parent.get("itemType") in ("attachment", "note", "annotation"):
        raise ZotError(1, f"{args.key} is a {parent['itemType']}, not a parent item")
    data = path.read_bytes()
    md5 = hashlib.md5(data).hexdigest()
    ctype = "application/pdf" if path.suffix.lower() == ".pdf" else (mimetypes.guess_type(path.name)[0] or "application/octet-stream")
    [akey] = post_items(cfg, headers, [{"itemType": "attachment", "parentItem": args.key, "linkMode": "imported_file",
                                        "title": args.title or path.name, "contentType": ctype,
                                        "filename": path.name, "tags": []}], "attach: create attachment item")
    form = {"md5": md5, "filename": path.name, "filesize": str(len(data)), "mtime": str(int(path.stat().st_mtime * 1000))}
    r = request(cfg, "POST", f"/api/users/0/items/{akey}/file", form=form, headers={**headers, "If-None-Match": "*"})
    try:  # the attachment item exists from here on; every failure below must name it
        check_write(r, "attach: authorize upload")
        auth = r.json()
        if not auth.get("exists"):
            r = request(cfg, "POST", auth["url"], data=data, timeout=300)
            if r.status != 201:
                raise ZotError(1, f"attach: upload returned {r.status} {r.text[:200]}")
            r = request(cfg, "POST", f"/api/users/0/items/{akey}/file", form={"upload": auth["uploadKey"]},
                        headers={**headers, "If-None-Match": "*"})
            check_write(r, "attach: register upload")
    except ZotError as e:
        raise ZotError(e.code, f"{e} — attachment item {akey} was created without a file; "
                               f"delete it in Zotero before retrying")
    after = get_json(cfg, f"/api/users/0/items/{akey}", what="re-read attachment")["data"]
    if after.get("md5") != md5:
        raise ZotError(1, f"attach: Zotero reports md5 {after.get('md5')} but the file is {md5}")
    return {"ok": True, "parent": args.key, "attachment": akey, "md5": md5, "filename": path.name, "contentType": ctype}


# --- reading-list -----------------------------------------------------------

STEP_FIELDS = {"doi", "key", "why"}
NOT_PAPERS = ("note", "attachment", "annotation")


def load_steps(path_arg: str) -> list[dict]:
    """steps.json → [{"key" | "doi", "why"}], DOIs normalized. Every check runs before Zotero is touched."""
    path = Path(path_arg)
    if not path.is_file():
        raise ZotError(1, f"no such file: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ZotError(1, f"{path} is not valid JSON: {e}")
    if not isinstance(raw, list) or not raw:
        raise ZotError(1, f'{path}: steps must be a non-empty JSON array of {{"doi" | "key", "why"}}')
    steps = []
    for n, s in enumerate(raw, 1):
        where = f"{path} step {n}"
        if not isinstance(s, dict):
            raise ZotError(1, f'{where}: expected an object {{"doi" | "key", "why"}}, got {json.dumps(s)}')
        extra = sorted(set(s) - STEP_FIELDS)
        if extra:
            raise ZotError(1, f'{where}: unknown field(s) {extra}; a step is {{"doi" | "key", "why"}}')
        if ("doi" in s) == ("key" in s):
            raise ZotError(1, f'{where}: give exactly one of "doi" or "key"')
        why = s.get("why", "")
        if not isinstance(why, str):
            raise ZotError(1, f'{where}: "why" must be a string')
        if "key" in s:
            if not rl.is_item_key(s["key"]):
                raise ZotError(1, f"{where}: {json.dumps(s['key'])} is not an item key "
                                  f"(8 characters of {rl.ITEM_KEY_CHARS})")
            steps.append({"key": s["key"], "why": why})
        else:
            doi = rl.normalize_doi(s["doi"]) if isinstance(s["doi"], str) else None
            if doi is None:
                raise ZotError(1, f"{where}: {json.dumps(s['doi'])} is not a DOI")
            steps.append({"doi": doi, "why": why})
    return steps


def is_paper(d: dict) -> bool:
    return d.get("itemType") not in NOT_PAPERS and not d.get("parentItem") and not d.get("deleted")


def read_paper(cfg, key: str) -> dict:
    e = get_json(cfg, f"/api/users/0/items/{key}", what=f"step key {key}")
    d = e["data"]
    if d.get("deleted"):
        raise ZotError(1, f"step key {key} is in the trash")
    if not is_paper(d):
        raise ZotError(1, f"step key {key} is a {d.get('itemType')}, not a regular item")
    return e


def find_folder(cfg, name_or_key: str) -> str | None:
    """The collection's key, or None when no collection has that name (so it will be made)."""
    try:
        return resolve_collection(cfg, name_or_key)
    except ZotError as e:
        if e.code != 3:
            raise
    if rl.is_item_key(name_or_key):
        raise ZotError(3, f"no collection with key or name '{name_or_key}'; refusing to make a folder named like a key")
    return None


def list_notes_in(cfg, col: str) -> list[dict]:
    """The folder's reading-list notes, oldest first (dateAdded, then key): the plugin reads the first."""
    rows = get_json(cfg, f"/api/users/0/collections/{col}/items/top", what="collection items")
    notes = [e for e in rows if e["data"].get("itemType") == "note" and not e["data"].get("deleted")
             and any(t.get("tag") == rl.READING_LIST_TAG for t in e["data"].get("tags", []))]
    return sorted(notes, key=lambda e: (e["data"].get("dateAdded", ""), e["key"]))


def folder_list_notes(cfg) -> list[dict]:
    """Every My Library list note that is its folder's list note (the oldest there), with that folder.
    One row per note: a note in several folders takes the first by sorted key that it is the list note
    of. Folders in the trash do not count."""
    notes = get_json(cfg, "/api/users/0/items", {"tag": rl.READING_LIST_TAG, "itemType": "note"}, "list notes")
    live = {c["key"] for c in get_json(cfg, "/api/users/0/collections", what="collections")
            if not c["data"].get("deleted")}
    out = []
    for e in notes:
        d = e["data"]
        if d.get("deleted") or d.get("parentItem"):
            continue
        for col in sorted(c for c in d.get("collections", []) if c in live):
            chosen = list_notes_in(cfg, col)
            if chosen and chosen[0]["key"] == e["key"]:
                out.append({"entry": chosen[0], "collection": col})
                break
    return out


def find_queue(cfg, listed: list[dict] | None = None) -> dict:
    """{"queue": {"entry", "collection"} | None, "duplicates": [note key]}, by the format's queue rule."""
    listed = folder_list_notes(cfg) if listed is None else listed
    pick = rl.pick_queue([{"key": n["entry"]["key"], "dateAdded": n["entry"]["data"].get("dateAdded", ""),
                           "library": {"kind": "user"},
                           "tags": [t.get("tag") for t in n["entry"]["data"].get("tags", [])]} for n in listed])
    queue = next((n for n in listed if n["entry"]["key"] == pick["queue"]), None)
    return {"queue": queue, "duplicates": pick["duplicates"]}


def unfile(cfg, headers: dict, entry: dict, col: str, what: str) -> None:
    d = entry["data"]
    after = patch_item(cfg, headers, d["key"], entry["version"],
                       {"collections": [c for c in d.get("collections", []) if c != col]}, what)
    if col in after.get("collections", []):
        raise ZotError(1, f"{what}: re-read of {d['key']} still shows the collection")


def step_label(entry: dict) -> str:
    """The plugin's link text: creator summary, year, title (or "Untitled"), empty parts left out."""
    d, meta = entry["data"], entry.get("meta") or {}
    creator = meta.get("creatorSummary")
    if creator is None:
        first = next((c for c in d.get("creators") or [] if c.get("creatorType") == "author"), {})
        creator = first.get("lastName") or first.get("name") or ""
    year = (meta.get("parsedDate") or "")[:4]
    year = year if re.fullmatch(r"\d{4}", year, re.ASCII) and year != "0000" else ""
    title = (d.get("title") or "").strip() or "Untitled"
    return ", ".join(p for p in (creator.strip(), year, title) if p)


def create_collection(cfg, headers: dict, name: str) -> str:
    [key] = post_objects(cfg, headers, "collections", [{"name": name, "parentCollection": False}],
                         "reading-list: create collection")
    c = get_json(cfg, f"/api/users/0/collections/{key}", what=f"re-read collection {key}")
    if (c["data"].get("name") or "").strip() != name.strip():
        raise ZotError(1, f"reading-list: re-read of collection {key} shows name {c['data'].get('name')!r}")
    return key


def doc_differences(wrote: dict, read: dict) -> list[str]:
    out = []
    if wrote["topic"] != read["topic"]:
        out.append(f"topic: wrote {wrote['topic']!r}, read {read['topic']!r}")
    for n, (w, r) in enumerate(zip(wrote["steps"], read["steps"]), 1):
        if w != r:
            out.append(f"step {n}: wrote {w}, read {r}")
            break
    if len(wrote["steps"]) != len(read["steps"]):
        out.append(f"wrote {len(wrote['steps'])} steps, read {len(read['steps'])}")
    return out


def verify_list_note(cfg, key: str, col: str, doc: dict) -> None:
    """Never trust the write: the stored note must parse back to exactly the doc written."""
    d = get_json(cfg, f"/api/users/0/items/{key}", what=f"re-read note {key}")["data"]
    problems = []
    if not any(t.get("tag") == rl.READING_LIST_TAG for t in d.get("tags", [])):
        problems.append(f"tag {rl.READING_LIST_TAG} missing")
    if col not in d.get("collections", []):
        problems.append(f"not in collection {col}")
    parsed = rl.parse_reading_list(d.get("note") or "")
    if not parsed["ok"]:
        problems.append(f"its data block does not parse ({parsed['reason']})")
    else:
        problems += doc_differences(doc, parsed["value"])
    if problems:
        raise ZotError(1, f"reading-list: note {key} was written but its re-read differs: " + "; ".join(problems))


READING_LIST_HELP = """Write a reading list into a folder: the note Meristema Reading shows as the folder's
steps (format: zotero-meristema-reading, fixtures/README.md). Guard chain first; then
every step is checked (a key must be a regular item; a DOI not in Zotero is fetched
from doi.org) before anything is written. Missing papers are added, every paper is
filed into the folder (made top-level if absent), the note is written with tag
meristema-reading-list, and the re-read note must parse back to exactly what was
written. A repeated paper keeps its first place.

A folder that already holds a list note is refused (exit 2) unless --replace, which
rewrites its oldest list note (by date added, then key) and leaves any others.

--queue writes My Library's reading queue: the list whose note also carries the tag
meristema-reading-queue (the oldest such list note is the queue). Topic and folder
default to "Reading queue"; with an existing queue, --replace is required, keeps its
topic and folder unless given, and refuses a --collection other than the queue's.
Every --queue write takes the papers not in the steps out of the queue's folder (and
only that folder), so the folder holds exactly the steps. The first queue is refused (exit 2) in a folder that
holds papers not in the steps or a topic list note, before anything is written.

Your own library only (/api/users/0); groups are out of scope.
"""


def cmd_reading_list(cfg, args) -> dict:
    queue_mode = bool(args.queue)
    if not queue_mode and not (args.topic and args.collection):
        raise ZotError(1, "--topic and --collection are required (or pass --queue)")
    if args.topic is not None and not args.topic.strip():
        raise ZotError(1, "--topic must not be blank")
    if args.collection is not None and not args.collection.strip():
        raise ZotError(1, "--collection must not be blank")
    headers = write_headers(cfg)  # the guard chain runs before any read that decides what to write
    queue = find_queue(cfg)["queue"] if queue_mode else None
    if queue and not args.replace:
        raise ZotError(2, f"My Library already has a reading queue: note {queue['entry']['key']} in collection "
                          f"{queue['collection']}; pass --replace to rewrite it")
    topic = args.topic
    steps = load_steps(args.steps)
    warnings: list[str] = []
    # Read phase: everything that can fail is checked before the first write.
    if queue:
        col = queue["collection"]
        if args.collection and find_folder(cfg, args.collection.strip()) != col:
            raise ZotError(2, f"the reading queue is in collection {col}; leave --collection out or name that one")
    else:
        col = find_folder(cfg, (args.collection or "Reading queue").strip())
    old_notes = list_notes_in(cfg, col) if col else []
    if queue_mode and not queue and old_notes:
        raise ZotError(2, f"collection {col} already holds reading list note {old_notes[0]['key']}; the first queue "
                          f"is not made from a topic list. Tag that note {rl.READING_QUEUE_TAG} by hand in Zotero, "
                          f"or choose another folder")
    if old_notes:
        oldest = old_notes[0]["key"]
        existing = rl.parse_reading_list(old_notes[0]["data"].get("note") or "")
        if not existing["ok"]:  # not a list, so never rewritten, --replace or not
            raise ZotError(2, f"collection {col}: note {oldest} is tagged {rl.READING_LIST_TAG} but is not a readable "
                              f"list ({existing['reason']}); readers say so and never rewrite it. "
                              f"Fix or remove the note in Zotero")
        if not args.replace:
            n = len(existing["value"]["steps"])
            raise ZotError(2, f"collection {col} already holds reading list note {oldest}, a readable list of "
                              f"{n} step{'' if n == 1 else 's'}; pass --replace to rewrite it")
    if topic is None:
        topic = existing["value"]["topic"] if old_notes else "Reading queue"
    papers: dict[str, dict] = {}           # key → entry, for existing papers
    for s in steps:
        if "key" in s and s["key"] not in papers:
            papers[s["key"]] = read_paper(cfg, s["key"])
    new_items: dict[str, dict] = {}        # doi → Zotero item JSON, for papers to add
    refs: list[str] = []                   # per step: an item key, or "doi:<doi>" for a paper to add
    for s in steps:
        if "key" in s:
            refs.append(s["key"])
            continue
        hits = sorted((e for e in find_doi(cfg, s["doi"]) if is_paper(e["data"])),
                      key=lambda e: (e["data"].get("dateAdded", ""), e["key"]))
        if len(hits) > 1:
            warnings.append(f"DOI {s['doi']} matches {[e['key'] for e in hits]}; using {hits[0]['key']}")
        if hits:
            papers.setdefault(hits[0]["key"], hits[0])
            refs.append(hits[0]["key"])
        else:
            if s["doi"] not in new_items:
                new_items[s["doi"]] = csl_to_zotero(fetch_csl(s["doi"]))
            refs.append(f"doi:{s['doi']}")
    first: dict[str, int] = {}
    dropped = []
    for n, ref in enumerate(refs, 1):
        if ref in first:
            dropped.append(f"step {n} (= step {first[ref]})")
        else:
            first[ref] = n
    if dropped:
        warnings.append("repeated papers keep their first place; dropped " + ", ".join(dropped))
    if queue_mode and not queue and col:
        wanted_keys = {ref for ref in refs if not ref.startswith("doi:")}
        strays = [e for e in get_json(cfg, f"/api/users/0/collections/{col}/items/top", what="queue folder")
                  if is_paper(e["data"]) and e["key"] not in wanted_keys]
        if strays:
            names = "; ".join(f"{e['key']} {(e['data'].get('title') or 'Untitled')!r}" for e in strays)
            raise ZotError(2, f"collection {col} already holds papers that are not in the steps: {names}. A queue "
                              f"folder holds exactly its steps: take them out of the folder in Zotero, or add "
                              f"them as steps")
    # Write phase.
    created = col is None
    if created:
        col = create_collection(cfg, headers, (args.collection or "Reading queue").strip())
    added: dict[str, str] = {}
    dois = list(new_items)
    for i in range(0, len(dois), 50):
        chunk = [{**new_items[doi], "collections": [col]} for doi in dois[i:i + 50]]
        added.update(zip(dois[i:i + 50], post_items(cfg, headers, chunk, "reading-list: add papers")))
    filed = [key for key, e in papers.items() if file_into(cfg, headers, e, col, "reading-list: file paper") is not None]
    for key in added.values():
        papers[key] = get_json(cfg, f"/api/users/0/items/{key}", what=f"re-read {key}")
    keys = [added[ref[4:]] if ref.startswith("doi:") else ref for ref in first]
    doc = {"version": 1, "topic": topic,
           "steps": [{"key": key, "why": steps[first[ref] - 1]["why"]} for key, ref in zip(keys, first)]}
    labels = {key: step_label(papers[key]) for key in keys}
    html = rl.write_reading_list(doc, labels.__getitem__, {"kind": "user"})
    if old_notes:
        note = old_notes[0]["key"]
        # In queue mode an existing note is the queue's own, so it already has both tags.
        patch_item(cfg, headers, note, old_notes[0]["version"], {"note": html}, "reading-list: rewrite note")
        if len(old_notes) > 1:
            warnings.append(f"left {[e['key'] for e in old_notes[1:]]} alone: readers ignore list notes after the oldest")
    else:
        [note] = post_items(cfg, headers, [{"itemType": "note", "note": html,
                                            "tags": [{"tag": rl.READING_LIST_TAG}]
                                            + ([{"tag": rl.READING_QUEUE_TAG}] if queue_mode else []),
                                            "collections": [col]}], "reading-list: write note")
    verify_list_note(cfg, note, col, doc)
    unfiled: list[str] = []
    if queue_mode:
        wanted = set(keys)
        for e in get_json(cfg, f"/api/users/0/collections/{col}/items/top", what="queue folder"):
            if is_paper(e["data"]) and e["key"] not in wanted:
                unfile(cfg, headers, e, col, "reading-list: unfile from the queue")
                unfiled.append(e["key"])
        d = get_json(cfg, f"/api/users/0/items/{note}", what=f"re-read note {note}")["data"]
        if not any(t.get("tag") == rl.READING_QUEUE_TAG for t in d.get("tags", [])):
            raise ZotError(1, f"reading-list: note {note} was written without tag {rl.READING_QUEUE_TAG}")
        held = {e["key"] for e in get_json(cfg, f"/api/users/0/collections/{col}/items/top", what="queue folder")
                if is_paper(e["data"])}
        if held != wanted:
            raise ZotError(1, f"reading-list: the queue folder holds {sorted(held)}, not the steps {sorted(wanted)}")
    return {"ok": True, "note": note, "collection": col, "collectionCreated": created, "replaced": bool(old_notes),
            "steps": doc["steps"], "added": list(added.values()), "filed": filed, "warnings": warnings,
            "queue": queue_mode, "unfiled": unfiled}


READING_OVERVIEW_HELP = """Read only. Every Meristema Reading list in My Library (groups are out of scope): its steps
in order with paper id, title, why and read state, and its next up (first Reading step,
else first Unread). Marks the queue (isQueue), gives the queue's steps their source lists
(the other lists whose folder holds the paper), and lists duplicate queue notes. Read it
before proposing what to read next.
"""


def read_states(cfg) -> dict:
    """My Library's read state: every readable state note merged; unreadable ones are skipped."""
    doc = {"version": 1, "states": {}}
    notes = get_json(cfg, "/api/users/0/items", {"tag": rl.READ_STATE_TAG, "itemType": "note"}, "state notes")
    for e in notes:
        if e["data"].get("deleted") or e["data"].get("parentItem"):
            continue
        parsed = rl.parse_read_state(e["data"].get("note") or "")
        if parsed["ok"]:
            doc = rl.merge_read_states(doc, parsed["value"])
    return doc


def cmd_reading_overview(cfg, args) -> dict:
    listed = folder_list_notes(cfg)
    queue = find_queue(cfg, listed)
    queue_note = queue["queue"]["entry"]["key"] if queue["queue"] else None
    states = read_states(cfg)
    names = {c["key"]: c["data"]["name"] for c in get_json(cfg, "/api/users/0/collections", what="collections")}
    lists = []
    for n in listed:
        entry, col = n["entry"], n["collection"]
        parsed = rl.parse_reading_list(entry["data"].get("note") or "")
        if not parsed["ok"]:  # unreadable: still listed, with no steps, as the plugin does
            lists.append({"entry": entry, "col": col, "topic": "", "by_key": {}, "steps": [], "papers": []})
            continue
        papers = [e for e in get_json(cfg, f"/api/users/0/collections/{col}/items/top", what="folder items")
                  if is_paper(e["data"])]
        by_key = {e["key"]: e["data"] for e in papers}
        resolved = rl.resolve_reading_list(parsed["value"], [{"key": k, "title": d.get("title") or ""}
                                                             for k, d in by_key.items()])
        lists.append({"entry": entry, "col": col, "topic": parsed["value"]["topic"], "by_key": by_key,
                      "steps": resolved["steps"], "papers": list(by_key)})
    sources = {}
    q = next((l for l in lists if l["entry"]["key"] == queue_note), None) if queue_note else None
    if q:
        sources = rl.source_lists(queue_note, [st["key"] for st in q["steps"]],
                                  [{"note": l["entry"]["key"], "topic": l["topic"], "papers": l["papers"]}
                                   for l in lists])
    out = []
    for l in lists:
        is_queue = l["entry"]["key"] == queue_note

        def pid(key, l=l):
            return rl.paper_id({"doi": normalize_doi(l["by_key"][key].get("DOI") or "") or None,
                                "library": {"kind": "user"}, "key": key})

        steps = [{"key": st["key"], "paper": pid(st["key"]), "title": l["by_key"][st["key"]].get("title") or "",
                  "why": st["why"], "state": rl.state_of(states, pid(st["key"])),
                  "sourceLists": sources.get(st["key"], []) if is_queue else []} for st in l["steps"]]
        by_step = {st["key"]: st["state"] for st in steps}
        out.append({"note": l["entry"]["key"], "library": "user", "topic": l["topic"],
                    "folder": {"key": l["col"], "name": names.get(l["col"], "")}, "isQueue": is_queue,
                    "nextUp": rl.next_up([st["key"] for st in steps], by_step.__getitem__), "steps": steps})
    return {"version": 1, "queue": queue_note, "duplicateQueues": queue["duplicates"], "lists": out}


# --- main -------------------------------------------------------------------

def pretty(result: dict) -> None:
    for k in ("items", "collections", "annotations", "notes", "children"):
        rows = result.get(k)
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            cols = [c for c in rows[0] if not isinstance(rows[0][c], (list, dict))]
            width = {c: min(60, max(len(c), *(len(str(r.get(c, ""))) for r in rows))) for c in cols}
            print("  ".join(c.ljust(width[c]) for c in cols))
            for r in rows:
                print("  ".join(str(r.get(c, "")).replace("\n", " ")[:width[c]].ljust(width[c]) for c in cols))
            return
    print(json.dumps(result, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zot.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pretty", action="store_true", help="render list results as a table")
    sub = p.add_subparsers(dest="verb", required=True)
    sub.add_parser("doctor", help="Zotero up, server ID, local API on, data-dir guard, key valid").set_defaults(func=cmd_doctor)
    s = sub.add_parser("search", help="title/creator/year search; --everything for all fields")
    s.add_argument("query")
    s.add_argument("--everything", action="store_true")
    s.add_argument("--limit", type=int, default=50)
    s.set_defaults(func=cmd_search)
    d = sub.add_parser("doi", help="exact DOI lookup; exit 3 when absent")
    d.add_argument("doi")
    d.set_defaults(func=cmd_doi)
    i = sub.add_parser("item", help="item + children")
    i.add_argument("key")
    i.set_defaults(func=cmd_item)
    sub.add_parser("collections", help="collection tree with counts").set_defaults(func=cmd_collections)
    c = sub.add_parser("collection", help="top-level items of a collection (name or key)")
    c.add_argument("name")
    c.add_argument("--limit", type=int, default=100)
    c.set_defaults(func=cmd_collection)
    a = sub.add_parser("annotations", help="PDF annotations of an item in page order")
    a.add_argument("key")
    a.set_defaults(func=cmd_annotations)
    n = sub.add_parser("notes", help="child notes, HTML stripped")
    n.add_argument("key")
    n.set_defaults(func=cmd_notes)
    sub.add_parser("authorize", help="get a local API key (Zotero shows Allow / Always Allow / Deny)").set_defaults(func=cmd_authorize)
    f = sub.add_parser("file", help="local path of the item's PDF")
    f.add_argument("key")
    f.set_defaults(func=cmd_file)
    ad = sub.add_parser("add", help="create item(s) from Zotero item JSON (object or array)")
    ad.add_argument("--json", required=True, help="file with Zotero item JSON")
    ad.add_argument("--collection", help="collection name or key to file into")
    ad.add_argument("--tags", help="comma-separated tags to add")
    ad.set_defaults(func=cmd_add)
    t = sub.add_parser("tag", help="add tags to an item")
    t.add_argument("key")
    t.add_argument("tags", nargs="+")
    t.set_defaults(func=cmd_tag)
    fi = sub.add_parser("file-into", help="add an item to a collection (name or key)")
    fi.add_argument("key")
    fi.add_argument("collection")
    fi.set_defaults(func=cmd_file_into)
    fd = sub.add_parser("from-doi", help="Zotero item JSON from a DOI (doi.org content negotiation)")
    fd.add_argument("doi")
    fd.set_defaults(func=cmd_from_doi)
    at = sub.add_parser("attach", help="attach a file to an item (imported_file + upload + md5 check)")
    at.add_argument("key")
    at.add_argument("file")
    at.add_argument("--title", help="attachment title (default: file name)")
    at.set_defaults(func=cmd_attach)
    rd = sub.add_parser("reading-list", help="write a folder's Meristema Reading list note from steps.json",
                        formatter_class=argparse.RawDescriptionHelpFormatter, description=READING_LIST_HELP)
    rd.add_argument("--topic", help="the list's topic (its note's heading); with --queue defaults to \"Reading queue\"")
    rd.add_argument("--collection", help="folder name or key; a missing name is made, top-level; "
                                         "with --queue defaults to \"Reading queue\"")
    rd.add_argument("--steps", required=True, help='JSON array of {"doi" | "key", "why"}, in reading order')
    rd.add_argument("--replace", action="store_true", help="rewrite the folder's existing list note (the oldest)")
    rd.add_argument("--queue", action="store_true",
                    help="write My Library's reading queue (tag meristema-reading-queue); "
                         "its folder then holds exactly the steps")
    rd.set_defaults(func=cmd_reading_list)
    ov = sub.add_parser("reading-overview", help="every Meristema Reading list with read states, next up and the queue",
                        formatter_class=argparse.RawDescriptionHelpFormatter, description=READING_OVERVIEW_HELP)
    ov.set_defaults(func=cmd_reading_overview)
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    _notes.clear()
    try:
        result = args.func(load_config(), args)
    except ZotError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return e.code
    except Exception as e:  # the contract is one JSON object on stdout, never a traceback
        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 1
    code = result.pop("_exit", 0)
    if _notes and isinstance(result, dict):
        result["warnings"] = list(result.get("warnings") or []) + _notes
    if args.pretty:
        pretty(result)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    if code:
        return code
    return 0 if result.get("ok", True) else 2


if __name__ == "__main__":
    sys.exit(main())
