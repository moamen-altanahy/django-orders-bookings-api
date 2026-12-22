"""The error table the monitoring check reads.

Server errors are logged, but a log line is gone when the instance recycles and nothing can count it
from outside. This table keeps the shape of the error (message, stack, path, request id, user agent)
so `/api/errors/summary/` can answer "how many in the last day" without a token, and the scheduled
monitor can open an issue when that count crosses a threshold.

The table is created on first use, like the audit log, so a fresh database needs no extra step.
Nothing secret goes in it: the message, the stack, the path, the request id, the user agent.
"""
from __future__ import annotations

from django.db import connection


def _ensure_table() -> None:
    with connection.cursor() as cur:
        if connection.vendor == "postgresql":
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS error_events (
                    id BIGSERIAL PRIMARY KEY,
                    ts TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
                    message TEXT NOT NULL,
                    stack TEXT,
                    path TEXT,
                    request_id TEXT,
                    user_agent TEXT
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS error_events_ts_idx ON error_events (ts DESC)")
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS error_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    message TEXT NOT NULL,
                    stack TEXT,
                    path TEXT,
                    request_id TEXT,
                    user_agent TEXT
                )
                """
            )


_ERROR_COLUMNS = (
    ("message", "TEXT"),
    ("stack", "TEXT"),
    ("path", "TEXT"),
    ("request_id", "TEXT"),
    ("user_agent", "TEXT"),
)


def _add_missing_columns() -> None:
    """The same repair as the audit log: an older table keeps its shape and the INSERT then fails."""
    with connection.cursor() as cur:
        if connection.vendor == "postgresql":
            for name, sql_type in _ERROR_COLUMNS:
                cur.execute("ALTER TABLE error_events ADD COLUMN IF NOT EXISTS %s %s" % (name, sql_type))
            return
        cur.execute("PRAGMA table_info(error_events)")
        present = {row[1] for row in cur.fetchall()}
        for name, sql_type in _ERROR_COLUMNS:
            if name not in present:
                cur.execute("ALTER TABLE error_events ADD COLUMN %s %s" % (name, sql_type))


def record_error(message: str, stack: str = "", path: str = "", request_id: str = "", user_agent: str = "") -> None:
    _ensure_table()
    _add_missing_columns()
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO error_events (message, stack, path, request_id, user_agent) VALUES (%s,%s,%s,%s,%s)",
            [(message or "")[:4000], (stack or "")[:8000], (path or "")[:300],
             (request_id or "")[:128], (user_agent or "")[:300]],
        )


def error_count(hours: int = 24) -> int | None:
    """How many server errors were recorded in the window. None when the database cannot answer."""
    try:
        _ensure_table()
        with connection.cursor() as cur:
            if connection.vendor == "postgresql":
                cur.execute(
                    "SELECT count(*) FROM error_events WHERE ts >= now() - (%s || ' hours')::interval",
                    [str(int(hours))],
                )
            else:
                cur.execute(
                    "SELECT count(*) FROM error_events WHERE ts >= datetime('now', ?)",
                    [f"-{int(hours)} hours"],
                )
            row = cur.fetchone()
        return int(row[0]) if row else None
    except Exception:  # noqa: BLE001 - a monitoring number must never break the page it sits on
        return None
