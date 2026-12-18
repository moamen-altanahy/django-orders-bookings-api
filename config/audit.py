"""The audit row the guided demo writes, and the read-back that proves it landed.

The row goes into the same audit table the rest of the service uses. Only rows with entity='demo'
are readable from the demo, so a visitor cannot read anything about a real record.
"""
from __future__ import annotations

import json

from django.db import connection


def _ensure_table() -> None:
    with connection.cursor() as cur:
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
                detail TEXT
            )
            """
        )


def write_audit_row(actor: str, entity: str, action: str, entity_id: str = "", request_id: str = "", detail=None) -> None:
    _ensure_table()
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_log (actor, entity, action, entity_id, request_id, detail) VALUES (%s,%s,%s,%s,%s,%s)",
            [actor[:120], entity[:60], action[:60], entity_id[:120], request_id[:128], json.dumps(detail, ensure_ascii=False)[:4000] if detail else None],
        )


def recent_demo_rows(limit: int = 5) -> list[dict]:
    _ensure_table()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT ts, actor, entity, action, entity_id, request_id FROM audit_log WHERE entity = 'demo' ORDER BY id DESC LIMIT %s",
            [limit],
        )
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
