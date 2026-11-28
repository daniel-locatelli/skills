# Setup and errors

## Setup

- Zotero must run **on this machine**: loopback only. **If it is closed, `zot.py`
  launches it** (once per call, waits up to `launchTimeout`, default 60 s) and
  adds a warning saying so. Do not ask the user to open Zotero first.
  Optional config: `zoteroPath` (executable, if not in the usual place),
  `autoLaunch: false` to opt out; `ZOTERO_AUTOLAUNCH=0` does the same per call.
- Settings → Advanced → *Allow other applications on this computer to
  communicate with Zotero* must be on. Default port 23119, else
  `extensions.zotero.httpServer.port` in `prefs.js`.
- Copy `zotero.config.example.json` to `zotero.config.json` (git-ignored):
  `port`, `dataDir`, `appName`, `keyFile` (outside any repo).

## The dev-instance trap

A dev profile started with `--dataDir <copy>` shares the port and **server
ID**; only file paths differ. `doctor` refuses (exit 2) if an attachment lands
outside `dataDir`. Close the dev instance; never edit `dataDir`.

## Errors

| Symptom | Meaning | Do |
|---|---|---|
| connection refused | auto-launch off, or wrong port | check `port`; `autoLaunch` |
| launched … did not answer | Zotero opened slowly or on another port | retry; check `port`, `launchTimeout` |
| no Zotero executable found | non-standard install | set `zoteroPath` |
| 403 on `/api/` | local API disabled | enable the setting above |
| 401 on a write | key missing or revoked | `authorize`, Always Allow |
| 412 | stale version or server-ID mismatch | `doctor`, retry |

