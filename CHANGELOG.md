# Changelog

## 1.16.0 — 2026-12-08

`writing-thesis`: Review reports are readable without the chapter open. Each finding quotes its passage whole with line numbers, states the problem in the author's terms, proposes a change and, when the decision is the author's, ends with one question; findings are grouped by the decision they ask for (what the chapter is about, claims, literature, clean-up), and the nine-column table follows as the index. Drafting is no longer declined: until the Draft stage passes its eval, `reference/draft-provisional.md` drafts only from the chapter's notes, writes model inferences and unstated details as visible `[model inference: …]` placeholders, marks each paragraph `ai:draft` and ends with a claims table. Evals: a second holdout set (recall 0.91, labels 0.93; its clean control failed for both the old and the new format, see `results/2026-12-07-holdout2-gate.md`), a Codex-reviewed second clean control, and a drafting smoke test.

## 1.15.0 — 2026-12-07

New `writing-thesis` in `skills/research/`, stage 1: Review mode. It reads the prose above a chapter's separator heading (default `## Infrastructure`) and reports findings top-down — chapter claim, sections, paragraphs, notebook residue, AI-prose tells — each with a severity, a layer (intellectual, editorial, linguistic) and a proposed operation; intellectual findings are always left to the author, and Review writes nothing. `scripts/lint.py` (stdlib) checks citation form (`[@zot:KEY]`), dates and process narration, third-person self-reference, voice and British spelling against a style sheet's flow-style YAML frontmatter, and counts `ai:` provenance markers without treating them as findings. The AI-tells reference adapts blader/humanizer (MIT, `a32f244`) for academic text. Evals: six synthetic chapters with 25 planted defects and an already-clean control, run with `claude -p` against a no-skill baseline. Edit and Draft follow in later releases.

## 1.14.0 — 2026-11-28

New `searching-literature` in `skills/research/`: literature discovery across OpenAlex and Semantic Scholar. `scripts/lit.py` (stdlib) runs keyword search with reciprocal rank fusion, one-hop references and citations (`refs`, `cites --sort cited|recent`, `snowball`), and `published`, which confirms a preprint's version of record only on the OpenAlex location that carries that DOI. Dedup merges on shared identifiers first, then only on equal titles with the same first author within a year; conflicting identifiers never merge. Every result carries per-provider status, `partial`, `incomplete` and the `--limit` cut, so a failed lookup is never reported as a negative. Optional Zotero presence check through using-zotero, which never starts Zotero. Keys (`OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`) travel in headers only.

## 1.13.0 — 2026-11-16

`using-zotero` reads Meristema Reading's reading overview and writes its queue. `scripts/reading_list.py` ports the read state and the queue rule and passes every shared fixture (`zotero-meristema-reading/fixtures`). `zot.py reading-list --queue --steps steps.json [--replace]` writes My Library's queue (tag `meristema-reading-queue`; its folder then holds exactly the steps). New read verb `zot.py reading-overview`: every list with its steps, read states, next up and source lists, the queue and any duplicate queue notes. Read state is never written.

## 1.12.0 — 2026-11-07

`using-zotero` writes reading lists for Meristema Reading. `scripts/reading_list.py` (stdlib) ports the list half of the plugin's note format and passes every list and list-write case of its shared fixtures (`zotero-meristema-reading/fixtures`). New verb `zot.py reading-list --topic T --collection C --steps steps.json [--replace]`: every step (`{"doi" | "key", "why"}`) is checked before the first write, absent DOIs are added from doi.org, papers are filed into the folder (made if absent), and the note must parse back to exactly what was written. A folder that already holds a list exits 2 unless `--replace`, which rewrites the oldest list note. User library only. A list note that does not parse (unknown version, bad JSON) is never rewritten, even with `--replace` (exit 2); step DOIs are normalised with the plugin's `normalizeDOI` rule; the label fallback names primary creators only.

## 1.11.0 — 2026-10-30

New `skills/research/` category with `citing-sources`: a gate on every citation the agent writes, in any task. `scripts/cite.py` (stdlib) looks a work up by DOI, arXiv ID or author + year in Crossref, arXiv and OpenAlex and prints the record, a full citation and a short form, all with links taken from the record. After each lookup it lists the first author's other works within a year (`SIBLINGS`, top 5 by title overlap), the case that once merged two 2023 Pastrana papers into a nonexistent one. Paired with a short rule in the global CLAUDE.md, which is what makes it fire in casual answers; evals in `evals/` compare six merge-tempting prompts before and after.

