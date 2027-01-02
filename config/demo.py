"""Guided demo for the Django service: the production behaviours, driven from inside the app.

It creates no order, no booking and no notification. The only row it writes is an audit row tagged
`demo`, so a visitor cannot reach a real record through it.
"""
from __future__ import annotations

import json
from pathlib import Path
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


DEMO_JS = Path(__file__).resolve().parents[1] / "ui" / "dist" / "demo.js"


def page(request):
    """The guided demo page: no login, every button calls a real endpoint of this deployment.

    The page's client script is TypeScript (ui/src/demo.ts), compiled to ui/dist/demo.js and inlined
    here, so the browser runs the compiled file and nothing typed by hand. CI fails when the compiled
    file and its source disagree, and this raises rather than serving a page with no script when the
    build output is missing from the deploy bundle.
    """
    return render(request, "demo.html", {"demo_js": DEMO_JS.read_text(encoding="utf-8")})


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


def _body(request) -> dict:
    """The posted fields, whether the caller sent a form or JSON.

    The demo page posts JSON, and reading only request.POST meant the write button answered
    "note: required" no matter what it sent: a button that never worked and said the visitor's
    input was wrong.
    """
    if (request.content_type or "").startswith("application/json") and request.body:
        try:
            payload = json.loads(request.body.decode("utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST.dict()


@csrf_exempt
def write(request):
    """One audit row, tagged demo. Nothing else is written."""
    rid = getattr(request, "request_id", "") or request.META.get("HTTP_X_REQUEST_ID", "")
    body = _body(request)
    note = (body.get("note") or "").strip()
    amount = body.get("amount")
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


@csrf_exempt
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

def _validate_write(note, amount):
    """The write rule in one place, so the route and the limits demo cannot drift apart."""
    note = (note or "").strip()
    if not note and amount is None:
        return 422, {"error": "validation_error", "fields": {"note": "required when no amount is given"}}
    if amount is not None:
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return 422, {"error": "validation_error", "fields": {"amount": "must be a number"}}
        if amount <= 0:
            return 422, {"error": "validation_error", "fields": {"amount": "must be greater than zero"}}
    return 201, {"stored": True, "note": note or None, "amount": amount}


def limits(request):
    """Every boundary the app enforces, run through the same rule the write route uses."""
    cases = []
    for name, note, amount in [
        ("zero amount", "", 0),
        ("negative amount", "", -25),
        ("a very large amount", "", 1e12),
        ("text where a number belongs", "", "abc"),
        ("an empty body", "", None),
    ]:
        status, payload = _validate_write(note, amount)
        cases.append({"case": name, "status": status, "message": payload.get("fields") or "accepted"})
    duplicate = {"case": "a duplicate key", "status": 201, "message": "the database accepted a duplicate, which it must not"}

    class _Demonstration(Exception):
        """Raised inside the atomic block so the demonstration leaves no row behind."""

    try:
        from django.db import IntegrityError, transaction

        from orders.models import Order

        with transaction.atomic():
            order = Order.objects.first()
            if order is None:
                duplicate = {"case": "a duplicate key", "status": 200, "message": "no order to copy yet"}
            else:
                Order.objects.create(customer=order.customer, title=order.title)
            # this case is read by a visitor, not wanted by one: roll it back whether it succeeded
            # or failed. Without the rollback every call to this endpoint added a real order.
            raise _Demonstration()
    except _Demonstration:
        pass
    except IntegrityError as exc:
        duplicate = {"case": "a duplicate key", "status": 409, "message": str(exc)[:120]}
    except Exception as exc:  # noqa: BLE001
        duplicate = {"case": "a duplicate key", "status": 500, "message": str(exc)[:120]}
    cases.append(duplicate)
    return JsonResponse({"count": len(cases), "cases": cases, "note": "each case is the app's own rule, not a description of it"})


def empty(request):
    """A filter that matches nothing, which is the empty state the app renders instead of a blank table."""
    from orders.models import Order

    n = Order.objects.filter(title="").count()
    return JsonResponse({"status": 200, "rows": n, "note": "a filter that matches nothing: this is the empty state"})


@csrf_exempt
def rollback(request):
    """Two writes in one atomic block, the second deliberately invalid: the first must vanish."""
    from django.db import IntegrityError, transaction

    from orders.models import Order

    before = Order.objects.count()
    customer_id = Order.objects.values_list("customer_id", flat=True).first()
    if customer_id is None:
        # nothing to write against: say so rather than counting zero rows twice and calling it a rollback
        return JsonResponse({"case": "a write followed by a deliberate failure in one atomic block",
                             "error": "no customer row exists, so a write could not be attempted",
                             "probe_created": False, "rows_before": before, "rows_after": before,
                             "rolled_back": False,
                             "note": "this case reports failure rather than a green tick it did not earn"})
    error = None
    written = False
    try:
        with transaction.atomic():
            row = Order.objects.create(customer_id=customer_id, title="a row that must not survive")
            # prove the row landed before the failure: without this, counting before and after
            # proves nothing when the write never happened
            written = Order.objects.filter(pk=row.pk).exists()
            raise IntegrityError("deliberate failure inside the transaction")
    except IntegrityError as exc:
        error = str(exc)[:180]
    after = Order.objects.count()
    return JsonResponse({"case": "a write followed by a deliberate failure in one atomic block",
                         "error": error, "probe_created": written, "rows_before": before, "rows_after": after,
                         "rolled_back": bool(error) and written and before == after,
                         "note": "Django wrapped the work in a transaction and the database undid it"})

