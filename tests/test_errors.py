"""The error table the monitoring check reads has to actually fill and count."""
from __future__ import annotations


def test_a_reported_error_is_counted(client, db):
    from config.errors import error_count

    before = error_count(24)
    assert before is not None

    r = client.post(
        "/api/errors/",
        data='{"message": "demo: a broken button", "stack": "at demo.js:1", "path": "/demo"}',
        content_type="application/json",
    )
    assert r.status_code == 202, r.status_code
    assert r.json()["stored"] is True

    after = error_count(24)
    assert after == before + 1


def test_the_summary_is_a_count_and_nothing_else(client, db):
    client.post("/api/errors/", data='{"message": "another one"}', content_type="application/json")
    body = client.get("/api/errors/summary/").json()
    assert set(body) == {"count"}
    assert body["count"] >= 1


def test_an_empty_report_is_refused(client, db):
    r = client.post("/api/errors/", data="{}", content_type="application/json")
    assert r.status_code == 400
