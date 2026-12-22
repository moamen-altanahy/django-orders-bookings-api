"""The guided demo has to work, and the tables it writes to have to survive an older shape.

Three failures found on the deployed app, each of which made something the status page claims untrue:

* the write button posts JSON while the view read `request.POST`, so it always answered "note:
  required" no matter what the visitor sent;
* the duplicate-key case created a real order on every call and never rolled it back, so a public
  endpoint that promises to write nothing was writing;
* the audit table is created on first use, and a table left by an earlier revision keeps its old
  columns, so `CREATE TABLE IF NOT EXISTS` did nothing and the INSERT failed - which is what turned
  every order create into a 500 on the deployment.

These tests hold the three fixes.
"""
from __future__ import annotations

import pytest
from django.db import connection
from django.test import Client

client = Client()


@pytest.mark.django_db
def test_the_write_button_works_with_the_json_body_the_page_sends():
    response = client.post("/api/demo/write/", data={"note": "a visitor's note", "amount": 12.5},
                           content_type="application/json")
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["stored"] is True
    assert body["note"] == "a visitor's note"


@pytest.mark.django_db
def test_the_write_button_still_refuses_an_empty_body():
    response = client.post("/api/demo/write/", data={}, content_type="application/json")
    assert response.status_code == 422
    assert "note" in response.json()["fields"]


@pytest.mark.django_db
def test_the_limits_demo_leaves_no_row_behind():
    from orders.models import Order

    before = Order.objects.count()
    response = client.get("/api/demo/limits/")
    assert response.status_code == 200
    assert Order.objects.count() == before, "the demonstration wrote a real row"


@pytest.mark.django_db
def test_an_audit_table_from_an_older_revision_is_repaired():
    """A table with the wrong columns must not take the write down with it."""
    from config.audit import write_audit_row

    # the older shape, in the dialect this run is using: CI runs on Postgres, the local suite on
    # SQLite, and a test that only knows one of them fails in the other for the wrong reason
    older_shape = {
        "sqlite": ("CREATE TABLE audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TIMESTAMP,"
                   " actor TEXT, action TEXT)"),
        "postgresql": ("CREATE TABLE audit_log (id BIGSERIAL PRIMARY KEY, ts TIMESTAMP WITH TIME ZONE,"
                       " actor TEXT, action TEXT)"),
    }.get(connection.vendor)
    if older_shape is None:
        pytest.skip("no older-shape fixture for %s" % connection.vendor)

    with connection.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS audit_log")
        cur.execute(older_shape)

    write_audit_row(actor="someone", entity="order", action="create", entity_id="1", request_id="r1", ip="127.0.0.1")

    with connection.cursor() as cur:
        cur.execute("SELECT request_id, entity FROM audit_log ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
    assert row == ("r1", "order"), row
