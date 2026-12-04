#!/usr/bin/env python3
"""Create or normalise published_projects.json (the allowlist of project ids
that may appear on the public map). Default is an empty list: no projects.

Usage: seed_published_projects.py [project-id ...]
  With no args, keeps the current list (or writes [] if missing).
  Every id must exist in projects.json and look like a slug.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "published_projects.json")
PROJ = os.path.join(ROOT, "projects.json")
SLUG = re.compile(r"^[a-z][a-z0-9-]{0,23}$")


def main(args):
    known = set()
    if os.path.isfile(PROJ):
        known = {p.get("id") for p in json.load(open(PROJ)).get("projects", [])}
    if args:
        ids = args
    elif os.path.isfile(PUB):
        ids = json.load(open(PUB))
    else:
        ids = []
    bad = [i for i in ids if not isinstance(i, str) or not SLUG.match(i) or i not in known]
    if bad:
        print(f"seed: refusing unknown or malformed project ids ({len(bad)})", file=sys.stderr)
        return 1
    with open(PUB, "w") as fh:
        json.dump(sorted(set(ids)), fh)
        fh.write("\n")
    print(f"seed: published_projects.json has {len(set(ids))} ids")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
