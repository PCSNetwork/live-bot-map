#!/usr/bin/env bash
# Pre-deploy gate. Exits non-zero on the first failed check. Run before every push.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
FAIL=0
ok()   { echo "  ok   $*"; }
bad()  { echo "  FAIL $*"; FAIL=1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

echo "1. python syntax"
python3 -m py_compile scripts/*.py tests/fixtures/make_index.py && ok "scripts compile" || bad "py_compile"
bash -n refresh.sh && ok "refresh.sh syntax" || bad "refresh.sh syntax"

echo "2. config files"
python3 - <<'PY' && ok "clusters.json / projects valid" || bad "config files"
import json, re, sys
c = json.load(open("clusters.json"))["clusters"]
ids = [x["id"] for x in c]; colors = [x["color"].lower() for x in c]
assert len(ids) == len(set(ids)), "duplicate cluster ids"
assert len(colors) == len(set(colors)), "cluster colors must be distinct"
assert sum(1 for x in c if x.get("catch_all")) == 1, "need exactly one catch_all"
mem = [m for x in c for m in x["members"]]
assert all(re.fullmatch(r"[0-9a-f]{8}", m) for m in mem), "members must be 8-char id prefixes"
assert len(mem) == len(set(mem)), "bot in two clusters"
assert json.load(open("published_projects.json")) == [] or isinstance(json.load(open("published_projects.json")), list)
assert isinstance(json.load(open("projects.json"))["projects"], list)
PY

echo "3. schema rejects every bad fixture"
python3 scripts/feed_schema.py tests/fixtures/good_feed.json >/dev/null 2>&1 && ok "good fixture accepted" || bad "good fixture rejected"
for f in tests/fixtures/bad_feeds/*.json; do
  if python3 scripts/feed_schema.py "$f" >/dev/null 2>&1; then bad "accepted $(basename "$f")"; else ok "rejected $(basename "$f")"; fi
done

echo "4. generator on fixtures (canaries must not leak)"
python3 tests/fixtures/make_index.py "$TMP/index.db"
if BOT_MAP_AGENTS_DIR=tests/fixtures/agents BOT_MAP_INDEX_DB="$TMP/index.db" \
   BOT_MAP_CLUSTERS=tests/fixtures/clusters.json BOT_MAP_NOW_MS=1796428800000 \
   BOT_MAP_OUT="$TMP/out/status.json" python3 scripts/generate.py >/dev/null; then
  ok "generator ran"
  python3 scripts/feed_schema.py "$TMP/out/status.json" >/dev/null && ok "fixture feed valid" || bad "fixture feed invalid"
  if grep -Eiq 'CANARY|example\.com|ghp_|/home|token=|SECRET|contract|https?:' "$TMP/out/status.json"; then bad "canary leaked into feed"; else ok "no canaries in feed"; fi
  python3 - "$TMP/out/status.json" <<'PY' && ok "fixture feed content as expected" || bad "fixture feed content"
import json, sys
f = json.load(open(sys.argv[1]))
names = {b["id"]: b for b in f["bots"]}
assert names["aaaaaaaa"]["name"] == "Fixture Jarvis" and names["aaaaaaaa"]["status"] == "active"
assert names["bbbbbbbb"]["name"] == "Bot bbbb", "unsafe name must fall back"
assert names["cccccccc"]["cluster"] == "other", "unmapped bot goes to catch-all"
assert len(f["events"]) == 4, len(f["events"])   # 3 messages in window + 1 media
assert f["tz"] == "America/Denver" and f["tzAbbr"] == "MT"
PY
else bad "generator failed"; fi

echo "5. public site"
for h in public/*.html; do
  grep -q '<meta name="robots" content="noindex' "$h" && ok "noindex in $(basename "$h")" || bad "noindex missing in $h"
  grep -Eq '<script>|on(click|load|error)=' "$h" && bad "inline script in $h" || true
done
grep -q 'Disallow: /' public/robots.txt && ok "robots.txt disallows all" || bad "robots.txt"
grep -q 'window.FEED_URL' public/config.js && ok "FEED_URL set" || bad "FEED_URL missing"
grep -q 'America/Denver' public/config.js && ok "DISPLAY_TZ America/Denver" || bad "DISPLAY_TZ"
grep -n 'innerHTML\|insertAdjacentHTML\|document.write\|eval(' public/*.js && bad "unsafe DOM sink in public js" || ok "no unsafe DOM sinks"
for f in index.html list.html constellation.html config.js robots.txt; do [[ -f public/$f ]] || bad "public/$f missing"; done

echo "6. secrets / private data scan of everything that will be pushed"
if grep -RInE 'ghp_[A-Za-z0-9]{20,}|github_pat_|gho_[A-Za-z0-9]{20,}|xox[abp]-|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|sk-[A-Za-z0-9]{20,}' \
   --exclude-dir=.git --exclude-dir=tests --exclude=predeploy_check.sh --exclude=feed_schema.py . ; then bad "secret-like string found"; else ok "no secrets"; fi
if grep -RIn '/home/box\|/cursor/stores' public/ ; then bad "private path in public/"; else ok "no private paths in public/"; fi
[[ -e public/status.json ]] && bad "public/status.json must not be committed in source (feed lives in state dir)" || ok "no feed in source tree"

echo
if [[ $FAIL -eq 0 ]]; then echo "PREDEPLOY: PASS"; else echo "PREDEPLOY: FAIL"; fi
exit $FAIL
