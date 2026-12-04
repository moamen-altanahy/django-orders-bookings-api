import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)


def build_message(order, event):
    if event == "created":
        return f"تم استلام طلبك #{order.pk}: {order.title}. حالته دلوقتي: {order.get_status_display()}."
    if event == "status_changed":
        return f"تم تحديث حالة طلبك #{order.pk} إلى: {order.get_status_display()}."
    return f"فيه تحديث على طلبك #{order.pk}."


@shared_task(name="notifications.send_order_notification")
def send_order_notification(order_id, event):
    """بيتنفذ في الخلفية عن طريق Celery: بيسجل الإشعار في الداتابيز وبيبعت إيميل لو العميل عنده إيميل."""
    from orders.models import Order

    try:
        order = Order.objects.select_related("customer").get(pk=order_id)
    except Order.DoesNotExist:
        logger.warning("order %s not found for notification event %s", order_id, event)
        return None

    message = build_message(order, event)
    notification = Notification.objects.create(
        recipient=order.customer,
        order=order,
        event=event,
        message=message,
    )

    if order.customer.email:
        try:
            send_mail(
                subject=f"طلب #{order.pk}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[order.customer.email],
                fail_silently=False,
            )
        except Exception:  # الإشعار اتسجل في الداتابيز، فالفشل في الإيميل بيتسجل بس من غير إعادة
            logger.exception("failed to send email for notification %s", notification.pk)

    return notification.pk
