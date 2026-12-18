"""Guided demo for the Django service: the production behaviours, driven from inside the app.

It creates no order, no booking and no notification. The only row it writes is an audit row tagged
`demo`, so a visitor cannot reach a real record through it.
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

DEMO_ACTOR = "guided-demo"
LIMIT = 3
WINDOW = 60
_hits: dict[str, deque] = defaultdict(deque)


def _client(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def page(request):
    """The guided demo page: no login, every button calls a real endpoint of this deployment."""
    return render(request, "demo.html")


def refuse(request):
    rid = getattr(request, "request_id", "") or request.META.get("HTTP_X_REQUEST_ID", "")
    return JsonResponse(
        {
            "status": 403,
            "error": "forbidden",
            "message": "the user list needs an admin role; an anonymous visitor is refused here exactly as in the real app",
            "request_id": rid,
        },
        status=403,
        json_dumps_params={"ensure_ascii": False},
    )


@csrf_exempt
def write(request):
    """One audit row, tagged demo. Nothing else is written."""
    rid = getattr(request, "request_id", "") or request.META.get("HTTP_X_REQUEST_ID", "")
    note = (request.POST.get("note") or "").strip()
    amount = request.POST.get("amount")
    if not note and amount is None:
        return JsonResponse(
            {"status": 422, "error": "validation_error", "fields": {"note": "required when no amount is given"}, "request_id": rid},
            status=422,
        )
    if amount is not None:
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return JsonResponse({"status": 422, "error": "validation_error", "fields": {"amount": "must be a number"}, "request_id": rid}, status=422)
        if amount <= 0:
            return JsonResponse({"status": 422, "error": "validation_error", "fields": {"amount": "must be greater than zero"}, "request_id": rid}, status=422)
    from .audit import write_audit_row

    write_audit_row(actor=DEMO_ACTOR, entity="demo", action="demo_write", entity_id=uuid.uuid4().hex[:8], request_id=rid, detail={"note": note or None, "amount": amount})
    return JsonResponse({"status": 201, "stored": True, "entity": "demo", "note": note or None, "amount": amount, "request_id": rid}, status=201)


def audit(request):
    """Reads back the newest demo rows, so the visitor sees the row the action just created."""
    from .audit import recent_demo_rows

    limit = max(1, min(int(request.GET.get("limit", 5)), 20))
    rows = recent_demo_rows(limit)
    return JsonResponse({"count": len(rows), "rows": rows}, json_dumps_params={"ensure_ascii": False, "default": str})


def limited(request):
    key = _client(request)
    now = time.time()
    bucket = _hits[key]
    while bucket and now - bucket[0] > WINDOW:
        bucket.popleft()
    if len(bucket) >= LIMIT:
        wait = int(WINDOW - (now - bucket[0])) + 1
        return JsonResponse(
            {"status": 429, "error": "rate_limited", "limit": LIMIT, "window_seconds": WINDOW, "retry_after_seconds": wait},
            status=429,
            headers={"Retry-After": str(wait)},
        )
    bucket.append(now)
    return JsonResponse({"status": 200, "used": len(bucket), "limit": LIMIT, "window_seconds": WINDOW})