## 1.10.0 — 2026-10-30

New `skills/bim/` category with `converting-rhino-to-ifc4`: a non-BIM Rhino .3dm to IFC4 (or IFC4X3_ADD2), with the agent, not a keyword table, deciding the classes. `scripts/rhino2ifc.py` runs offline on rhino3dm + ifcopenshell. `inventory` summarises each layer and block (counts, sizes, slenderness, elevations, and a form label from the principal extents: linear, plate or bulky, and their orientation) and splits a layer that mixes forms into clusters. The agent writes `mapping.json` with a class, confidence and rationale per key, and asks the user only about medium- and low-confidence ones. `convert` refuses invalid classes or PredefinedTypes per schema before writing, merges big layers, explodes nested blocks to world space, and writes colours (from the Rhino render material with its transparency, else the display colour), optional storeys (detected from floor slabs, or given), LV95/EPSG georeference, true north, an anonymous header and a `Pset_RhinoSource` of layer path and Rhino GUIDs per element. `validate` runs the schema check. Objects without a cached render mesh stop the run (exit 3) instead of vanishing. Generalised from the hand-written export of the HIL pilot model, which serves as the acceptance case (19,003 objects: 6 s inventory, 7 s convert).

## 1.9.0 — 2026-09-05

New `skills/zotero/` category with `using-zotero`: a stdlib-Python client for Zotero's local HTTP API (Zotero 7–10) that reads and **writes** a library without zotero.org — search, exact DOI lookup (including `extra: DOI:`), collections, PDF annotations and notes, `from-doi` (doi.org CSL-JSON → Zotero item JSON with type-aware field mapping), `add`, `attach` (imported-file child + the three-phase upload, md5 verified on re-read), `tag`, `file-into`. Every write runs a guard chain first: Zotero up, server ID, local API enabled, a **data-directory guard** that catches a plugin development profile serving a copy of the library on the same port with the same server ID, and a remembered API key (`authorize` opens Zotero's Allow dialog; single-use keys are detected and never burnt by a probe). Tested against an in-process fake of the local API; protocol notes in `reference/local-api.md`.

## 1.8.0 — 2026-08-24

New `skills/computational-design/` category — host-agnostic design strategies, where the skill is a *specification* plus worked host recipes rather than an API guide — opening with `agent-based-modeling`: agent relaxation on doubly-curved surfaces into near-hexagonal tangent-plane-intersection plate shells, in the ICD Stuttgart / Landesgartenschau / BUGA lineage. Ships the normative `references/algorithm.md`, a plain-C# core any host wraps in six `ISurfaceHost` methods, an annotated bibliography with DOIs, and three host recipes: Grasshopper via Cordyceps, a console harness for tuning, and a **Python/COMPAS host that carries plates through `compas_timber` solids to BTLx**. That third host shares no code with the C# core and was written from the specification rather than ported from it, which is what makes the two agreeing evidence.

The skill's spine is a four-class rule for acceptance numbers — invariant, banded statistic, identity, not-portable — and the discipline of asking which class a number is *before* asserting it. It exists because the specification shipped three numbers that a correct implementation fails, each surviving review because nobody ran it against the reference. Also documents why bow-tie plates on saddles are forced by the Dupin indicatrix rather than a bug, why a developable cylinder produces the best-looking and most worthless numbers of any test surface, and why a tangent-plane-intersection ring is planar only where its solve succeeded — so planarisation before fabrication is mandatory, not a refinement.

## 1.7.0 — 2026-08-21

