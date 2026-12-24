"""SQLite connection helpers, schema bootstrap and the append-only audit log."""
import sqlite3
from datetime import datetime, timedelta, timezone

from .config import DB_PATH, SCHEMA_PATH

IST = timezone(timedelta(hours=5, minutes=30))


def now_iso() -> str:
    """Current time as an IST ISO-8601 string with an explicit offset."""
    return datetime.now(IST).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI runs the dependency and the endpoint in different threadpool
    # threads, so the connection has to be usable from either. It is still one
    # connection per request and never shared between requests.
    conn = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create every table (idempotent). Triggers block UPDATE/DELETE on audit_log."""
    conn = connect()
    try:
        conn.executescript(SCHEMA_PATH.read_text())
        conn.commit()
    finally:
        conn.close()


def get_db():
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def audit(conn, actor, role, action, entity=None, detail=None, outcome="ok", ts=None) -> None:
    """Append one row to audit_log. There is no update or delete path."""
    conn.execute(
        "INSERT INTO audit_log (ts, actor, role, action, entity, detail, outcome) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ts or now_iso(), actor or "anonymous", role, action, entity, detail, outcome),
    )


def get_setting(conn, key, default=None):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def row(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None
