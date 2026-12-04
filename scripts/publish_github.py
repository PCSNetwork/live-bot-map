#!/usr/bin/env python3
"""Publish a validated feed file to the GitHub Pages branch via the contents API.

Env (names only, never commit values):
  BOT_MAP_GITHUB_TOKEN  fine-grained token with Contents: read & write on the repo
  BOT_MAP_REPO          default PCSNetwork/live-bot-map
  BOT_MAP_BRANCH        default gh-pages
  BOT_MAP_FEED_PATH     default status.json   (path inside the Pages branch)
The token is sent only in the Authorization header and is never printed.
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feed_schema  # noqa: E402

API = "https://api.github.com"


def call(method, url, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "live-bot-map-refresh",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}


def main(argv):
    if len(argv) != 2:
        print("usage: publish_github.py <feed.json>", file=sys.stderr)
        return 2
    token = os.environ.get("BOT_MAP_GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("publish: BOT_MAP_GITHUB_TOKEN is not set; not publishing", file=sys.stderr)
        return 3
    repo = os.environ.get("BOT_MAP_REPO", "PCSNetwork/live-bot-map")
    branch = os.environ.get("BOT_MAP_BRANCH", "gh-pages")
    path = os.environ.get("BOT_MAP_FEED_PATH", "status.json")
    with open(argv[1], "rb") as fh:
        raw = fh.read()
    try:  # fail closed: re-validate right before upload
        feed_schema.validate(json.loads(raw))
    except (feed_schema.FeedError, ValueError) as exc:
        print(f"publish: feed rejected ({exc}); not publishing", file=sys.stderr)
        return 1
    url = f"{API}/repos/{repo}/contents/{path}"
    status, cur = call("GET", f"{url}?ref={branch}", token)
    sha = cur.get("sha") if status == 200 else None
    if status not in (200, 404):
        print(f"publish: GitHub read failed (HTTP {status})", file=sys.stderr)
        return 4
    body = {"message": "feed: refresh status.json", "branch": branch,
            "content": base64.b64encode(raw).decode()}
    if sha:
        body["sha"] = sha
    status, _ = call("PUT", url, token, body)
    if status not in (200, 201):
        print(f"publish: GitHub write failed (HTTP {status})", file=sys.stderr)
        return 4
    print(f"publish: updated {repo}@{branch}:{path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
