"""Shared pytest fixtures for all apps."""
import pytest
from django.contrib.auth import get_user_model
from django.test import Client

# Force the URL conf to load so the NinjaAPI monkey-patches in `blog_backend.urls`
# (annotation forward-ref resolution) take effect before the first request.
import blog_backend.urls  # noqa: F401
from apps.users.models import AuthToken

User = get_user_model()


@pytest.fixture
def user(db) -> User:
    """A fresh, non-staff user with a known password."""
    return User.objects.create_user(username="alice", password="passw0rd-strong")


@pytest.fixture
def other_user(db) -> User:
    return User.objects.create_user(username="bob", password="passw0rd-strong")


@pytest.fixture
def staff_user(db) -> User:
    return User.objects.create_user(
        username="admin", password="passw0rd-strong", is_staff=True, is_superuser=True
    )


@pytest.fixture
def auth_token(user) -> str:
    """Issue and return the 256-char token for `user`."""
    return AuthToken.issue(user).key


@pytest.fixture
def other_auth_token(other_user) -> str:
    return AuthToken.issue(other_user).key


@pytest.fixture
def auth_header(auth_token: str) -> dict[str, str]:
    return {"HTTP_AUTHORIZATION": f"Bearer {auth_token}"}


@pytest.fixture
def api_client() -> Client:
    """Plain Django test client — works against the Ninja `api` URLs via the project urls.py."""
    return Client()
