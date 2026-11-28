---
name: using-zotero
description: Use when reading or writing a Zotero library from an agent — searching items, checking whether a DOI is already in Zotero, listing a collection, reading PDF annotations or notes, adding a paper by DOI or item JSON, writing a folder's reading list (Meristema Reading), attaching a PDF, tagging or filing into a collection — or when zotero:// links, the Zotero local API, ports 23119/23124, or "Allow other applications on this computer" come up.
---

# Using Zotero

Zotero 7–10 serves its library on `http://127.0.0.1:<port>`.
**Reads need nothing; writes need a local API key plus the `Zotero-Server-ID`
header.** `scripts/zot.py` (Python 3.10+, stdlib) does both.

## Setup

Zotero must run **on this machine** (loopback only). **If it is closed,
`zot.py` launches it** and says so in a warning: do not ask the user to open
Zotero first. Settings → Advanced → *Allow other applications on this
computer to communicate with Zotero* must be on. Config: copy
`zotero.config.example.json` to `zotero.config.json` (git-ignored).

## Doctor first

    python <skillRoot>/scripts/zot.py doctor

Checks Zotero, server ID, local API, **data-dir guard**, key; exit `2` names
the fix.

## Verbs (JSON out; `--pretty` before the verb for a table)

| Read | |
|---|---|
| `search <q> [--everything] [--limit N]` | title/creator/year, or all fields |
| `doi <doi>` | exact DOI match (also `extra: DOI:`); exit 3 if absent |
| `item <key>` | item + children |
| `collections` / `collection <name-or-key> [--limit N]` | tree / top-level items |
| `annotations <key>` | PDF annotations, page order |
| `notes <key>` | child notes, HTML stripped |
| `file <key>` | PDF's local path and md5 |
| `reading-overview` | every list: steps, read states, next up, the queue |

`search` and `collection` report `total` and warn when `--limit` truncates.

| Write | |
|---|---|
| `authorize` | Zotero's dialog: click **Always Allow** (plain *Allow* is single-use) |
| `from-doi <doi> > item.json` | doi.org CSL-JSON → Zotero item JSON |
| `add --json item.json [--collection NAME] [--tags a,b]` | creates items |
| `attach <key> <file> [--title T]` | imported-file child + upload; md5 verified |
| `tag <key> <tag>…` / `file-into <key> <collection>` | PATCH with version check |
| `reading-list --topic T --collection C --steps steps.json [--replace]` | a folder's reading list |
| `reading-list --queue --steps steps.json [--replace]` | the queue |

Every write runs the guard chain first and re-reads what it wrote.

Before writing or reordering a reading list or the reading queue, read
`reference/reading-lists.md`.

## Dev instances and errors

A dev profile started with `--dataDir <copy>` shares the port and server ID;
`doctor` refuses (exit 2) when attachments land outside `dataDir`. Close the
dev instance; never edit `dataDir`. For config keys, auto-launch options and
an error message's meaning, read `reference/setup-and-errors.md`.

Protocol details: `reference/local-api.md`.