Completes the web-quality-audit family: `auditing-security-headers` (check-headers.mjs — CSP quality, HSTS, cookie flags, mixed content, SRI, exposed dotfiles, http→https, security.txt, plus pnpm-audit/secrets guidance), `auditing-seo-and-social` (check-seo.mjs — sitemap-driven sampling for canonicals, OG/Twitter cards, JSON-LD, hreflang, link rot, soft-404s, locale-aware) and `auditing-content-integrity` (check-content.mjs — repo-tree audit for locale parity, placeholder translations, frontmatter drift, house style, export freshness). All zero-dep `node:test`-covered scripts emitting the shared findings contract; every SKILL.md RED/GREEN-verified and every checker validated on live sites / the real portfolio tree. The hub's dimension table now lists all five sub-skills as shipped. Also syncs `marketplace.json` (stale at 1.4.0) with the plugin version.

## 1.6.0 — 2026-08-19

New `skills/git/` category with `preparing-pull-request` (moved in from a private `pre-pr-ritual` skill and generalised): the pre-PR discipline for repositories you don't own, on GitHub (`gh`) or GitLab (`glab`). Re-verify against fresh main, trace the defect's origin (blame → commit → PR → issue: leftover, reintroduction, or deliberate), sweep the upstream tracker for duplicates and in-flight PRs on the same files, test every claim the PR body will make (red-then-green regression test), then stop for the user's go.

## 1.5.0 — 2026-08-19

Promotes `working-with-btlx` (formerly `btlx`, in `in-progress/`) to a new `skills/timber/` category: the design2machine BTLx timber-CNC exchange format, with a parameter reference generated from the XSD per processing, reference sides / `ReferencePlaneID`, schema version history and validation, and the XSD→markdown generator. Renamed to match the task-naming pattern of the other skills.

## 1.4.0 — 2026-08-18

Ships the first two skills of the web-quality-audit family under `skills/web/`: `auditing-website-quality` (hub: sub-skill sweep → shared findings contract → dated scorecard with severity÷effort ranking → approval gate; `scripts/aggregate.mjs`, `templates/scorecard.md`) and `auditing-agent-readiness` (zero-dep checker for llms.txt per locale, `.md` variants + `Accept: text/markdown`, robots AI rules + AI-UA blocking, `.well-known` api-catalog / mcp.json / agent-skills, live MCP handshake, DNS-AID; `node:test` fixtures). `optimizing-web-performance` gains an "Under the hub" note. Remaining sub-skills (security-headers, seo-and-social, content-integrity) are planned in the spec.

## 1.3.0 — 2026-08-18

Repo rescope: `daniel-locatelli/skills` is now the single home for all public skills, not only AEC. New `skills/web/` category with `optimizing-web-performance` (Lighthouse loop + `lh-summary.mjs`, moved in from `~/.claude/skills`). Design spec for the upcoming `auditing-website-quality` hub + sub-skills in `docs/superpowers/specs/`.

## 1.2.0 — 2026-07-10

Added `using-cordyceps` under `skills/grasshopper/`, migrated from its standalone repo. Unlike `creating-grasshopper-plugin` (which builds compiled `.gha` plugins), this skill drives a *running* Grasshopper/Rhino session through the [Cordyceps](https://github.com/brookstalley/cordyceps) MCP server — placing and wiring canvas components, configuring C#/Python script components, baking, rendering, and the safe-launch ritual that avoids Grasshopper's data-recovery prompt. Ships `launch-cordyceps.ps1` and a canonical `bootstrap.gh`.

## 1.1.0 — 2026-07-09

Categories are now the host application, not the discipline: `skills/aec/` split into `skills/revit/` and `skills/grasshopper/`. The path now says which platform a skill targets even when its name doesn't — making room for upcoming skills like the MCP-driven test loops for Grasshopper and Revit. Skill names and content are unchanged; installs by skill name are unaffected.

## 1.0.0 — 2026-07-08

Initial consolidated release. Skills migrated from their standalone GitLab repos:

- `creating-revit-plugin` (renamed from `create-revit-plugin` to match the gerund naming of the other skills) — from [gitlab.com/daniellocatelli/creating-revit-plugin](https://gitlab.com/daniellocatelli/creating-revit-plugin). Covers Revit 2027 (.NET 10) and 2025/2026 (.NET 8); includes a buildable Revit 2027 scaffold in `template/`.
- `creating-grasshopper-plugin` — from [gitlab.com/daniellocatelli/creating-grasshopper-plugin](https://gitlab.com/daniellocatelli/creating-grasshopper-plugin) (was v1.0.0 there). Compiled `.gha` for Rhino 8.
