from django.core import mail
from django.urls import reverse

from notifications.models import Notification
from notifications.tasks import send_order_notification
from orders.models import Order, OrderStatus


def test_creating_order_queues_notification_for_customer(customer, client_as, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_as(customer).post(
            reverse("orders-list"), {"title": "حجز كشف"}, format="json"
        )
    assert resp.status_code == 201
    note = Notification.objects.get(recipient=customer)
    assert note.event == "created"
    assert note.order_id == resp.data["id"]
    assert f"#{resp.data['id']}" in note.message


def test_status_change_queues_notification(customer, staff, client_as, django_capture_on_commit_callbacks):
    order = Order.objects.create(customer=customer, title="t")
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_as(staff).post(
            reverse("orders-change-status", args=[order.pk]), {"status": "confirmed"}, format="json"
        )
    assert resp.status_code == 200
    note = Notification.objects.get(recipient=customer, event="status_changed")
    assert "مؤكد" in note.message


def test_email_is_sent_to_customer_in_task(customer, staff, client_as, django_capture_on_commit_callbacks):
    order = Order.objects.create(customer=customer, title="t")
    with django_capture_on_commit_callbacks(execute=True):
        client_as(staff).post(
            reverse("orders-change-status", args=[order.pk]), {"status": "confirmed"}, format="json"
        )
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [customer.email]


def test_task_with_missing_order_does_nothing(db):
    assert send_order_notification(999999, "created") is None
    assert Notification.objects.count() == 0


def test_task_builds_message_for_each_event(customer):
    order = Order.objects.create(customer=customer, title="صيانة", status=OrderStatus.IN_PROGRESS)
    pk = send_order_notification(order.pk, "status_changed")
    note = Notification.objects.get(pk=pk)
    assert "قيد التنفيذ" in note.message


def test_customer_lists_and_marks_own_notifications(customer, other_customer, client_as):
    mine = Notification.objects.create(recipient=customer, event="created", message="a")
    theirs = Notification.objects.create(recipient=other_customer, event="created", message="b")
    api = client_as(customer)

    listing = api.get(reverse("notifications-list"))
    assert listing.status_code == 200
    assert [item["id"] for item in listing.data["results"]] == [mine.pk]

    assert api.get(reverse("notifications-detail", args=[theirs.pk])).status_code == 404

    marked = api.post(reverse("notifications-mark-read", args=[mine.pk]))
    assert marked.status_code == 200
    assert marked.data["is_read"] is True
