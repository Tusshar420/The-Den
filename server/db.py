"""
The central server's SQLite file. Four tables and nothing else (see README "Database"):
people who signed up, their usage counts, licence emails that failed to send, and a small
key/value table that holds the licence list.

One connection, shared, guarded by a lock. The server runs as one process with low traffic, so this
is simpler and safer than a pool.
"""

import json
import secrets
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id         INTEGER PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  joined_at  TEXT NOT NULL,
  licence_id TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS usage (
  user_id    INTEGER NOT NULL REFERENCES users(id),
  feature    TEXT NOT NULL,
  uses       INTEGER NOT NULL,
  last_used  TEXT NOT NULL,
  PRIMARY KEY (user_id, feature)
);
CREATE TABLE IF NOT EXISTS mail_failures (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  kind        TEXT NOT NULL,
  reason      TEXT NOT NULL,
  attempts    INTEGER NOT NULL,
  failed_at   TEXT NOT NULL,
  resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Database:
    def __init__(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
            self._conn.executescript(SCHEMA)
            self._migrate()
            self._conn.commit()

    # Columns added after the first release. Existing people stay 'approved' with full access.
    NEW_USER_COLUMNS = (
        ("status", "TEXT NOT NULL DEFAULT 'approved'"),   # pending | approved | rejected
        ("approved_at", "TEXT"),
        ("pickup", "TEXT"),                                # sha256 of the secret the waiting Den holds
        ("modules", "TEXT NOT NULL DEFAULT '*'"),          # '*' or a JSON list of module names
        ("updates_mode", "TEXT NOT NULL DEFAULT 'all'"),   # all | none | upto
        ("updates_upto", "TEXT NOT NULL DEFAULT ''"),      # highest version allowed when mode = upto
    )

    def _migrate(self) -> None:
        have = {r["name"] for r in self._conn.execute("PRAGMA table_info(users)")}
        for name, ddl in self.NEW_USER_COLUMNS:
            if name not in have:
                self._conn.execute(f"ALTER TABLE users ADD COLUMN {name} {ddl}")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def ping(self) -> None:
        with self._lock:
            self._conn.execute("SELECT 1").fetchone()

    # ------------------------------------------------------------ kv (the licence list lives here)
    def kv_get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except ValueError:
            return default

    def kv_put(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute("INSERT INTO kv (key, value) VALUES (?, ?) "
                               "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                               (key, json.dumps(value, separators=(",", ":"))))
            self._conn.commit()

    # ------------------------------------------------------------ users
    def user_by_email(self, email: str) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    def user_by_id(self, user_id: int) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    def user_by_licence(self, licence_id: str) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute("SELECT * FROM users WHERE licence_id = ?", (licence_id,)).fetchone()

    def add_user(self, name: str, email: str, joined_at: str, licence_id: str) -> int:
        """Raises sqlite3.IntegrityError if the email (or licence) is already on file."""
        with self._lock:
            cur = self._conn.execute("INSERT INTO users (name, email, joined_at, licence_id) VALUES (?,?,?,?)",
                                     (name, email, joined_at, licence_id))
            self._conn.commit()
            return int(cur.lastrowid)

    def add_pending_user(self, name: str, email: str, joined_at: str, pickup_hash: str) -> int:
        """A sign-up waiting for the owner. No licence exists yet, so a placeholder id holds the slot."""
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO users (name, email, joined_at, licence_id, status, pickup) VALUES (?,?,?,?,?,?)",
                (name, email, joined_at, "pending-" + secrets.token_hex(8), "pending", pickup_hash))
            self._conn.commit()
            return int(cur.lastrowid)

    def user_by_pickup(self, pickup_hash: str) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute("SELECT * FROM users WHERE pickup = ?", (pickup_hash,)).fetchone()

    def set_status(self, user_id: int, status: str, approved_at: Optional[str] = None) -> None:
        with self._lock:
            self._conn.execute("UPDATE users SET status = ?, approved_at = COALESCE(?, approved_at) WHERE id = ?",
                               (status, approved_at, user_id))
            self._conn.commit()

    def set_access(self, user_id: int, modules: Any, updates_mode: str, updates_upto: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE users SET modules = ?, updates_mode = ?, updates_upto = ? WHERE id = ?",
                               ("*" if modules == "*" else json.dumps(modules, separators=(",", ":")), updates_mode, updates_upto, user_id))
            self._conn.commit()

    def set_licence(self, user_id: int, licence_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE users SET licence_id = ? WHERE id = ?", (licence_id, user_id))
            self._conn.commit()

    def users(self) -> list:
        with self._lock:
            return self._conn.execute("SELECT * FROM users ORDER BY joined_at DESC, id DESC").fetchall()

    # ------------------------------------------------------------ usage
    def usage_for(self, user_id: int) -> list:
        with self._lock:
            return self._conn.execute("SELECT feature, uses, last_used FROM usage WHERE user_id = ?",
                                      (user_id,)).fetchall()

    def usage_by_user(self) -> dict:
        out: dict = {}
        with self._lock:
            rows = self._conn.execute("SELECT user_id, feature, uses, last_used FROM usage").fetchall()
        for r in rows:
            out.setdefault(r["user_id"], []).append(r)
        return out

    def upsert_usage(self, user_id: int, rows: Iterable[tuple]) -> int:
        """Rows are (feature, uses, last_used). Keeps the larger count and the later time, so a
        repeat or a reinstall never lowers a number. Times share one fixed format, so text order
        is time order."""
        rows = [(user_id, f, u, t) for f, u, t in rows]
        if not rows:
            return 0
        with self._lock:
            self._conn.executemany(
                "INSERT INTO usage (user_id, feature, uses, last_used) VALUES (?,?,?,?) "
                "ON CONFLICT(user_id, feature) DO UPDATE SET "
                "uses = MAX(uses, excluded.uses), last_used = MAX(last_used, excluded.last_used)", rows)
            self._conn.commit()
        return len(rows)

    # ------------------------------------------------------------ mail failures
    def add_mail_failure(self, user_id: int, kind: str, reason: str, attempts: int, failed_at: str) -> None:
        with self._lock:
            self._conn.execute("INSERT INTO mail_failures (user_id, kind, reason, attempts, failed_at) "
                               "VALUES (?,?,?,?,?)", (user_id, kind, reason, attempts, failed_at))
            self._conn.commit()

    def resolve_mail_failures(self, user_id: int, resolved_at: str) -> None:
        """A later email to this person went out, so their earlier failures are settled."""
        with self._lock:
            self._conn.execute("UPDATE mail_failures SET resolved_at = ? WHERE user_id = ? AND resolved_at IS NULL",
                               (resolved_at, user_id))
            self._conn.commit()

    def mail_failures(self, limit: int = 500) -> list:
        """Newest first, with the person's name and email for the owner."""
        with self._lock:
            return self._conn.execute(
                "SELECT f.id, f.user_id, u.name, u.email, f.kind, f.reason, f.attempts, f.failed_at, f.resolved_at "
                "FROM mail_failures f JOIN users u ON u.id = f.user_id "
                "ORDER BY f.failed_at DESC, f.id DESC LIMIT ?", (limit,)).fetchall()


def modules_of(row: Any) -> Any:
    """A person's allowed modules: "*" (all) or a list of names."""
    raw = row["modules"] if row is not None else "*"
    if raw in ("*", None, ""):
        return "*"
    try:
        v = json.loads(raw)
    except ValueError:
        return "*"
    return v if isinstance(v, list) else "*"
