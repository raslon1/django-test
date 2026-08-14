"""Manager / helper functions for user-facing actions."""
import logging

from django.contrib.auth import authenticate
from django.db import transaction

from .models import AuthToken, User

auth_logger = logging.getLogger("apps.auth")


@transaction.atomic
def register_user(*, username: str, password: str, email: str = "") -> tuple[User, AuthToken]:
    """Create a user, mint a token, log it, and return both."""
    user = User.objects.create_user(username=username, email=email, password=password)
    token = AuthToken.issue(user)
    auth_logger.info("user.registered user_id=%s token_id=%s", user.pk, token.pk)
    return user, token


@transaction.atomic
def login_user(*, username: str, password: str) -> AuthToken | None:
    """Authenticate credentials; on success mint a fresh token. Logs both outcomes."""
    user = authenticate(username=username, password=password)
    if user is None:
        auth_logger.warning("user.login.failed username=%s", username)
        return None
    if not user.is_active:
        auth_logger.warning("user.login.inactive user_id=%s", user.pk)
        return None
    token = AuthToken.issue(user)
    auth_logger.info("user.login.ok user_id=%s token_id=%s", user.pk, token.pk)
    return token


def logout_user(token: AuthToken) -> None:
    """Revoke a token and log the event."""
    token.revoke()
    auth_logger.info("user.logout user_id=%s token_id=%s", token.user_id, token.pk)
