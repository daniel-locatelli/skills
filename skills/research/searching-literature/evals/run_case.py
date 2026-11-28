"""Run one lit.py command for an eval: print the table, the request count and the run time."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lit  # noqa: E402
from lit_net import LookupFailed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
http = lit.make_http()
args = lit.build_parser().parse_args(sys.argv[1:] + ["--no-zotero"])
start = time.monotonic()
try:
    print(lit.render(lit.COMMANDS[args.cmd](args, http), True))
except LookupFailed as e:
    print(json.dumps({"lookup failed": str(e)}))
print(f"\nrequests: {http.requests}, seconds: {time.monotonic() - start:.1f}")
