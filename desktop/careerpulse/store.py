"""Local SQLite store: every scan's jobs, the pages that could not be read, and settings."""
import json
import sqlite3
from datetime import datetime

from .models import Job, Unread
from .paths import db_path

KEEP_SCANS = 10

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  finished TEXT, seconds REAL, pages_read INTEGER, pages_failed INTEGER,
  jobs_found INTEGER, cancelled INTEGER, stats TEXT);
CREATE TABLE IF NOT EXISTS jobs (
  scan_id INTEGER, key TEXT, title TEXT, company TEXT, source TEXT, sector TEXT,
  function TEXT, level TEXT, experience TEXT, posted TEXT, closing TEXT, link TEXT, is_new INTEGER);
CREATE INDEX IF NOT EXISTS jobs_scan ON jobs(scan_id);
CREATE TABLE IF NOT EXISTS unread (scan_id INTEGER, name TEXT, sector TEXT, link TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
"""


class Store:
    def __init__(self, path=None):
        self.path = path or db_path()
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    # ---------------------------------------------------------------- scans
    def last_scan_id(self, include_cancelled=False):
        q = "SELECT id FROM scans" + ("" if include_cancelled else " WHERE cancelled = 0") + \
            " ORDER BY id DESC LIMIT 1"
        row = self.db.execute(q).fetchone()
        return row[0] if row else None

    def save_scan(self, result):
        """Mark jobs new against the previous complete scan, then save. The first scan marks none."""
        prev = self.last_scan_id()
        prev_keys = set()
        if prev is not None:
            prev_keys = {r[0] for r in self.db.execute("SELECT key FROM jobs WHERE scan_id = ?", (prev,))}
        for j in result.jobs:
            j.is_new = prev is not None and j.key not in prev_keys
        s = result.stats
        cur = self.db.execute(
            "INSERT INTO scans (finished, seconds, pages_read, pages_failed, jobs_found, cancelled, stats) "
            "VALUES (?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), s.seconds, s.pages_read, s.pages_failed,
             s.jobs_found, int(result.cancelled), json.dumps(s.__dict__)))
        sid = cur.lastrowid
        self.db.executemany(
            "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(sid, j.key, j.title, j.company, j.source, j.sector, j.function, j.level, j.experience,
              j.posted, j.closing, j.link, int(j.is_new)) for j in result.jobs])
        self.db.executemany("INSERT INTO unread VALUES (?,?,?,?,?)",
                            [(sid, u.name, u.sector, u.link, u.reason) for u in result.unread])
        old = [r[0] for r in self.db.execute("SELECT id FROM scans ORDER BY id DESC LIMIT -1 OFFSET ?",
                                             (KEEP_SCANS,))]
        for oid in old:
            for t in ("jobs", "unread"):
                self.db.execute(f"DELETE FROM {t} WHERE scan_id = ?", (oid,))
            self.db.execute("DELETE FROM scans WHERE id = ?", (oid,))
        self.db.commit()
        return sid

    def scan_info(self, sid):
        row = self.db.execute("SELECT finished, seconds, pages_read, pages_failed, jobs_found, cancelled, stats "
                              "FROM scans WHERE id = ?", (sid,)).fetchone()
        if not row:
            return None
        keys = ("finished", "seconds", "pages_read", "pages_failed", "jobs_found", "cancelled", "stats")
        d = dict(zip(keys, row))
        d["stats"] = json.loads(d["stats"] or "{}")
        return d

    def jobs(self, sid):
        rows = self.db.execute("SELECT title, company, source, sector, function, level, experience, posted, "
                               "closing, link, is_new FROM jobs WHERE scan_id = ?", (sid,)).fetchall()
        return [Job(title=r[0], company=r[1], source=r[2], sector=r[3], function=r[4], level=r[5],
                    experience=r[6], posted=r[7], closing=r[8], link=r[9], is_new=bool(r[10])) for r in rows]

    def unread(self, sid):
        return [Unread(*r) for r in self.db.execute(
            "SELECT name, sector, link, reason FROM unread WHERE scan_id = ?", (sid,))]

    # ---------------------------------------------------------------- settings
    def get(self, name, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, name, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, json.dumps(value)))
        self.db.commit()
