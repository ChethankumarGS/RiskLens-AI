"""Audit log in SQLite. Indexed on kind+time and on subject so lookups do not scan the table."""
import hashlib
import json
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,
  input_hash TEXT NOT NULL,
  outcome TEXT NOT NULL,
  detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_kind_ts ON audit(kind, ts);
CREATE INDEX IF NOT EXISTS idx_audit_subject ON audit(subject);
"""


class AuditLog:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def record(self, kind: str, subject: str, raw_input: str, outcome: str, detail: dict) -> int:
        h = hashlib.sha256(raw_input.encode()).hexdigest()
        cur = self.db.execute(
            "INSERT INTO audit(ts, kind, subject, input_hash, outcome, detail) VALUES (?,?,?,?,?,?)",
            (time.time(), kind, subject, h, outcome, json.dumps(detail)))
        self.db.commit()
        return cur.lastrowid

    def query(self, kind=None, subject=None, limit=50):
        sql, args = "SELECT id, ts, kind, subject, outcome, detail FROM audit WHERE 1=1", []
        if kind:
            sql += " AND kind=?"; args.append(kind)
        if subject:
            sql += " AND subject=?"; args.append(subject)
        sql += " ORDER BY id DESC LIMIT ?"; args.append(limit)
        return [dict(id=r[0], ts=r[1], kind=r[2], subject=r[3], outcome=r[4], detail=json.loads(r[5]))
                for r in self.db.execute(sql, args)]

    def explain(self, kind: str):
        return [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN SELECT id FROM audit WHERE kind=? ORDER BY ts", (kind,))]
