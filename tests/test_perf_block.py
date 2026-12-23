"""The status payload must carry response times the app measured itself, not only a CI load test.

A p95 that exists only inside a CI run is a number a visitor cannot fetch. /api/status publishes the
p50 and p95 over the last requests this process answered, with the count they are based on.
"""
from __future__ import annotations

import pytest
from django.test import Client

client = Client()


@pytest.mark.django_db
def test_the_status_payload_carries_a_server_measured_p50_and_p95():
    from config import perf

    perf.reset()
    # seven, because the first request on a fresh instance is reported on its own
    for _ in range(7):
        client.get("/api/health")

    body = client.get("/api/status/").json()
    server = body["perf"]["server"]
    assert server["requests"] >= 6, server
    assert server["p50Ms"] is not None and server["p95Ms"] is not None, server
    assert server["measuredBy"], "the page has to say who measured it"


@pytest.mark.django_db
def test_the_first_request_is_reported_separately_not_counted():
    """The first request on a fresh process opens the pooled connection, so it is not request time."""
    from config import perf

    perf.reset()
    for _ in range(4):
        client.get("/api/health")

    body = client.get("/api/status/").json()
    server = body["perf"]["server"]
    assert server["firstRequestMs"] is not None, server
    assert server["requests"] == 3, server
