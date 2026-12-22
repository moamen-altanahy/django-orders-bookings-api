"""The audit log the security axis rests on.

One row for every create, update and delete of a business object: who did it, what they did, which
record, when, from which IP and under which request id. It is append-only through the API: there is a
read route for an admin and no route that edits or deletes a row.

The table is created on first use rather than by a migration, so the demo and the audit trail share one
shape and a fresh database needs no extra step.
"""
from __future__ import annotations

import json

from django.db import connection


# A table created by an earlier revision keeps its old shape: CREATE TABLE IF NOT EXISTS does nothing
# to an existing table, and the INSERT then fails on a column that is not there. That is what broke
# every write on the deployed app, so the repair is explicit: add whatever column is missing.
_AUDIT_COLUMNS = (
    ("actor", "TEXT"),
    ("entity", "TEXT"),
    ("action", "TEXT"),
    ("entity_id", "TEXT"),
    ("request_id", "TEXT"),
    ("ip", "TEXT"),
    ("detail", "TEXT"),
)


def _add_missing_columns(cur) -> None:
    if connection.vendor == "postgresql":
        for name, sql_type in _AUDIT_COLUMNS:
            cur.execute("ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS %s %s" % (name, sql_type))
        return
    cur.execute("PRAGMA table_info(audit_log)")
    present = {row[1] for row in cur.fetchall()}
    for name, sql_type in _AUDIT_COLUMNS:
        if name not in present:
            cur.execute("ALTER TABLE audit_log ADD COLUMN %s %s" % (name, sql_type))


def _ensure_table() -> None:
    with connection.cursor() as cur:
        if connection.vendor == "postgresql":
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_log (
                    id BIGSERIAL PRIMARY KEY,
                    ts TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
                    actor TEXT,
                    entity TEXT NOT NULL,
                    action TEXT NOT NULL,
                    entity_id TEXT,
                    request_id TEXT,
                    ip TEXT,
                    detail TEXT
                )
                """
            )
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    actor TEXT,
                    entity TEXT NOT NULL,
                    action TEXT NOT NULL,
                    entity_id TEXT,
                    request_id TEXT,
                    ip TEXT,
                    detail TEXT
                )
                """
            )
        _add_missing_columns(cur)


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.META.get("REMOTE_ADDR") or "")[:64]


def write_audit_row(actor: str, entity: str, action: str, entity_id: str = "", request_id: str = "", detail=None, ip: str = "") -> None:
    _ensure_table()
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_log (actor, entity, action, entity_id, request_id, ip, detail)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [actor[:120], entity[:60], action[:60], entity_id[:120], request_id[:128], ip[:64],
             json.dumps(detail, ensure_ascii=False)[:4000] if detail else None],
        )


def record_from_request(request, action: str, entity: str, entity_id: str = "", detail=None) -> None:
    """Write the row for a request that already carries a user and a request id."""
    user = getattr(request, "user", None)
    actor = getattr(user, "username", None) if getattr(user, "is_authenticated", False) else "anonymous"
    write_audit_row(
        actor=actor or "anonymous",
        entity=entity,
        action=action,
        entity_id=str(entity_id or ""),
        request_id=getattr(request, "request_id", ""),
        detail=detail,
        ip=client_ip(request),
    )


def recent_rows(limit: int = 50) -> list[dict]:
    _ensure_table()
    safe = max(1, min(int(limit), 200))
    with connection.cursor() as cur:
        cur.execute(
            "SELECT ts, actor, entity, action, entity_id, request_id, ip FROM audit_log "
            f"ORDER BY id DESC LIMIT {safe}"
        )
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def recent_demo_rows(limit: int = 5) -> list[dict]:
    _ensure_table()
    safe = max(1, min(int(limit), 50))
    with connection.cursor() as cur:
        cur.execute(
            "SELECT ts, actor, entity, action, entity_id, request_id FROM audit_log "
            f"WHERE entity = 'demo' ORDER BY id DESC LIMIT {safe}"
        )
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
