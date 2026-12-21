"""End-to-end suite: the app over HTTP, the way a visitor meets it.

The unit and integration suites call the views in-process. This one starts at the URL, registers a
real account, signs in with a real token, and drives the routes a person would: create an order, move
it, read the audit log, hit every demo case, and fetch the health, status and video routes. It prints
one line per case and a RESULT line the status writer reads.

    BASE_URL=http://127.0.0.1:8000 python tests/e2e.py
"""
from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
passed = 0
failed = 0
failures: list[str] = []


def call(method: str, path: str, body=None, token: str | None = None, raw: bool = False):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("content-type", "application/json")
    if token:
        req.add_header("authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            payload = response.read()
            return response.status, (payload if raw else _json(payload)), dict(response.headers)
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        return exc.code, (payload if raw else _json(payload)), dict(exc.headers)


def call_form(path: str, fields: dict):
    """The demo endpoints read form fields, the way the demo page's buttons post them."""
    import urllib.parse

    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST")
    req.add_header("content-type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, _json(response.read()), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, _json(exc.read()), dict(exc.headers)


def _json(payload: bytes):
    try:
        return json.loads(payload.decode("utf-8") or "{}")
    except Exception:  # noqa: BLE001
        return {}


def check(name: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
        print("ok   " + name)
    else:
        failed += 1
        failures.append(name + (" :: " + detail if detail else ""))
        print("FAIL " + name + (" :: " + detail if detail else ""))


def main() -> None:
    suffix = secrets.token_hex(3)
    username = "e2e_" + suffix
    password = "StrongPass123!"
    email = username + "@example.com"

    status, body, _ = call("GET", "/api/health/")
    check("health answers 200", status == 200, str(status))
    check("health reports the database", body.get("database") is True, json.dumps(body)[:200])
    check("health reports the engine", body.get("database_engine") in ("postgresql", "sqlite"), str(body.get("database_engine")))

    status, body, _ = call("GET", "/status")
    check("status page renders", status == 200, str(status))

    status, body, _ = call("GET", "/api/status/")
    check("status json answers", status == 200, str(status))
    check("status json carries the measured numbers", isinstance(body.get("ci"), dict), json.dumps(body)[:120])

    status, body, _ = call("POST", "/api/auth/register/", {"username": username, "email": email, "password": password})
    check("register a new account", status in (200, 201), str(status) + " " + json.dumps(body)[:160])

    status, body, _ = call("POST", "/api/auth/login/", {"username": username, "password": password})
    token = body.get("access")
    check("login returns an access token", status == 200 and bool(token), str(status) + " " + json.dumps(body)[:160])

    status, body, _ = call("GET", "/api/auth/me/", token=token)
    check("me answers the signed-in account", status == 200 and body.get("username") == username, json.dumps(body)[:160])

    status, body, _ = call("POST", "/api/orders/", {"title": "E2E bathroom refit", "notes": "created by the e2e suite"}, token=token)
    order_id = body.get("id")
    check("create an order", status in (200, 201) and bool(order_id), str(status) + " " + json.dumps(body)[:160])

    status, body, _ = call("GET", "/api/orders/", token=token)
    rows = body.get("results", body if isinstance(body, list) else [])
    check("the order is in the list", status == 200 and any(r.get("id") == order_id for r in rows), str(status))

    status, body, _ = call("GET", "/api/orders/?status=not-a-status", token=token)
    check("an unknown status filter is refused", status == 400, str(status))

    status, body, _ = call("GET", "/api/orders/", token=None)
    check("the order list needs a token", status in (401, 403), str(status))

    status, body, _ = call("GET", "/api/audit/")
    check("the audit log is closed to strangers", status in (401, 403), str(status))

    status, body, _ = call("GET", "/api/demo/refuse/")
    check("the demo refusal answers 403", status == 403, str(status))

    status, body, _ = call_form("/api/demo/write/", {"note": "e2e", "amount": "125"})
    check("the demo write is accepted", status in (200, 201, 202), str(status))

    status, body, _ = call("GET", "/api/demo/audit/")
    check("the demo write shows in the audit rows", status == 200 and body.get("count", 0) >= 1, json.dumps(body)[:160])

    status, body, _ = call("GET", "/api/demo/empty/")
    check("the empty case answers with an empty list", status == 200 and not body.get("results", body.get("rows", [])), str(status))

    status, body, _ = call("GET", "/api/demo/limits/")
    check("the limits case answers", status == 200, str(status))

    status, body, _ = call("GET", "/api/demo/sample/")
    check("the public sample answers with rows and a total", status == 200 and {"total", "rows"} <= set(body), json.dumps(body)[:160])

    status, body, headers = call("GET", "/demo/video", raw=True)
    ctype = {k.lower(): v for k, v in headers.items()}.get("content-type", "")
    check("the walkthrough is served as video/mp4", status == 200 and ctype.startswith("video/mp4"), str(status) + " " + str(ctype))
    check("the walkthrough is a real file", len(body) > 100_000, str(len(body)))

    status, body, _ = call("GET", "/api/errors/summary/")
    check("the error summary answers a number", status == 200 and isinstance(body.get("count"), int), json.dumps(body)[:120])

    status, body, _ = call("GET", "/api/no-such-route/")
    check("an unknown route answers 404", status == 404, str(status))

    print()
    if failures:
        print("FAILURES:")
        for line in failures:
            print(line)
    print("RESULT: %d passed, %d failed" % (passed, failed))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
