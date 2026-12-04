import pytest

pytestmark = pytest.mark.django_db


def test_index_lists_endpoints(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "Orders and Bookings API"
    assert body["status"] == "ok"
    assert "orders" in body["endpoints"]


def test_health_checks_database(client):
    r = client.get("/api/health/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": True}
