"""Lưu ảnh chụp (snapshot) các file và lịch sử thay đổi trong SQLite."""
import os
import sqlite3
import threading
import time

from .paths import data_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    root TEXT,
    name TEXT,
    ext TEXT,
    size INTEGER,
    mtime REAL,
    ctime REAL,
    hash TEXT,
    first_seen REAL,
    last_seen REAL,
    last_scan INTEGER,
    last_change REAL,
    change_count INTEGER DEFAULT 0,
    deleted INTEGER DEFAULT 0,
    summary TEXT,
    keywords TEXT,
    word_count INTEGER,
    summary_mtime REAL,
    summary_engine TEXT
);
CREATE INDEX IF NOT EXISTS idx_files_root ON files(root);
CREATE INDEX IF NOT EXISTS idx_files_mtime ON files(mtime);
CREATE INDEX IF NOT EXISTS idx_files_ctime ON files(ctime);
CREATE TABLE IF NOT EXISTS roots (
    path TEXT PRIMARY KEY,
    first_scan REAL,
    last_scan REAL
);
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started REAL, finished REAL, folders TEXT, trigger TEXT,
    n_total INTEGER, n_new INTEGER, n_modified INTEGER, n_deleted INTEGER,
    n_errors INTEGER, baseline INTEGER
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER, path TEXT, kind TEXT, time REAL, size INTEGER, mtime REAL
);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(time);
"""


class Database:
    def __init__(self, path: str | None = None):
        self.path = path or data_path("kiiscan.db")
        old = os.path.join(os.path.dirname(self.path), "kiscan.db")  # dữ liệu từ bản KiScan cũ
        if not path and not os.path.exists(self.path) and os.path.exists(old):
            os.replace(old, self.path)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(files)")}
        if "meta" not in cols:  # nâng cấp CSDL từ phiên bản 1.0
            self.conn.execute("ALTER TABLE files ADD COLUMN meta TEXT")
        self.conn.commit()

    def close(self):
        with self.lock:
            self.conn.close()

    # --- truy vấn chung ---
    def execute(self, sql, params=()):
        with self.lock:
            return self.conn.execute(sql, params)

    def query(self, sql, params=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def commit(self):
        with self.lock:
            self.conn.commit()

    # --- file ---
    def get_file(self, path):
        rows = self.query("SELECT * FROM files WHERE path=?", (path,))
        return rows[0] if rows else None

    def root_known(self, root) -> bool:
        return bool(self.query("SELECT 1 FROM roots WHERE path=?", (root,)))

    def touch_root(self, root):
        now = time.time()
        self.execute("INSERT INTO roots(path, first_scan, last_scan) VALUES(?,?,?) "
                     "ON CONFLICT(path) DO UPDATE SET last_scan=excluded.last_scan",
                     (root, now, now))

    def save_summary(self, path, summary, keywords, word_count, mtime, engine, meta="{}"):
        self.execute("UPDATE files SET summary=?, keywords=?, word_count=?, summary_mtime=?, "
                     "summary_engine=?, meta=? WHERE path=?",
                     (summary, keywords, word_count, mtime, engine, meta, path))
        self.commit()

    def files_in_roots(self, roots, where="1=1", params=()):
        if not roots:
            return []
        conds = " OR ".join(["substr(path,1,?)=?"] * len(roots))
        rp = []
        for r in roots:
            p = _root_prefix(r)
            rp += [len(p), p]
        return self.query(f"SELECT * FROM files WHERE ({conds}) AND ({where})",
                          tuple(rp) + tuple(params))

    def events_between(self, start_ts, end_ts, kinds=None, roots=None):
        sql = "SELECT * FROM events WHERE time>=? AND time<?"
        params = [start_ts, end_ts]
        if kinds:
            sql += " AND kind IN (%s)" % ",".join("?" * len(kinds))
            params += list(kinds)
        rows = self.query(sql + " ORDER BY time", params)
        if roots:
            prefixes = [_root_prefix(r) for r in roots]
            rows = [r for r in rows if any(r["path"].startswith(p) for p in prefixes)]
        return rows

    def recent_scans(self, limit=20):
        return self.query("SELECT * FROM scans ORDER BY id DESC LIMIT ?", (limit,))

    def scan_events(self, scan_id):
        return self.query("SELECT e.*, f.name, f.ext FROM events e LEFT JOIN files f "
                          "ON f.path=e.path WHERE scan_id=? ORDER BY kind, e.path", (scan_id,))


def _root_prefix(root: str) -> str:
    root = os.path.normpath(root)
    return root if root.endswith(os.sep) else root + os.sep
