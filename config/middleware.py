"""One request, one id.

Every response carries X-Request-ID. A 5xx is logged with the same id, so a report
can be traced to the log line without guessing.
"""

import logging
import time
import uuid

logger = logging.getLogger("api.requests")

HEADER = "X-Request-ID"


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = request.headers.get(HEADER) or uuid.uuid4().hex
        started = time.monotonic()
        response = self.get_response(request)
        response[HEADER] = request.request_id
        # The app's own pages and the Swagger bundle it would load from jsDelivr, nothing else.
        response.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data:; "
            "connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
        )
        elapsed_ms = int((time.monotonic() - started) * 1000)
        if response.status_code >= 500:
            logger.error(
                "request failed",
                extra={
                    "request_id": request.request_id,
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "duration_ms": elapsed_ms,
                },
            )
        return response
