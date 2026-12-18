"""The audit trail, proven: a business write leaves a row naming who, what, which record, from which
IP and under which request id; a normal user cannot read the log; an admin can."""
import pytest
from django.urls import reverse

from accounts.models import Role
from config.audit import recent_rows
from orders.models import Order, OrderStatus


@pytest.mark.django_db
def test_creating_an_order_writes_an_audit_row(customer, client_as):
    before = len(recent_rows(200))
    resp = client_as(customer).post(reverse("orders-list"), {"title": "audit me"}, format="json")
    assert resp.status_code == 201, resp.content
    rows = recent_rows(200)
    assert len(rows) == before + 1
    newest = rows[0]
    assert newest["actor"] == customer.username
    assert newest["entity"] == "order"
    assert newest["action"] == "create"
    assert newest["entity_id"] == str(resp.data["id"])
    assert newest["request_id"], "the row must carry the request id it was written under"
    assert "ip" in newest


@pytest.mark.django_db
def test_a_status_change_writes_an_audit_row(customer, staff, client_as):
    order = Order.objects.create(customer=customer, title="move me", status=OrderStatus.PENDING)
    resp = client_as(staff).post(reverse("orders-change-status", args=[order.pk]), {"status": "confirmed"}, format="json")
    assert resp.status_code == 200, resp.content
    newest = recent_rows(200)[0]
    assert newest["action"] == "status_change"
    assert newest["entity_id"] == str(order.pk)


@pytest.mark.django_db
def test_a_normal_user_cannot_read_the_audit_log(customer, client_as):
    resp = client_as(customer).get("/api/audit/")
    assert resp.status_code == 403
    assert "rows" not in resp.json()


@pytest.mark.django_db
def test_an_admin_can_read_the_audit_log(admin, customer, client_as):
    Order.objects.create(customer=customer, title="visible to admin", status=OrderStatus.PENDING)
    client_as(customer).post(reverse("orders-list"), {"title": "written by the customer"}, format="json")
    resp = client_as(admin).get("/api/audit/?limit=10")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] >= 1
    assert any(row["entity"] == "order" for row in body["rows"])
