"""--table: markdown for people; same content as the JSON (spec: Output contract, Table mode)."""
from __future__ import annotations

import re

_CTRL = re.compile("[" + chr(0) + "-" + chr(31) + chr(127) + "]")   # C0 controls and DEL


def clean(v) -> str:
    """Provider text on one line, without control characters."""
    return _CTRL.sub("", " ".join(str(v).split()))

HEAD = ["#", "Title", "First author", "Year", "Venue", "Cited by", "Link", "Zotero", "Sources"]
PUB_HEAD = ["DOI", "State", "Venue", "Year", "Source type", "Version", "Named by", "Reason"]


def cell(v) -> str:
    if v is None or v == "":
        return "—"
    text = clean(v)
    bs = chr(92)
    return text.replace(bs, bs + bs).replace("|", bs + "|") if text else "—"


def _table(head, rows) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
           ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]


def _zotero(z) -> str:
    """Only a completed check may say missing; unavailable/skipped keep their own word."""
    status = (z or {}).get("status")
    if status == "present":
        return z.get("key") or "present"
    return "missing" if status == "not_found" else (status or "unknown")


def _branch(b: dict) -> list[str]:
    rows = [[i, r["title"], r["first_author"], r["year"], r["venue"], r["cited_by"], r["link"],
             _zotero(r.get("zotero")), ", ".join(r["sources"])] for i, r in enumerate(b["results"], 1)]
    lines = _table(HEAD, rows) if rows else ["(no results)"]
    provs = ", ".join(f"{p} {v['status']}" + (f" ({v['reason']})" if v.get("reason") else "")
                      for p, v in b["providers"].items())
    lines.append(clean(f"Providers: {provs}"))
    if b.get("partial"):
        lines.append("Partial: at least one provider did not fully answer")
    if b["incomplete"]["value"]:
        lines.append("Incomplete: " + "; ".join(b["incomplete"]["reasons"]))
    if b["cut"]["value"]:
        lines.append(f"Cut: kept {b['cut']['kept']} of {b['cut']['before_cut']}")
    return lines


def render(out: dict) -> str:
    if out["command"] == "published":
        lines = [f"Status: {out['status']}"]
        srcs = ", ".join(f"{p} {s['status']}" + (f" ({s['reason']})" if s.get("reason") else "")
                         for p, s in out["sources"].items())
        lines.append(clean(f"Sources: {srcs}"))
        rows = [[c["doi"], c["state"], c["venue"], c["year"], c["source_type"], c["version"],
                 ", ".join(c["named_by"]), c["reason"]] for c in out["candidates"]]
        lines += _table(PUB_HEAD, rows) if rows else ["(no candidates)"]
    elif out["command"] == "snowball":
        lines = []
        for name in ("references", "citations"):
            b = out[name]
            lines.append(f"## {name.capitalize()}" + ("" if b["status"] == "ok" else f" ({b['status']})"))
            lines += _branch(b)
            lines.append("")
    else:
        lines = _branch(out)
    lines += [clean(f"Warning: {w}") for w in out.get("warnings", [])]
    lines.append(out["note"])
    return "\n".join(lines)
