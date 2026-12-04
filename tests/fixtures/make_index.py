#!/usr/bin/env python3
"""Build a fixture search index whose bodies/file names contain canaries that
must never appear in the generated feed."""
import sqlite3, sys
NOW = 1796428800000  # fixed test clock
db = sqlite3.connect(sys.argv[1])
db.executescript("""
CREATE TABLE messages (id INTEGER PRIMARY KEY, agent_id TEXT, entry_id TEXT, role TEXT,
  timestamp_ms INTEGER, body TEXT, seq INTEGER, in_main_chat INTEGER);
CREATE TABLE media (id INTEGER PRIMARY KEY, agent_id TEXT, entry_id TEXT, file_name TEXT,
  ext TEXT, mime TEXT, kind TEXT, timestamp_ms INTEGER, width INTEGER, height INTEGER, seq INTEGER);
""")
A = "aaaaaaaa-1111-4111-8111-111111111111"; Bid = "bbbbbbbb-2222-4222-8222-222222222222"
rows = [
  (A, "user", NOW - 60000, "CANARY_PROMPT email me at jane@example.com ghp_abcdefghijklmnopqrstuvwxyz0123"),
  (A, "assistant", NOW - 30000, "CANARY_REPLY see /home/box/secret.txt and https://x.example.com"),
  (Bid, "user", NOW - 3 * 3600000, "CANARY_OLD --token=abc"),
  (Bid, "assistant", NOW - 40 * 3600000, "CANARY_OUTSIDE_WINDOW"),
]
for i, (a, r, t, b) in enumerate(rows):
    db.execute("INSERT INTO messages VALUES (?,?,?,?,?,?,?,1)", (i, a, f"e{i}", r, t, b, i))
db.execute("INSERT INTO media VALUES (1,?,?,?,?,?,?,?,0,0,1)", (A, "m1", "CANARY_FILE_contract.pdf", "pdf", "application/pdf", "pdf", NOW - 10000))
db.commit()
