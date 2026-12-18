"""Tests for the hardening pass: input validation, request limits, auth throttling,
security headers and the server-error shape."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role
from config.exceptions import api_exception_handler
from orders.models import Order, OrderStatus

PASSWORD = "StrongPass123!"


def _orders(api, params=None):
    return api.get(reverse("orders-list"), params or {})


def test_unknown_status_filter_returns_400(client_as, make_user):
    api = client_as(make_user("staff_filter", Role.STAFF))
    resp = _orders(api, {"status": "not_a_status"})
    assert resp.status_code == 400
    assert "status" in resp.data


def test_known_status_filter_still_works(client_as, make_user):
    user = make_user("staff_ok", Role.STAFF)
    customer = make_user("cust_ok", Role.CUSTOMER)
    Order.objects.create(customer=customer, title="A", status=OrderStatus.PENDING)
    Order.objects.create(customer=customer, title="B", status=OrderStatus.COMPLETED)
    resp = _orders(client_as(user), {"status": OrderStatus.PENDING})
    assert resp.status_code == 200
    assert [row["title"] for row in resp.data["results"]] == ["A"]


def test_search_filter_and_length_cap(client_as, make_user):
    user = make_user("staff_search", Role.STAFF)
    customer = make_user("cust_search", Role.CUSTOMER)
    Order.objects.create(customer=customer, title="Install a door")
    Order.objects.create(customer=customer, title="Fix a tap")
    api = client_as(user)
    found = _orders(api, {"search": "door"})
    assert found.status_code == 200
    assert [row["title"] for row in found.data["results"]] == ["Install a door"]
    too_long = _orders(api, {"search": "x" * 101})
    assert too_long.status_code == 400
    assert "search" in too_long.data


def test_date_filters_are_validated(client_as, make_user):
    user = make_user("staff_dates", Role.STAFF)
    api = client_as(user)
    bad = _orders(api, {"created_after": "12/03/2026"})
    assert bad.status_code == 400
    assert "created_after" in bad.data
    good = _orders(api, {"created_after": "2026-01-01", "created_before": "2026-12-31"})
    assert good.status_code == 200


def test_customer_filter_is_staff_only(client_as, make_user):
    customer = make_user("cust_cid", Role.CUSTOMER)
    staff = make_user("staff_cid", Role.STAFF)
    denied = _orders(client_as(customer), {"customer_id": customer.pk})
    assert denied.status_code == 400
    assert "customer_id" in denied.data
    bad_value = _orders(client_as(staff), {"customer_id": "abc"})
    assert bad_value.status_code == 400


def test_page_size_is_capped(client_as, make_user):
    user = make_user("staff_pages", Role.STAFF)
    customer = make_user("cust_pages", Role.CUSTOMER)
    Order.objects.bulk_create(
        [Order(customer=customer, title=f"order {i}") for i in range(120)]
    )
    api = client_as(user)
    capped = _orders(api, {"page_size": 1000})
    assert capped.status_code == 200
    assert len(capped.data["results"]) == 100
    small = _orders(api, {"page_size": 5})
    assert len(small.data["results"]) == 5
    assert small.data["count"] == 120


def test_out_of_range_page_is_a_404(client_as, make_user):
    user = make_user("staff_page2", Role.STAFF)
    resp = _orders(client_as(user), {"page": 99})
    assert resp.status_code == 404


def test_login_attempts_are_rate_limited(make_user):
    make_user("login_target", Role.CUSTOMER)
    api = APIClient()
    url = reverse("login")
    statuses = [
        api.post(url, {"username": "login_target", "password": "wrong-pass"}, format="json").status_code
        for _ in range(11)
    ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429


def test_only_json_bodies_are_accepted(client_as, make_user):
    user = make_user("staff_parser", Role.CUSTOMER)
    resp = client_as(user).post(reverse("orders-list"), {"title": "x"})
    assert resp.status_code == 415


def test_request_id_header_is_returned(client_as, make_user):
    user = make_user("staff_rid", Role.STAFF)
    resp = _orders(client_as(user))
    assert resp["X-Request-ID"]
    echoed = _orders(client_as(user))
    assert echoed["X-Request-ID"]


def test_request_id_is_echoed_back(client_as, make_user):
    user = make_user("staff_rid2", Role.STAFF)
    resp = client_as(user).get(reverse("orders-list"), HTTP_X_REQUEST_ID="abc123")
    assert resp["X-Request-ID"] == "abc123"


def test_security_headers_are_set(client_as, make_user):
    user = make_user("staff_headers", Role.STAFF)
    resp = _orders(client_as(user))
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert resp["X-Frame-Options"] == "DENY"
    assert resp["Referrer-Policy"] == "same-origin"


def test_unhandled_error_gets_a_json_envelope():
    response = api_exception_handler(RuntimeError("boom"), {"request": None, "view": None})
    assert response.status_code == 500
    assert response.data["error"]["code"] == "server_error"
    assert "request_id" in response.data["error"]
    assert "boom" not in str(response.data)


@pytest.mark.django_db
def test_indexes_exist_on_orders_table():
    from django.db import connection

    # the query has to work on whichever database this suite runs against: SQLite locally, PostgreSQL in CI
    with connection.cursor() as cur:
        if connection.vendor == "postgresql":
            cur.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'orders_order'")
        else:
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='orders_order'"
            )
        names = {row[0] for row in cur.fetchall()}
    assert "order_customer_recent_idx" in names
    assert "order_status_recent_idx" in names
