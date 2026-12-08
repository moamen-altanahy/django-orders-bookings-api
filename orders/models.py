from django.conf import settings
from django.db import models


class OrderStatus(models.TextChoices):
    PENDING = "pending", "في الانتظار"
    CONFIRMED = "confirmed", "مؤكد"
    IN_PROGRESS = "in_progress", "قيد التنفيذ"
    COMPLETED = "completed", "مكتمل"
    CANCELLED = "cancelled", "ملغي"


class Order(models.Model):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True, default="")
    scheduled_at = models.DateTimeField(null=True, blank=True, help_text="ميعاد الحجز لو فيه")
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        # القوائم بتتفلتر بالعميل والحالة وبتترتب بالتاريخ، فالفهارس دي بتغطي
        # استعلامات القائمة من غير ما الداتابيز تقرا الجدول كله مع بيانات أكبر
        indexes = [
            models.Index(fields=["customer", "-created_at"], name="order_customer_recent_idx"),
            models.Index(fields=["status", "-created_at"], name="order_status_recent_idx"),
        ]

    def __str__(self):
        return f"Order #{self.pk} ({self.status})"
