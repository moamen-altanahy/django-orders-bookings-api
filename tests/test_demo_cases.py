"""The demo has to prove the ugly cases, not describe them."""
import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


def test_the_boundary_cases_are_refused_by_the_app_s_own_rule(client):
    r = client.get("/api/demo/limits/")
    assert r.status_code == 200, r.content
    cases = {c["case"]: c["status"] for c in r.json()["cases"]}
    assert cases["zero amount"] == 422
    assert cases["negative amount"] == 422
    assert cases["text where a number belongs"] == 422
    assert cases["an empty body"] == 422
    assert "a duplicate key" in cases


def test_the_empty_state_answers_with_no_rows(client):
    r = client.get("/api/demo/empty/")
    assert r.status_code == 200
    assert r.json()["rows"] == 0


def _a_customer_with_an_order():
    """The rollback case writes an order, so a customer has to exist for the probe to be real."""
    from django.contrib.auth import get_user_model

    from orders.models import Order

    user = get_user_model().objects.filter(role="customer").first()
    if user is None:
        user = get_user_model().objects.create_user(username="probe-customer", password="x", role="customer")
    if not Order.objects.filter(customer=user).exists():
        Order.objects.create(customer=user, title="an existing order, so the count starts above zero")
    return user


def test_a_failed_transaction_leaves_nothing_behind(client):
    _a_customer_with_an_order()
    r = client.get("/api/demo/rollback/")
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["error"], "the deliberate failure has to happen for this to be a rollback"
    assert body["rows_after"] == body["rows_before"]
    assert body["rolled_back"] is True


def test_the_recording_is_served_by_the_app(client):
    r = client.get("/demo/video")
    assert r.status_code == 200, r.status_code
    assert r["Content-Type"] == "video/mp4"
    body = b"".join(r.streaming_content) if getattr(r, "streaming", False) else r.content
    assert len(body) > 100_000, len(body)


def test_the_rollback_proves_the_write_landed_before_it_vanished(client):
    _a_customer_with_an_order()
    body = client.get("/api/demo/rollback/").json()
    assert body["probe_created"] is True, body
    assert body["rolled_back"] is True, body
    assert body["rows_after"] == body["rows_before"], body
