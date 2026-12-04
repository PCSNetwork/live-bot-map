#!/usr/bin/env python3
"""Fail-closed validator for the public bot-map feed (status.json).

The feed may contain ONLY: bot names, cluster/role names, colors, timestamps,
counts, status words and activity labels from a fixed allowlist. Anything
else (message text, prompts, URLs, paths, args, emails, secrets) is rejected
and the feed must not be published.

Usage: feed_schema.py <feed.json>   -> exit 0 if valid, 1 otherwise.
"""
import json
import re
import sys

SCHEMA_VERSION = 1

# Generic activity labels: the ONLY free-ish text allowed in events.
ACTIVITY_LABELS = frozenset({
    "Received a request",
    "Sent a reply",
    "Shared an image",
    "Shared a document",
    "Shared a PDF",
    "Shared a spreadsheet",
    "Shared a file",
    "Ran a scheduled task",
})
STATUS_WORDS = frozenset({"active", "recent", "idle", "dormant"})

TOP_KEYS = {"schema", "generatedAt", "tz", "tzAbbr", "windowHours",
            "clusters", "bots", "events", "projects", "totals"}
CLUSTER_KEYS = {"id", "name", "color", "count"}
BOT_KEYS = {"id", "name", "cluster", "role", "lastActiveAt", "createdAt",
            "status", "events24h"}
EVENT_KEYS = {"t", "bot", "label"}
PROJECT_KEYS = {"id", "name", "cluster", "updatedAt"}
TOTAL_KEYS = {"bots", "active", "events24h"}

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ID_RE = re.compile(r"^[0-9a-f]{8}$")
CLUSTER_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
TZ_RE = re.compile(r"^[A-Za-z_]+/[A-Za-z_]+$")

# Display names: short, printable, no markup or link/path/email material.
NAME_RE = re.compile(r"^[\w .,'&()·+/\-]{1,48}$", re.UNICODE)
FORBIDDEN = [
    re.compile(r"https?:|www\.|://", re.I),          # URLs
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),         # emails
    re.compile(r"(^|\s)[/~\\]\S|\w/|/\w|[A-Za-z]:\\|/home|/workspace|/cursor", re.I),  # paths
    re.compile(r"\.(com|net|org|io|app|dev|json|py|sh|txt|db)\b", re.I),     # domains/files
    re.compile(r"(ghp_|gho_|github_pat_|sk-|xox[abp]-|AKIA|eyJ)", re.I),   # secrets
    re.compile(r"[A-Za-z0-9+/_=-]{24,}"),           # long opaque tokens
    re.compile(r"--?\w+="),                          # cli args
    re.compile(r"[<>{}`$|;]"),                        # markup / shell
]


class FeedError(Exception):
    pass


def _fail(msg):
    raise FeedError(msg)


def check_text(value, where, max_len=48):
    if not isinstance(value, str):
        _fail(f"{where}: not a string")
    if not value or len(value) > max_len:
        _fail(f"{where}: bad length")
    if not NAME_RE.match(value):
        _fail(f"{where}: disallowed characters")
    for rx in FORBIDDEN:
        if rx.search(value):
            _fail(f"{where}: forbidden content pattern")


def check_keys(obj, allowed, where, required=None):
    if not isinstance(obj, dict):
        _fail(f"{where}: not an object")
    extra = set(obj) - allowed
    if extra:
        _fail(f"{where}: unexpected keys {sorted(extra)}")
    missing = (required if required is not None else allowed) - set(obj)
    if missing:
        _fail(f"{where}: missing keys {sorted(missing)}")


def check_iso(v, where, nullable=False):
    if v is None and nullable:
        return
    if not isinstance(v, str) or not ISO_RE.match(v):
        _fail(f"{where}: bad timestamp")


def check_int(v, where, lo=0, hi=10**7):
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        _fail(f"{where}: bad integer")


