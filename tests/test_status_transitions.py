import pytest
from django.urls import reverse

from orders.models import Order, OrderStatus


@pytest.mark.parametrize(
    "start, target",
    [
        ("pending", "confirmed"),
        ("pending", "cancelled"),
        ("confirmed", "in_progress"),
        ("confirmed", "cancelled"),
        ("in_progress", "completed"),
    ],
)
def test_allowed_transitions_for_staff(customer, staff, client_as, start, target):
    order = Order.objects.create(customer=customer, title="t", status=start)
    resp = client_as(staff).post(
        reverse("orders-change-status", args=[order.pk]), {"status": target}, format="json"
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["status"] == target
    order.refresh_from_db()
    assert order.status == target


@pytest.mark.parametrize(
    "start, target",
    [
        ("pending", "completed"),
        ("pending", "in_progress"),
        ("pending", "pending"),
        ("confirmed", "completed"),
        ("in_progress", "cancelled"),
        ("in_progress", "confirmed"),
        ("completed", "cancelled"),
        ("cancelled", "pending"),
        ("completed", "completed"),
    ],
)
def test_forbidden_transitions_are_rejected(customer, admin, client_as, start, target):
    order = Order.objects.create(customer=customer, title="t", status=start)
    resp = client_as(admin).post(
        reverse("orders-change-status", args=[order.pk]), {"status": target}, format="json"
    )
    assert resp.status_code == 400
    order.refresh_from_db()
    assert order.status == start


def test_unknown_status_value_is_a_validation_error(customer, staff, client_as):
    order = Order.objects.create(customer=customer, title="t")
    resp = client_as(staff).post(
        reverse("orders-change-status", args=[order.pk]), {"status": "shipped"}, format="json"
    )
    assert resp.status_code == 400


def test_full_happy_path_pending_to_completed(customer, staff, client_as):
    order = Order.objects.create(customer=customer, title="t")
    api = client_as(staff)
    for target in ["confirmed", "in_progress", "completed"]:
        resp = api.post(reverse("orders-change-status", args=[order.pk]), {"status": target}, format="json")
        assert resp.status_code == 200
    order.refresh_from_db()
    assert order.status == OrderStatus.COMPLETED
