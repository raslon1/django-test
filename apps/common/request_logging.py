"""Context manager that binds a request_id to the current thread for the duration of a request."""
import contextlib

from .log_filters import _local


@contextlib.contextmanager
def bind_request_id(request_id: str):
    """Temporarily store `request_id` on the local thread.

    Used by the request lifecycle middleware to ensure every log record
    produced while handling a Django/Ninja request carries the same id.
    """
    prev = getattr(_local, "request_id", None)
    _local.request_id = request_id
    try:
        yield
    finally:
        _local.request_id = prev
