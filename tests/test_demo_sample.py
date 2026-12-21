"""The public sample endpoint: no token, no writes, and never a real customer's row."""
from __future__ import annotations

from accounts.models import Role
from orders.models import Order


def test_it_answers_without_a_token(client, db):
    r = client.get("/api/demo/sample/")
    assert r.status_code == 200, r.status_code
    body = r.json()
    assert {"total", "rows"} <= set(body), body


def test_it_writes_nothing(client, db):
    before = Order.objects.count()
    for _ in range(3):
        client.get("/api/demo/sample/")
    assert Order.objects.count() == before


def test_it_returns_the_demo_customers_orders_and_never_a_real_one(client, make_user):
    demo = make_user("customer.sample", role=Role.CUSTOMER)
    real = make_user("someone.real", role=Role.CUSTOMER)
    Order.objects.create(customer=demo, title="Bathroom renovation (demo)")
    Order.objects.create(customer=real, title="Private job")

    body = client.get("/api/demo/sample/").json()
    assert body["total"] == 1, body
    titles = [row["title"] for row in body["rows"]]
    assert titles == ["Bathroom renovation (demo)"], titles