def validate(feed):
    check_keys(feed, TOP_KEYS, "feed")
    if feed["schema"] != SCHEMA_VERSION:
        _fail("feed: wrong schema version")
    check_iso(feed["generatedAt"], "generatedAt")
    if not isinstance(feed["tz"], str) or not TZ_RE.match(feed["tz"]):
        _fail("tz: bad")
    if not isinstance(feed["tzAbbr"], str) or not re.match(r"^[A-Z]{2,5}$", feed["tzAbbr"]):
        _fail("tzAbbr: bad")
    check_int(feed["windowHours"], "windowHours", 1, 168)

    clusters = feed["clusters"]
    if not isinstance(clusters, list) or not 1 <= len(clusters) <= 24:
        _fail("clusters: bad list")
    cids = set()
    for i, c in enumerate(clusters):
        w = f"clusters[{i}]"
        check_keys(c, CLUSTER_KEYS, w)
        if not CLUSTER_ID_RE.match(str(c["id"])):
            _fail(f"{w}.id: bad")
        check_text(c["name"], f"{w}.name")
        if not COLOR_RE.match(str(c["color"])):
            _fail(f"{w}.color: bad")
        check_int(c["count"], f"{w}.count", 0, 500)
        cids.add(c["id"])

    bots = feed["bots"]
    if not isinstance(bots, list) or len(bots) > 500:
        _fail("bots: bad list")
    bids = set()
    for i, b in enumerate(bots):
        w = f"bots[{i}]"
        check_keys(b, BOT_KEYS, w)
        if not ID_RE.match(str(b["id"])):
            _fail(f"{w}.id: bad")
        check_text(b["name"], f"{w}.name")
        check_text(b["role"], f"{w}.role")
        if b["cluster"] not in cids:
            _fail(f"{w}.cluster: unknown")
        check_iso(b["lastActiveAt"], f"{w}.lastActiveAt", nullable=True)
        check_iso(b["createdAt"], f"{w}.createdAt", nullable=True)
        if b["status"] not in STATUS_WORDS:
            _fail(f"{w}.status: bad")
        check_int(b["events24h"], f"{w}.events24h")
        bids.add(b["id"])

    events = feed["events"]
    if not isinstance(events, list) or len(events) > 200:
        _fail("events: bad list")
    for i, e in enumerate(events):
        w = f"events[{i}]"
        check_keys(e, EVENT_KEYS, w)
        check_iso(e["t"], f"{w}.t")
        if e["bot"] not in bids:
            _fail(f"{w}.bot: unknown")
        if e["label"] not in ACTIVITY_LABELS:
            _fail(f"{w}.label: not allowlisted")

    projects = feed["projects"]
    if not isinstance(projects, list) or len(projects) > 100:
        _fail("projects: bad list")
    for i, p in enumerate(projects):
        w = f"projects[{i}]"
        check_keys(p, PROJECT_KEYS, w)
        if not CLUSTER_ID_RE.match(str(p["id"])):
            _fail(f"{w}.id: bad")
        check_text(p["name"], f"{w}.name")
        if p["cluster"] not in cids:
            _fail(f"{w}.cluster: unknown")
        check_iso(p["updatedAt"], f"{w}.updatedAt", nullable=True)

    check_keys(feed["totals"], TOTAL_KEYS, "totals")
    for k in TOTAL_KEYS:
        check_int(feed["totals"][k], f"totals.{k}")
    if feed["totals"]["bots"] != len(bots):
        _fail("totals.bots mismatch")

    raw = json.dumps(feed, ensure_ascii=False)
    if len(raw) > 200_000:
        _fail("feed too large")
    return True


def main(argv):
    if len(argv) != 2:
        print("usage: feed_schema.py <feed.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            feed = json.load(fh)
        validate(feed)
    except (FeedError, ValueError, OSError, KeyError, TypeError) as exc:
        # Never echo feed content: only the structural reason.
        print(f"FEED REJECTED: {exc}", file=sys.stderr)
        return 1
    print("feed ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
