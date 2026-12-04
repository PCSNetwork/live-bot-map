#!/usr/bin/env bash
# One-shot refresh: regenerate the feed, validate (fail closed), and publish it
# to GitHub Pages unless it is unchanged AND the last publish is < 10 min old.
#
# Required env for publishing: BOT_MAP_GITHUB_TOKEN (see scripts/publish_github.py)
# Optional: BOT_MAP_REPO, BOT_MAP_BRANCH, BOT_MAP_STATE_DIR, BOT_MAP_PUBLISH=0 (dry run)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE="${BOT_MAP_STATE_DIR:-/workspace/live-bot-map-state}"
export BOT_MAP_TZ="${BOT_MAP_TZ:-America/Denver}"
export BOT_MAP_TZ_ABBR="${BOT_MAP_TZ_ABBR:-MT}"
export BOT_MAP_OUT="$STATE/status.json"
mkdir -p "$STATE"
exec 9>"$STATE/.refresh.lock"
flock -n 9 || { echo "refresh: another run is in progress"; exit 0; }

python3 "$ROOT/scripts/generate.py"
python3 "$ROOT/scripts/feed_schema.py" "$BOT_MAP_OUT" >/dev/null

HASH="$(python3 -c 'import json,sys,hashlib;f=json.load(open(sys.argv[1]));f.pop("generatedAt",None);print(hashlib.sha256(json.dumps(f,sort_keys=True).encode()).hexdigest())' "$BOT_MAP_OUT")"
NOW="$(date +%s)"
LAST_HASH=""; LAST_TS=0
if [[ -f "$STATE/last_publish" ]]; then read -r LAST_HASH LAST_TS < "$STATE/last_publish" || true; fi
if [[ "$HASH" == "$LAST_HASH" ]] && (( NOW - LAST_TS < 600 )); then
  echo "refresh: feed unchanged and published $(( (NOW - LAST_TS) / 60 )) min ago; skipping upload"
  exit 0
fi
if [[ "${BOT_MAP_PUBLISH:-1}" == "0" ]]; then
  echo "refresh: dry run (BOT_MAP_PUBLISH=0); feed at $BOT_MAP_OUT"
  exit 0
fi
python3 "$ROOT/scripts/publish_github.py" "$BOT_MAP_OUT"
echo "$HASH $NOW" > "$STATE/last_publish"
