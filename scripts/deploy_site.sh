#!/usr/bin/env bash
# First-time / code deploy: push source to `main` and the static site (public/ +
# current feed) to `gh-pages`, then make sure GitHub Pages serves gh-pages.
# Runs predeploy_check.sh first and refuses to deploy if it fails.
#
# Env: BOT_MAP_GITHUB_TOKEN  (fine-grained token on the repo: Contents RW, Pages RW)
#      BOT_MAP_REPO          default PCSNetwork/live-bot-map
#      BOT_MAP_STATE_DIR     default /workspace/live-bot-map-state
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="${BOT_MAP_REPO:-PCSNetwork/live-bot-map}"
STATE="${BOT_MAP_STATE_DIR:-/workspace/live-bot-map-state}"
: "${BOT_MAP_GITHUB_TOKEN:?BOT_MAP_GITHUB_TOKEN is not set}"
"$ROOT/scripts/predeploy_check.sh"
BOT_MAP_PUBLISH=0 BOT_MAP_STATE_DIR="$STATE" "$ROOT/refresh.sh"

# Credential helper reads the token from the environment at run time; the value
# never appears in argv, git config files, or remote URLs.
GITAUTH=(-c "credential.helper=" -c 'credential.helper=!f(){ echo username=x-access-token; echo "password=${BOT_MAP_GITHUB_TOKEN}"; }; f')
URL="https://github.com/${REPO}.git"

cd "$ROOT"
[[ -d .git ]] || git init -q -b main
git add -A && git -c user.name="PCS Network" -c user.email="bot-map@users.noreply.github.com" commit -qm "live bot map: source" || true
git "${GITAUTH[@]}" push -q "$URL" HEAD:main

SITE="$STATE/site"
rm -rf "$SITE" && mkdir -p "$SITE"
cp -r "$ROOT/public/." "$SITE/"
cp "$STATE/status.json" "$SITE/status.json"
touch "$SITE/.nojekyll"
cd "$SITE"
git init -q -b gh-pages
git add -A && git -c user.name="PCS Network" -c user.email="bot-map@users.noreply.github.com" commit -qm "live bot map: site"
git "${GITAUTH[@]}" push -qf "$URL" gh-pages:gh-pages   # gh-pages holds only built output
rm -rf "$SITE/.git"

python3 - "$REPO" <<'PY'
import json, os, sys, urllib.request, urllib.error
repo, tok = sys.argv[1], os.environ["BOT_MAP_GITHUB_TOKEN"]
def call(m, path, body=None):
    r = urllib.request.Request(f"https://api.github.com/repos/{repo}{path}", method=m,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "User-Agent": "live-bot-map"})
    try:
        with urllib.request.urlopen(r, timeout=30) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, {}
import time
for _ in range(6):  # pushing gh-pages can auto-enable Pages; GET may 403 briefly meanwhile
    s, info = call("GET", "/pages")
    if s in (200, 404): break
    time.sleep(10)
if s == 404:
    s, info = call("POST", "/pages", {"source": {"branch": "gh-pages", "path": "/"}})
print("pages:", s, info.get("html_url", ""))
PY
