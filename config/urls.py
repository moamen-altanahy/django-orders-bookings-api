from django.contrib import admin
from django.urls import include, path

from .views import api_root, health, index, status_data, status_page

urlpatterns = [
    path("", index),
    path("api/", api_root),
    path("api/health/", health),
    path("api/status/", status_data),
    path("status", status_page),
    path("status/", status_page),
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("notifications.urls")),
]
