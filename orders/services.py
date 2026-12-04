"""منطق تغيير حالة الطلب والصلاحيات بتاعته. الـ views بتنادي هنا."""

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Role
from notifications.tasks import send_order_notification

from .models import Order, OrderStatus

S = OrderStatus

# الحالات اللي تقدر تروح لها كل حالة. أي انتقال مش هنا بيترفض.
ALLOWED_TRANSITIONS = {
    S.PENDING: {S.CONFIRMED, S.CANCELLED},
    S.CONFIRMED: {S.IN_PROGRESS, S.CANCELLED},
    S.IN_PROGRESS: {S.COMPLETED},
    S.COMPLETED: set(),
    S.CANCELLED: set(),
}


def change_status(order_id, new_status, actor):
    """يغير حالة الطلب بعد ما يتأكد من الصلاحية والانتقال، ويبعت إشعار بعد الـ commit."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)

        if actor.role == Role.CUSTOMER:
            if order.customer_id != actor.id:
                raise PermissionDenied("مش مسموح تعدل طلب مش بتاعك.")
            if not (order.status == S.PENDING and new_status == S.CANCELLED):
                raise PermissionDenied("العميل يقدر يلغي طلبه وهو لسه في الانتظار بس.")
        elif actor.role not in (Role.STAFF, Role.ADMIN):
            raise PermissionDenied("مش مسموح بتغيير الحالة.")

        if new_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
            raise ValidationError(
                {"status": f"مش ممكن تغير الحالة من '{order.status}' لـ '{new_status}'."}
            )

        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
        order_pk = order.pk
        transaction.on_commit(
            lambda: send_order_notification.delay(order_pk, "status_changed")
        )
    return order
