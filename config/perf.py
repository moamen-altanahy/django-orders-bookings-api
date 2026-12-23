"""Server-side response times, so the p95 on the status page is measured where the work happens.

The load test measures from a client outside the deployment: it includes the network, and it only
exists inside a CI run. This records the duration of every /api request this process answers, keeps
the last few hundred, and /api/status publishes the p50 and p95 from them. A visitor can fetch that
number; nobody has to trust a CI log to see it.

The window is per instance: on a serverless plan each instance keeps its own samples and starts empty,
which is why the status page says how many requests the number is based on.
"""
from __future__ import annotations

import threading
import time
from collections import deque

WINDOW = 500
_samples: deque = deque(maxlen=WINDOW)
_first: dict = {}
_lock = threading.Lock()


def record(path: str, ms: float, status: int | None = None) -> None:
    """Keep the sample, except the very first one: it opens the pooled database connection.

    A fresh instance answers its first /api request only after opening the connection, and that setup
    shows up in the timing as a second or two of latency no later request pays. Counting it in the p50
    and p95 would make the app's own number look like the load test's worst case. So the first request
    is recorded on its own and reported separately, and the percentiles are over the requests after it.
    """
    with _lock:
        if not _samples and "ms" not in _first:
            _first.update({"ms": round(float(ms), 1), "path": path, "at": time.time()})
            return
        _samples.append((time.time(), path, float(ms), status))


def reset() -> None:
    with _lock:
        _samples.clear()
        _first.clear()


def _percentile(values: list[float], pct: float):
    if not values:
        return None
    ordered = sorted(values)
    index = int(round((pct / 100.0) * (len(ordered) - 1)))
    return round(ordered[max(0, min(len(ordered) - 1, index))], 1)


def report() -> dict:
    with _lock:
        items = list(_samples)
        first = dict(_first)
    timings = [item[2] for item in items]
    return {
        "requests": len(items),
        "firstRequestMs": first.get("ms"),
        "firstRequestPath": first.get("path"),
        "window": WINDOW,
        "p50Ms": _percentile(timings, 50),
        "p95Ms": _percentile(timings, 95),
        "maxMs": round(max(timings), 1) if timings else None,
        "errors": sum(1 for item in items if (item[3] or 200) >= 500),
        "measuredBy": "the app itself, per instance",
    }


class TimingMiddleware:
    """Times every /api request and keeps the sample."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or ""
        if not path.startswith("/api"):
            return self.get_response(request)
        started = time.perf_counter()
        try:
            response = self.get_response(request)
        finally:
            record(path, (time.perf_counter() - started) * 1000.0,
                   getattr(locals().get("response", None), "status_code", None))
        return response
