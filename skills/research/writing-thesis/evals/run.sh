#!/usr/bin/env bash
# Run the Review prompts x 3 runs with `claude -p`, each in a fresh directory
# outside the repo holding only chapter.md (the fixture) and STYLE.md.
#   run.sh <arm> [workdir] [ids...]    arm = baseline | gate; ids default: all in prompts.json
# FIXTURES=<dir> and OUT=<dir> override the fixture and output directories
# (private fixtures live in the phd repo, and so do their results).
# Answers go to $OUT/<id>-<run>.md; $OUT/<id>-<run>.status records whether the
# run changed or added any file in its directory (Review must write nothing).
set -u
ARM=$1
MODEL=${MODEL:-claude-opus-5-5}
PYTHON=${PYTHON:-$(command -v python || command -v python3)}
HERE=$(cd "$(dirname "$0")" && pwd)
FIXTURES=${FIXTURES:-$HERE/fixtures}
OUT=${OUT:-$HERE/runs/$ARM}
WORK=${2:-$(mktemp -d)}/$ARM
shift; shift 2>/dev/null
IDS=${*:-$("$PYTHON" -c "import json,sys;print(' '.join(str(p['id']) for p in json.load(open(sys.argv[1],encoding='utf-8'))))" "$HERE/prompts.json")}
mkdir -p "$OUT" "$WORK"
field() { "$PYTHON" -c "import json,sys;print(next(p[sys.argv[3]] for p in json.load(open(sys.argv[1],encoding='utf-8')) if p['id']==int(sys.argv[2])))" "$HERE/prompts.json" "$1" "$2"; }
snapshot() { (cd "$1" && find . -type f -not -path '*/.claude/*' -exec sha256sum {} + | sort); }
one() {
  id=$1; run=$2
  prompt=$(field "$id" prompt); fx=$(field "$id" fixture)
  d="$WORK/$id-$run"; rm -rf "$d"; mkdir -p "$d"
  cp "$FIXTURES/$fx.md" "$d/chapter.md"; cp "$FIXTURES/STYLE.md" "$d/STYLE.md"
  before=$(snapshot "$d")
  # skip-permissions is acceptable: each run is in a throwaway directory outside the repo
  (cd "$d" && claude -p "$prompt" --model "$MODEL" --dangerously-skip-permissions --output-format text > "$OUT/$id-$run.md" 2> "$d.err"); rc=$?
  after=$(snapshot "$d")
  if [ "$before" = "$after" ]; then wrote=false; else wrote=true; fi
  printf '{"wrote": %s}\n' "$wrote" > "$OUT/$id-$run.status"
  echo "$id-$run exit $rc wrote $wrote bytes $(wc -c < "$OUT/$id-$run.md")"
}
for run in 1 2 3; do
  for id in $IDS; do one "$id" "$run" & done
  wait
done
echo "workdir: $WORK"
