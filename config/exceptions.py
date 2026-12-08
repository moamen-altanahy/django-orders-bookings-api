"""One shape for server errors.

4xx responses keep the field-level shape DRF gives them. Anything unhandled becomes a
fixed JSON body that leaks nothing internal, and the traceback is logged with the request id.
"""

import logging

from django.http import Http404
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

logger = logging.getLogger("api.errors")


def api_exception_handler(exc, context):
    response = drf_handler(exc, context)
    if response is not None:
        return response

    request = context.get("request")
    request_id = getattr(request, "request_id", None)
    view = context.get("view").__class__.__name__ if context.get("view") else "unknown"

    if isinstance(exc, Http404):
        return Response({"detail": "Not found."}, status=404)

    logger.exception(
        "unhandled exception in %s",
        view,
        extra={"request_id": request_id, "path": getattr(request, "path", None)},
    )
    return Response(
        {
            "error": {
                "code": "server_error",
                "message": "An unexpected error happened. The request id is in the X-Request-ID header.",
                "request_id": request_id,
            }
        },
        status=500,
    )
