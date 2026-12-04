#!/usr/bin/env python3
"""Build the public bot-map feed (status.json).

Reads, read-only:
  * <agents_dir>/<uuid>/profile.json  -> ONLY the "name" field
  * <index_db> (search index)         -> ONLY agent_id, role, timestamp_ms
                                          from `messages`, and agent_id, kind,
                                          timestamp_ms from `media`.
Message bodies, file names, descriptions, prompts, URLs, paths and args are
never selected, so they cannot reach the feed. The result is validated by
feed_schema.validate() and nothing is written unless it passes (fail closed).

Env:
  BOT_MAP_AGENTS_DIR   default /home/box/agent-data/agents
  BOT_MAP_INDEX_DB     default /home/box/agent-data/search-index.db
  BOT_MAP_TZ           default America/Denver
  BOT_MAP_TZ_ABBR      default MT
  BOT_MAP_OUT          default /workspace/live-bot-map-state/status.json
  BOT_MAP_NOW_MS       optional fixed "now" (tests)
"""
import json
import os
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import feed_schema  # noqa: E402

WINDOW_HOURS = 24
MAX_EVENTS = 120
MEDIA_LABELS = {
    "image": "Shared an image",
    "document": "Shared a document",
    "pdf": "Shared a PDF",
    "table": "Shared a spreadsheet",
}
ROLE_LABELS = {"user": "Received a request", "assistant": "Sent a reply"}


def iso(ms):
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def safe_name(raw, fallback):
    """Return the name only if it passes the public text check."""
    if isinstance(raw, str):
        name = " ".join(raw.split())[:48]
        try:
            feed_schema.check_text(name, "name")
            return name
        except feed_schema.FeedError:
            pass
    return fallback


def discover_bots(agents_dir):
    bots = []
    for entry in sorted(os.listdir(agents_dir)):
        full_id = entry.lower()
        prof = os.path.join(agents_dir, entry, "profile.json")
        if len(full_id) < 8 or not os.path.isfile(prof):
            continue
        short = full_id[:8]
        if not feed_schema.ID_RE.match(short):
            continue
        try:
            name_raw = load_json(prof).get("name")
        except (OSError, ValueError):
            name_raw = None
        bots.append({"full": full_id, "id": short,
                     "name": safe_name(name_raw, f"Bot {short[:4]}")})
    return bots


def read_activity(index_db, since_ms):
    """Yield (agent_id, label, ts_ms) and last-activity per agent. No bodies."""
    events, last = [], {}
    if not os.path.isfile(index_db):
        return events, last
    con = sqlite3.connect(f"file:{index_db}?mode=ro", uri=True, timeout=10)
    try:
        for agent_id, ts in con.execute(
                "SELECT agent_id, MAX(timestamp_ms) FROM messages GROUP BY agent_id"):
            last[agent_id] = ts
        for agent_id, role, ts in con.execute(
                "SELECT agent_id, role, timestamp_ms FROM messages "
                "WHERE timestamp_ms >= ? ORDER BY timestamp_ms DESC LIMIT 5000",
                (since_ms,)):
            events.append((agent_id, ROLE_LABELS.get(role), ts))
        try:
            for agent_id, kind, ts in con.execute(
                    "SELECT agent_id, kind, timestamp_ms FROM media "
                    "WHERE timestamp_ms >= ? ORDER BY timestamp_ms DESC LIMIT 2000",
                    (since_ms,)):
                events.append((agent_id, MEDIA_LABELS.get(kind, "Shared a file"), ts))
        except sqlite3.Error:
            pass
    finally:
        con.close()
    return [e for e in events if e[1] in feed_schema.ACTIVITY_LABELS], last


def status_for(last_ms, now_ms):
    if last_ms is None:
        return "dormant"
    age = (now_ms - last_ms) / 60000
    if age <= 15:
        return "active"
    if age <= 180:
        return "recent"
    if age <= 60 * 24 * 7:
        return "idle"
    return "dormant"


