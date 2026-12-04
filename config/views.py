from django.db import connection
from django.shortcuts import render
from django.http import JsonResponse


def _db_ok():
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return True
    except Exception:
        return False


def index(request):
    """الصفحة الرئيسية: وصف الخدمة وحالة قاعدة البيانات."""
    return render(request, "index.html")


def api_root(request):
    """وصف الخدمة وقائمة المسارات في صيغة JSON."""
    return JsonResponse(
        {
            "service": "Orders and Bookings API",
            "status": "ok" if _db_ok() else "degraded",
            "auth": "JWT: POST /api/auth/login/ then send Authorization: Bearer <access>",
            "endpoints": {
                "register": "POST /api/auth/register/",
                "login": "POST /api/auth/login/",
                "refresh": "POST /api/auth/refresh/",
                "me": "GET /api/auth/me/",
                "users": "GET/POST /api/users/ (admin)",
                "user_detail": "GET/PATCH /api/users/{id}/ (admin)",
                "orders": "GET/POST /api/orders/",
                "order_detail": "GET/PATCH/DELETE /api/orders/{id}/",
                "order_status": "POST /api/orders/{id}/status/",
                "notifications": "GET /api/notifications/",
                "notification_read": "POST /api/notifications/{id}/read/",
                "health": "GET /api/health/",
            },
            "limits": "Per-user rate limit, 429 with Retry-After when exceeded",
        },
        json_dumps_params={"ensure_ascii": False},
    )


def health(request):
    ok = _db_ok()
    return JsonResponse({"status": "ok" if ok else "degraded", "database": ok}, status=200 if ok else 503)
