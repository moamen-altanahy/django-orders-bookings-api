import json
import os
import time
from pathlib import Path

from django.db import connection
from django.shortcuts import render
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from django.http import JsonResponse

ROOT = Path(__file__).resolve().parent.parent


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
    # which database this deployment is actually on, without credentials: a staging project that
    # silently fell back to SQLite looks healthy and answers nothing, so say it out loud
    url = os.environ.get("DATABASE_URL", "")
    host = ""
    if url:
        try:
            from urllib.parse import urlparse

            host = urlparse(url).hostname or ""
        except Exception:  # noqa: BLE001
            host = ""
    payload = {
        "status": "ok" if ok else "degraded",
        "database": ok,
        # sqlite here would mean the deployment fell back to a file: say which engine answered
        "database_engine": connection.vendor,
        "database_url_set": bool(url),
        "database_host": host,
        # the commit this instance is running: Vercel sets VERCEL_GIT_COMMIT_SHA, nothing sets GIT_COMMIT
        "commit": os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("GIT_COMMIT") or None,
    }
    return JsonResponse(payload, status=200 if ok else 503)


# ------------------------------------------------------------------ errors
# A browser that hits an error posts it here, and the count is public so a scheduled check can read
# it without a token. Only the count is public: the messages stay behind the admin audit view.
def error_sink(request):
    import json as _json

    if request.method != "POST":
        return JsonResponse({"detail": "POST only"}, status=405)
    try:
        body = _json.loads(request.body or b"{}")
    except Exception:  # noqa: BLE001
        body = {}
    message = str(body.get("message") or "")[:4000]
    if not message:
        return JsonResponse({"stored": False, "detail": "message is required"}, status=400)
    try:
        from config.errors import record_error

        record_error(
            message=message,
            stack=str(body.get("stack") or ""),
            path=str(body.get("path") or request.path),
            request_id=getattr(request, "request_id", ""),
            user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:300],
        )
    except Exception:  # noqa: BLE001 - storing it is best effort; the log already has it
        return JsonResponse({"stored": False}, status=202)
    return JsonResponse({"stored": True}, status=202)


def errors_summary(request):
    from config.errors import error_count

    return JsonResponse({"count": error_count(24)}, json_dumps_params={"ensure_ascii": False})


# ------------------------------------------------------------------ sample rows
# Item 1 asks a visitor to see a real database behind a real API. The order list needs a token, so
# this answers without one: the count and the five newest orders of the seeded demo customers, the
# accounts `manage.py seed_demo` creates. It never writes, and it never touches a real customer's row.
def demo_sample(request):
    from orders.models import Order

    qs = Order.objects.filter(customer__username__startswith="customer.").order_by("-id")
    rows = [
        {"id": order.id, "title": order.title, "status": order.status,
         "created_at": order.created_at.isoformat()}
        for order in qs[:5]
    ]
    return JsonResponse(
        {"total": qs.count(), "rows": rows, "source": "seeded demo customers"},
        json_dumps_params={"ensure_ascii": False},
    )


# ------------------------------------------------------------------ status page
# The numbers come from status.json, which CI writes from the real test, coverage and load output.
# Nothing here is typed by hand, and the page is part of the app so no catch-all can hide it.
def _read_json(name, default):
    try:
        return json.loads((ROOT / name).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a missing file is normal before the first CI run
        return default


def _numbers_url() -> str:
    """CI publishes the numbers to a branch no Vercel project watches, so that commit costs no
    deployment record at all. main would trigger a build and a canceled record on every run."""
    branch = os.environ.get("NUMBERS_BRANCH", "status")
    return "https://raw.githubusercontent.com/moamen-altanahy/django-orders-bookings-api/%s/status.json" % branch
_NUMBERS = {"at": 0.0, "data": None, "source": "baked"}


def _numbers():
    """CI commits its numbers with [skip ci], so that commit is never deployed: read them at
    request time instead, and keep the copy baked into this build as the fallback."""
    import urllib.request

    now = time.time()
    if _NUMBERS["data"] is not None and now - _NUMBERS["at"] < 60:
        return _NUMBERS["data"], _NUMBERS["source"]
    try:
        with urllib.request.urlopen(_numbers_url(), timeout=2) as fh:
            data = json.loads(fh.read().decode("utf-8"))
        # the file is the bare numbers object here and wrapped under "ci" in other repos: take both
        if isinstance(data, dict) and isinstance(data.get("ci"), dict):
            data = data["ci"]
        _NUMBERS.update({"at": now, "data": data, "source": "live"})
        return data, "live"
    except Exception:  # noqa: BLE001 - offline or the file is gone: the baked copy still answers
        data = _read_json("status.json", {"generated": False})
        if isinstance(data, dict) and isinstance(data.get("ci"), dict):
            data = data["ci"]
        _NUMBERS.update({"at": now, "data": data, "source": "baked"})
        return data, "baked"


def status_data(request):
    from config.errors import error_count

    numbers, numbers_source = _numbers()
    started = time.perf_counter()
    ok = _db_ok()
    db_ms = round((time.perf_counter() - started) * 1000, 1)
    return JsonResponse(
        {
            "app": "django-orders-bookings-api",
            # the commit this build was made from, beside the commit the numbers came from
            "build": {"commit": os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("GIT_COMMIT") or None},
            "ci": numbers,
            # where those numbers came from: the latest run over the network, or the copy baked into this build
            "numbersSource": numbers_source,
            "live": {
                "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "status": "ok" if ok else "degraded",
                "checks": {"db": {"ok": ok, "ms": db_ms}},
                "commit": os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("GIT_COMMIT") or "dev",
            },
            # the count the scheduled monitor watches, so the page and the alert agree
            "errors24h": error_count(24),
            "whatsNew": _read_json("docs/whats-new.json", {}).get("items", [])[:12],
        },
        json_dumps_params={"ensure_ascii": False},
    )


STATUS_ALLOWED_ORIGIN = os.environ.get("STATUS_ALLOWED_ORIGIN", "https://moamen-altanahy.github.io")


def status_json_flat(request):
    """The numbers on their own, for the portfolio page to read at load time: the same content as
    the "ci" block of /api/status, bare, and readable from the portfolio origin."""
    data, source = _numbers()
    body = dict(data) if isinstance(data, dict) else {"generated": False}
    body["numbersSource"] = source
    return JsonResponse(body, headers={
        "Access-Control-Allow-Origin": STATUS_ALLOWED_ORIGIN,
        "Cache-Control": "no-store",
    })


def demo_video(request):
    """The walkthrough recording, served by the app itself so the link on the status page is real."""
    from django.http import FileResponse, Http404

    path = Path(__file__).resolve().parent.parent / "docs" / "walkthrough-video.mp4"
    if not path.exists():
        raise Http404("no recording is stored in this repository")
    return FileResponse(open(path, "rb"), content_type="video/mp4")


def status_page(request):
    """Public page: no login, no API key, every number read from status.json and a live db check."""
    return render(request, "status.html")


class AuditListView(APIView):
    """The audit log, for an admin only. There is no route that edits or deletes a row."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        from config.audit import recent_rows

        raw = request.query_params.get("limit", "50")
        rows = recent_rows(int(raw) if str(raw).isdigit() else 50)
        return JsonResponse({"count": len(rows), "rows": rows},
                            json_dumps_params={"ensure_ascii": False, "default": str})
