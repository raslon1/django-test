"""Logging filters shared by every handler in LOGGING."""
import logging
import threading

_local = threading.local()


def get_request_id() -> str:
    """Return the request id stamped onto the current thread, or '-'."""
    return getattr(_local, "request_id", "-")


class RequestIdFilter(logging.Filter):
    """Inject a stable `request_id` into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401
        record.request_id = get_request_id()
        return True