def build(agents_dir, index_db, clusters_path, projects_path, published_path,
          tz, tz_abbr, now_ms):
    cfg = load_json(clusters_path)["clusters"]
    catch_all = next((c for c in cfg if c.get("catch_all")), None)
    if catch_all is None:
        raise SystemExit("clusters.json needs a catch_all cluster")
    member_map = {}
    for c in cfg:
        for m in c.get("members", []):
            member_map[m.lower()[:8]] = c

    since = now_ms - WINDOW_HOURS * 3600 * 1000
    found = discover_bots(agents_dir)
    raw_events, last = read_activity(index_db, since)
    by_full = {b["full"]: b for b in found}

    created = {}
    for b in found:
        meta_ms = None
        db = os.path.join(agents_dir, b["full"], "store.db")
        if os.path.isfile(db):
            try:
                con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
                row = con.execute("SELECT value FROM kv WHERE key='metadata'").fetchone()
                con.close()
                if row:
                    v = row[0]
                    try:
                        meta = json.loads(v)
                    except ValueError:
                        meta = json.loads(bytes.fromhex(v))
                    c_ms = meta.get("createdAt")
                    if isinstance(c_ms, int):
                        meta_ms = c_ms
            except (sqlite3.Error, ValueError, OSError):
                meta_ms = None
        created[b["full"]] = meta_ms

    counts = {}
    events = []
    for agent_id, label, ts in raw_events:
        b = by_full.get(agent_id)
        if not b or ts > now_ms + 60000:
            continue
        counts[b["id"]] = counts.get(b["id"], 0) + 1
        events.append({"t": iso(ts), "bot": b["id"], "label": label, "_ts": ts})
    events.sort(key=lambda e: e["_ts"], reverse=True)
    events = events[:MAX_EVENTS]
    for e in events:
        e.pop("_ts")

    bots = []
    for b in found:
        c = member_map.get(b["id"], catch_all)
        lm = last.get(b["full"])
        bots.append({
            "id": b["id"], "name": b["name"], "cluster": c["id"],
            "role": c["name"], "lastActiveAt": iso(lm),
            "createdAt": iso(created.get(b["full"])),
            "status": status_for(lm, now_ms), "events24h": counts.get(b["id"], 0),
        })

    clusters = [{"id": c["id"], "name": c["name"], "color": c["color"],
                 "count": sum(1 for b in bots if b["cluster"] == c["id"])} for c in cfg]

    # Projects: only ids explicitly listed in published_projects.json are shown.
    published = set(load_json(published_path)) if os.path.isfile(published_path) else set()
    projects = []
    if os.path.isfile(projects_path):
        for p in load_json(projects_path).get("projects", []):
            if p.get("id") in published:
                cl = p.get("cluster") if p.get("cluster") in {c["id"] for c in cfg} else catch_all["id"]
                projects.append({"id": p["id"], "name": safe_name(p.get("name"), p["id"]),
                                 "cluster": cl, "updatedAt": p.get("updatedAt")})

    return {
        "schema": feed_schema.SCHEMA_VERSION,
        "generatedAt": iso(now_ms), "tz": tz, "tzAbbr": tz_abbr,
        "windowHours": WINDOW_HOURS, "clusters": clusters, "bots": bots,
        "events": events, "projects": projects,
        "totals": {"bots": len(bots),
                   "active": sum(1 for b in bots if b["status"] == "active"),
                   "events24h": sum(counts.values())},
    }


def main():
    env = os.environ.get
    out = env("BOT_MAP_OUT", "/workspace/live-bot-map-state/status.json")
    now_ms = int(env("BOT_MAP_NOW_MS") or time.time() * 1000)
    feed = build(
        env("BOT_MAP_AGENTS_DIR", "/home/box/agent-data/agents"),
        env("BOT_MAP_INDEX_DB", "/home/box/agent-data/search-index.db"),
        env("BOT_MAP_CLUSTERS", os.path.join(ROOT, "clusters.json")),
        env("BOT_MAP_PROJECTS", os.path.join(ROOT, "projects.json")),
        env("BOT_MAP_PUBLISHED", os.path.join(ROOT, "published_projects.json")),
        env("BOT_MAP_TZ", "America/Denver"), env("BOT_MAP_TZ_ABBR", "MT"), now_ms)
    try:
        feed_schema.validate(feed)
    except feed_schema.FeedError as exc:
        print(f"generate: feed rejected, not written ({exc})", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(out), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(feed, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out)
    os.chmod(out, 0o644)
    print(f"generate: wrote {feed['totals']['bots']} bots, {len(feed['events'])} events")
    return 0


if __name__ == "__main__":
    sys.exit(main())
