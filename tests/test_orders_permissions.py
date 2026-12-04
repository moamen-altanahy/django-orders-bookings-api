from django.urls import reverse

from accounts.models import Role
from orders.models import Order, OrderStatus


def make_order(customer, **kwargs):
    data = {"title": "حجز صيانة", "customer": customer, "status": OrderStatus.PENDING}
    data.update(kwargs)
    return Order.objects.create(**data)


def test_anonymous_cannot_list_orders(anon_client):
    assert anon_client.get(reverse("orders-list")).status_code == 401


def test_customer_creates_order_for_self_with_pending_status(customer, client_as, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_as(customer).post(
            reverse("orders-list"),
            {"title": "حجز", "notes": "ملاحظة", "customer": 999, "status": "completed"},
            format="json",
        )
    assert resp.status_code == 201
    assert resp.data["status"] == "pending"
    assert resp.data["customer"] == customer.pk  # الحقل ده مش بيتقبل من العميل


def test_customer_sees_only_own_orders(customer, other_customer, client_as):
    mine = make_order(customer)
    make_order(other_customer)
    resp = client_as(customer).get(reverse("orders-list"))
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.data["results"]]
    assert ids == [mine.pk]


def test_customer_cannot_open_other_customers_order(customer, other_customer, client_as):
    theirs = make_order(other_customer)
    resp = client_as(customer).get(reverse("orders-detail", args=[theirs.pk]))
    assert resp.status_code == 404


def test_staff_sees_all_orders(customer, other_customer, staff, client_as):
    make_order(customer)
    make_order(other_customer)
    resp = client_as(staff).get(reverse("orders-list"))
    assert resp.status_code == 200
    assert resp.data["count"] == 2


def test_status_filter_works(customer, staff, client_as):
    make_order(customer)
    make_order(customer, status=OrderStatus.CONFIRMED)
    resp = client_as(staff).get(reverse("orders-list"), {"status": "confirmed"})
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["status"] == "confirmed"


def test_staff_cannot_edit_order_details(customer, staff, client_as):
    order = make_order(customer)
    resp = client_as(staff).patch(reverse("orders-detail", args=[order.pk]), {"title": "x"}, format="json")
    assert resp.status_code == 403


def test_admin_can_edit_and_delete_orders(customer, admin, client_as):
    order = make_order(customer)
    api = client_as(admin)
    resp = api.patch(reverse("orders-detail", args=[order.pk]), {"title": "اسم جديد"}, format="json")
    assert resp.status_code == 200
    assert resp.data["title"] == "اسم جديد"
    assert api.delete(reverse("orders-detail", args=[order.pk])).status_code == 204


def test_customer_cannot_delete_or_edit_orders(customer, client_as):
    order = make_order(customer)
    api = client_as(customer)
    assert api.delete(reverse("orders-detail", args=[order.pk])).status_code == 403
    assert api.patch(reverse("orders-detail", args=[order.pk]), {"title": "x"}, format="json").status_code == 403


def test_status_cannot_be_set_through_order_update(customer, admin, client_as):
    order = make_order(customer)
    resp = client_as(admin).patch(
        reverse("orders-detail", args=[order.pk]), {"status": "completed"}, format="json"
    )
    assert resp.status_code == 200
    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING


def test_customer_can_cancel_own_pending_order(customer, client_as, django_capture_on_commit_callbacks):
    order = make_order(customer)
    with django_capture_on_commit_callbacks(execute=True):
        resp = client_as(customer).post(
            reverse("orders-change-status", args=[order.pk]), {"status": "cancelled"}, format="json"
        )
    assert resp.status_code == 200
    assert resp.data["status"] == "cancelled"


def test_customer_cannot_cancel_confirmed_order(customer, client_as):
    order = make_order(customer, status=OrderStatus.CONFIRMED)
    resp = client_as(customer).post(
        reverse("orders-change-status", args=[order.pk]), {"status": "cancelled"}, format="json"
    )
    assert resp.status_code == 403
    order.refresh_from_db()
    assert order.status == OrderStatus.CONFIRMED


def test_customer_cannot_confirm_own_order(customer, client_as):
    order = make_order(customer)
    resp = client_as(customer).post(
        reverse("orders-change-status", args=[order.pk]), {"status": "confirmed"}, format="json"
    )
    assert resp.status_code == 403


def test_customer_cannot_change_status_of_other_customer(customer, other_customer, client_as):
    order = make_order(other_customer)
    resp = client_as(customer).post(
        reverse("orders-change-status", args=[order.pk]), {"status": "cancelled"}, format="json"
    )
    assert resp.status_code == 404
    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING


def test_staff_and_admin_roles_are_recognised(staff, admin):
    assert staff.role == Role.STAFF
    assert admin.role == Role.ADMIN
