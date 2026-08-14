"""Request-scoped middleware: assigns a stable request id to every HTTP request.

The id is exposed to log records via the `RequestIdFilter` so the
`apps` logger can correlate log lines with the originating request.
"""
import logging
import uuid

from .request_logging import bind_request_id

logger = logging.getLogger("apps.request")


class RequestIdMiddleware:
    """Attach a UUID4 `request_id` to every incoming request."""

    HEADER = "HTTP_X_REQUEST_ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.META.get(self.HEADER) or uuid.uuid4().hex[:12]
        request.request_id = request_id  # type: ignore[attr-defined]
        with bind_request_id(request_id):
            response = self.get_response(request)
        response["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware:
    """Log a single INFO line per request with method, path and status."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        with bind_request_id(getattr(request, "request_id", "-")):
            response = self.get_response(request)
        # Log outside the binding so we still record the outcome, but with
        # the id it had been stamped with during processing.
        if response.status_code >= 500:
            level = logging.ERROR
        elif response.status_code >= 400:
            level = logging.WARNING
        else:
            level = logging.INFO
        logger.log(
            level,
            "%s %s -> %s",
            request.method,
            request.get_full_path(),
            response.status_code,
        )
        return response

