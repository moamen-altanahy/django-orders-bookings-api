from django.contrib import admin
from django.urls import include, path

from . import demo
from .views import (AuditListView, api_root, dashboard_page, demo_sample, demo_video, docs_index, docs_page,
                    error_sink, errors_summary, health, index, status_data, status_json_flat, status_page)

urlpatterns = [
    path("", index),
    path("api/", api_root),
    path("api/health", health),
    path("api/health/", health),
    path("api/status/", status_data),
    path("api/status", status_data),
    path("status.json", status_json_flat),
    path("api/audit/", AuditListView.as_view()),
    path("status", status_page),
    path("status/", status_page),
    path("docs", docs_index),
    path("docs/", docs_index),
    path("docs/<slug:name>", docs_page),
    path("demo", demo.page),
    path("demo/video", demo_video),
    path("dashboard", dashboard_page),
    path("api/demo/refuse/", demo.refuse),
    path("api/demo/write/", demo.write),
    path("api/demo/audit/", demo.audit),
    path("api/demo/limited/", demo.limited),
    path("api/demo/limits/", demo.limits),
    path("api/demo/empty/", demo.empty),
    path("api/demo/rollback/", demo.rollback),
    path("api/demo/sample/", demo_sample),
    path("api/errors/", error_sink),
    path("api/errors/summary/", errors_summary),
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("notifications.urls")),
]
