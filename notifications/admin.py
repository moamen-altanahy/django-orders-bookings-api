from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["id", "recipient", "event", "is_read", "created_at"]
    list_filter = ["event", "is_read"]
