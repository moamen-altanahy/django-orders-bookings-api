"""Integration tests: the API against a real Postgres, not SQLite.

The unit suite runs on whatever engine is configured. These four prove the things SQLite cannot:
that the deployment is on Postgres at all, that a case-insensitive search really goes through the
database, that the seed command is idempotent there, and that the audit log is closed to strangers.

Skipped when the configured engine is not Postgres, so a laptop run without a database stays quiet
rather than red. CI runs them against the Postgres service container on every push.
"""
from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection

from accounts.models import Role

pytestmark = pytest.mark.integration

needs_pg = pytest.mark.skipif(
    connection.vendor != "postgresql",
    reason="not a Postgres run: integration tests only run against a real Postgres",
)


@needs_pg
def test_health_reports_the_real_engine(db, client):
    body = client.get("/api/health/").json()
    assert body["status"] == "ok", body
    assert body["database"] is True, body
    assert body["database_engine"] == "postgresql", body


@needs_pg
def test_search_is_case_insensitive_in_the_database(db, make_user, client_as):
    from orders.models import Order

    user = make_user("integration.search", role=Role.ADMIN)
    Order.objects.create(customer=user, title="Bathroom RENOVATION quote")
    Order.objects.create(customer=user, title="Kitchen quote")

    r = client_as(user).get("/api/orders/?search=renovation")
    assert r.status_code == 200, r.status_code
    titles = [row["title"] for row in r.json()["results"]]
    assert titles == ["Bathroom RENOVATION quote"], titles


@needs_pg
def test_the_seed_command_changes_nothing_the_second_time(db):
    from orders.models import Order

    call_command("seed_demo", verbosity=0)
    first = Order.objects.count()
    assert first > 0
    call_command("seed_demo", verbosity=0)
    assert Order.objects.count() == first


@needs_pg
def test_the_audit_log_is_closed_to_anonymous_callers(anon_client):
    r = anon_client.get("/api/audit/")
    assert r.status_code in (401, 403), r.status_code
