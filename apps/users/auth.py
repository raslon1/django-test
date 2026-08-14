"""Token-based authentication helpers for Django Ninja.

Tokens can be passed in three ways:
- `Authorization: Bearer <token>` header
- `?token=<token>` query string
- `{"token": "<token>"}` JSON request body
"""
import json
import logging

from django.http import HttpRequest
from ninja.errors import HttpError

from .models import AuthToken

auth_logger = logging.getLogger("apps.auth")


def _extract_token(request: HttpRequest) -> str | None:
    """Pull the token out of the request, trying header, then query string, then body."""
    header = request.META.get("HTTP_AUTHORIZATION", "")
    if header:
        parts = header.split(None, 1)
        if len(parts) == 2 and parts[0].lower() in {"bearer", "token"}:
            return parts[1].strip()
    query = request.META.get("QUERY_STRING", "")
    if "token=" in query:
        # Cheap parse; we never need more than the first occurrence.
        for chunk in query.split("&"):
            if chunk.startswith("token="):
                return chunk.split("=", 1)[1]
    return _extract_token_from_body(request)


def _extract_token_from_body(request: HttpRequest) -> str | None:
    """Read a `token` field from a JSON request body (POST/PUT/PATCH)."""
    if request.method not in {"POST", "PUT", "PATCH"}:
        return None
    if "json" not in request.META.get("CONTENT_TYPE", "").lower():
        return None
    try:
        body = json.loads(request.body or b"")
    except (ValueError, UnicodeDecodeError):
        return None
    if isinstance(body, dict) and isinstance(body.get("token"), str) and body["token"]:
        return body["token"]
    return None


def get_authenticated(request: HttpRequest):
    """Resolve a `(user, token)` pair for the current request, or raise 401."""
    key = _extract_token(request)
    if not key:
        auth_logger.warning("auth.missing_token path=%s", request.path)
        raise HttpError(401, "Authentication credentials were not provided.")
    try:
        token = AuthToken.objects.select_related("user").get(key=key, is_active=True)
    except AuthToken.DoesNotExist as exc:
        auth_logger.warning("auth.invalid_token path=%s", request.path)
        raise HttpError(401, "Invalid or expired token.") from exc
    token.touch()
    return token.user, token


def get_optional_user(request: HttpRequest):
    """Return `(user, token)` if a valid token is present, else `(AnonymousUser, None)`."""
    key = _extract_token(request)
    if not key:
        return None, None
    try:
        token = AuthToken.objects.select_related("user").get(key=key, is_active=True)
    except AuthToken.DoesNotExist:
        return None, None
    token.touch()
    return token.user, token
