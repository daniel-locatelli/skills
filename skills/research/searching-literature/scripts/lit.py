#!/usr/bin/env python3
"""Find papers in OpenAlex and Semantic Scholar: search, references, citations, published version.

  lit.py search "<query>" [--limit 25] [--from-year Y]
  lit.py refs <seed> [--limit 25] [--from-year Y]
  lit.py cites <seed> [--limit 25] [--from-year Y] [--sort cited|recent]
  lit.py snowball <seed> [--limit 25] [--from-year Y]
  lit.py published <arxiv-seed>
  common: --no-zotero, --table

Rows are discovery results, not verified citations. Exit 0 with JSON (or a table);
1 with "lookup failed: <reason>" on stderr; 2 on bad input.
Optional env, set by the user: OPENALEX_API_KEY, SEMANTIC_SCHOLAR_API_KEY.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # siblings import even under python -I

import lit_providers as prov  # noqa: E402
import lit_rank  # noqa: E402
import lit_zotero  # noqa: E402
from lit_ids import BadInput, parse_seed  # noqa: E402
from lit_merge import dedup  # noqa: E402
from lit_net import Budget, Http, LookupFailed, ProviderError  # noqa: E402
from lit_providers import Outcome  # noqa: E402
from lit_work import PROVIDERS, from_openalex, from_semantic_scholar  # noqa: E402

SCHEMA_VERSION = 1
NOTE = "Discovery results, not verified citations. Look each up with citing-sources before citing it."
NOT_ANSWERED = ("partial", "failed", "refused")


def make_http() -> Http:
    return Http(Budget())


def incomplete(outcomes: dict) -> dict:
    reasons = []
    for p, o in outcomes.items():
        if o.status in NOT_ANSWERED:
            reasons.append(f"{p}: {o.status}" + (f" ({o.reason})" if o.reason else ""))
        if o.reported_total is not None and o.reported_total > o.fetched:
            reasons.append(f"{p}: {o.reported_total} reported, {o.fetched} fetched")
        elif o.more:
            reasons.append(f"{p}: further results not fetched")
        reasons.extend(o.notes)
    return {"value": bool(reasons), "reasons": reasons}


def outcome_detail(outcomes: dict, prefix: str = "") -> str:
    """Per-provider status and fixed reason, e.g. 'openalex refused (HTTP 429)'. Outcome fields only."""
    return "; ".join(f"{prefix}{p} {o.status}" + (f" ({o.reason})" if o.reason else "") for p, o in outcomes.items())


def provider_warnings(outcomes: dict, prefix: str = "") -> list[str]:
    return [f"{prefix}{p}: {o.reason}" for p, o in outcomes.items() if o.status in NOT_ANSWERED and o.reason]


def branch(outcomes: dict, *, from_year, limit, mode, zotero: bool) -> dict:
    """One list: dedup, filter, rank, cut, Zotero. Success is judged on retrieval, before the filter."""
    rows, warnings = dedup([w for o in outcomes.values() for w in o.works])
    rows = lit_rank.rank(lit_rank.filter_year(rows, from_year), mode)
    kept = rows[:limit]
    lit_zotero.enrich(kept, zotero)
    ok = any(o.status == "ok" or (o.status == "partial" and o.works) for o in outcomes.values())
    return {
        "status": "ok" if ok else "failed",
        "providers": {p: o.view() for p, o in outcomes.items()},
        "results": [r.view() for r in kept],
        "partial": any(o.status in NOT_ANSWERED for o in outcomes.values()),
        "incomplete": incomplete(outcomes),
        "cut": {"value": len(rows) > len(kept), "kept": len(kept), "before_cut": len(rows)},
        "_warnings": warnings,
    }


def envelope(command: str, *, query=None, seed=None) -> dict:
    return {"schema_version": SCHEMA_VERSION, "command": command, "query": query, "seed": seed}


def resolve(http, seed) -> tuple[dict, dict]:
    found, failed = {}, {}
    for p, get in (("openalex", lambda: prov.oa_get_work(http, prov.seed_doi(seed))),
                   ("semantic_scholar", lambda: prov.ss_get_paper(http, seed))):
        try:
            found[p] = get()
        except ProviderError as e:
            failed[p] = e
    if not found:
        detail = ", ".join(f"{p}: {e.reason}" for p, e in failed.items())
        raise LookupFailed(f"seed not resolved ({detail})")
    return found, failed


def seed_view(seed, found: dict) -> dict:
    works = []
    if "openalex" in found:
        works.append(from_openalex(found["openalex"], 0))
    if "semantic_scholar" in found:
        w = from_semantic_scholar(found["semantic_scholar"], 0)
        if w:
            works.append(w)
    dois = sorted({d for w in works for d in w.dois} | ({seed.doi} if seed.doi else set()))
    arxiv = seed.arxiv or next((w.arxiv for w in works if w.arxiv), None)
    ids = {"dois": dois, "arxiv": arxiv}
    for p in PROVIDERS:
        ids[p] = sorted({w.pid for w in works if w.provider == p and not w.pid.startswith("~")})
    return {"input": seed.input, "ids": ids, "resolved_by": [p for p in PROVIDERS if p in found]}


def relation(http, kind: str, found: dict, failed: dict, sort: str, from_year) -> dict:
    out = {}
    if "openalex" in found:
        out["openalex"] = (prov.oa_cites(http, found["openalex"], sort, from_year) if kind == "citations"
                           else prov.oa_refs(http, found["openalex"]))
    else:
        out["openalex"] = Outcome(status=failed["openalex"].status, reason=failed["openalex"].reason)
    if "semantic_scholar" in found:
        out["semantic_scholar"] = prov.ss_relations(http, found["semantic_scholar"], kind)
    else:
        e = failed["semantic_scholar"]
        out["semantic_scholar"] = Outcome(status=e.status, reason=e.reason)
    return out


def finish(env: dict, b: dict, outcomes: dict) -> dict:
    warnings = provider_warnings(outcomes) + b.pop("_warnings")
    b.pop("status")
    env.update(b)
    env["warnings"] = warnings
    env["note"] = NOTE
    return env


def cmd_search(a, http) -> dict:
    outs = {"openalex": prov.oa_search(http, a.query, a.from_year),
            "semantic_scholar": prov.ss_search(http, a.query, a.from_year)}
    b = branch(outs, from_year=a.from_year, limit=a.limit, mode="relevance", zotero=not a.no_zotero)
    if b["status"] != "ok":
        raise LookupFailed(f"no provider returned the search ({outcome_detail(outs)})")
    return finish(envelope("search", query=a.query), b, outs)


def _relation_command(a, http, kind: str, command: str) -> dict:
    seed = parse_seed(a.seed)
    found, failed = resolve(http, seed)
    sort = getattr(a, "sort", "cited")
    outs = relation(http, kind, found, failed, sort, a.from_year)
    b = branch(outs, from_year=a.from_year, limit=a.limit, mode=sort, zotero=not a.no_zotero)
    if b["status"] != "ok":
        raise LookupFailed(f"no provider returned the {kind} ({outcome_detail(outs)})")
    return finish(envelope(command, seed=seed_view(seed, found)), b, outs)


def cmd_refs(a, http) -> dict:
    return _relation_command(a, http, "references", "refs")


def cmd_cites(a, http) -> dict:
    return _relation_command(a, http, "citations", "cites")


def cmd_snowball(a, http) -> dict:
    seed = parse_seed(a.seed)
    found, failed = resolve(http, seed)
    env = envelope("snowball", seed=seed_view(seed, found))
    warnings, details = [], []
    for name, kind in (("references", "references"), ("citations", "citations")):
        outs = relation(http, kind, found, failed, "cited", a.from_year)
        b = branch(outs, from_year=a.from_year, limit=a.limit, mode="cited", zotero=not a.no_zotero)
        warnings += provider_warnings(outs, f"{name}: ") + [f"{name}: {w}" for w in b.pop("_warnings")]
        env[name] = b
        details.append(outcome_detail(outs, f"{name}: "))
    if env["references"]["status"] != "ok" and env["citations"]["status"] != "ok":
        raise LookupFailed(f"no provider returned references or citations ({'; '.join(details)})")
    env["warnings"] = warnings
    env["note"] = NOTE
    return env


def cmd_published(a, http) -> dict:
    import lit_published
    seed = parse_seed(a.seed)
    if not seed.arxiv:
        raise BadInput(f"published takes an arXiv ID; {a.seed} is a DOI")
    return lit_published.run(http, seed)


COMMANDS = {"search": cmd_search, "refs": cmd_refs, "cites": cmd_cites, "snowball": cmd_snowball,
            "published": cmd_published}


def limit_arg(s: str) -> int:
    try:
        n = int(s)
    except ValueError:
        raise argparse.ArgumentTypeError("--limit must be a whole number from 1 to 100") from None
    if not 1 <= n <= 100:
        raise argparse.ArgumentTypeError("--limit must be from 1 to 100")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lit.py", description=__doc__.splitlines()[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--no-zotero", action="store_true", help="skip the Zotero presence check")
    common.add_argument("--table", action="store_true", help="print a markdown table instead of JSON")
    lists = argparse.ArgumentParser(add_help=False)
    lists.add_argument("--limit", type=limit_arg, default=25)
    lists.add_argument("--from-year", type=int, default=None)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", parents=[common, lists])
    s.add_argument("query")
    for name in ("refs", "snowball"):
        sub.add_parser(name, parents=[common, lists]).add_argument("seed")
    c = sub.add_parser("cites", parents=[common, lists])
    c.add_argument("seed")
    c.add_argument("--sort", choices=("cited", "recent"), default="cited")
    pub = sub.add_parser("published", parents=[common])
    pub.add_argument("seed")
    return p


def render(out: dict, table: bool) -> str:
    if table:
        import lit_render
        return lit_render.render(out)
    return json.dumps(out, indent=2, ensure_ascii=False)


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        out = COMMANDS[a.cmd](a, make_http())
    except BadInput as e:
        print(str(e), file=sys.stderr)
        return 2
    except LookupFailed as e:
        print(f"lookup failed: {e}", file=sys.stderr)
        return 1
    except Exception as e:   # a programming error: name its type, never its message
        print(f"lookup failed: internal error ({type(e).__name__})", file=sys.stderr)
        return 1
    try:
        text = render(out, a.table)
    except (ImportError, KeyError, TypeError, ValueError, AttributeError):
        print("render failed: unexpected result shape", file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
