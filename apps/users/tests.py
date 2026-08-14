"""Unit tests for the users app: registration, login, /me, logout, user CRUD."""
import json
from unittest import TestCase

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.users.models import AuthToken

User = get_user_model()
pytestmark = pytest.mark.django_db


class RegisterEndpointTests(TestCase):
    """`POST /api/auth/register`."""

    def setUp(self) -> None:
        self.client = Client()

    def test_register_success_returns_256_char_token(self) -> None:
        response = self.client.post(
            "/api/auth/register",
            data=json.dumps({"username": "carol", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertIn("token", body)
        # Per spec the token is exactly 256 characters.
        self.assertEqual(len(body["token"]), 256)
        # The token actually exists in the DB and is bound to the new user.
        token = AuthToken.objects.get(key=body["token"])
        self.assertTrue(token.is_active)
        self.assertEqual(token.user.username, "carol")
        # User was created and is active.
        self.assertTrue(User.objects.filter(username="carol").exists())

    def test_register_duplicate_username_returns_400(self) -> None:
        User.objects.create_user(username="dave", password="passw0rd-strong")
        response = self.client.post(
            "/api/auth/register",
            data=json.dumps({"username": "dave", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", response.json()["detail"])

    def test_register_short_password_returns_400(self) -> None:
        response = self.client.post(
            "/api/auth/register",
            data=json.dumps({"username": "eve", "password": "short"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Password", response.json()["detail"])

    def test_register_short_username_returns_400(self) -> None:
        response = self.client.post(
            "/api/auth/register",
            data=json.dumps({"username": "ab", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)


class LoginEndpointTests(TestCase):
    """`POST /api/auth/login`."""

    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="frank", password="passw0rd-strong")

    def test_login_success_returns_token(self) -> None:
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": "frank", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["token"]), 256)
        self.assertTrue(AuthToken.objects.filter(key=body["token"], is_active=True).exists())

    def test_login_wrong_password_returns_401(self) -> None:
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": "frank", "password": "wrong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn("Invalid", response.json()["detail"])

    def test_login_unknown_user_returns_401(self) -> None:
        response = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": "ghost", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)


class MeEndpointTests(TestCase):
    """`GET /api/auth/me` — requires Bearer token."""

    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="gina", password="passw0rd-strong")
        self.token = AuthToken.issue(self.user)

    def _auth(self) -> dict[str, str]:
        return {"HTTP_AUTHORIZATION": f"Bearer {self.token.key}"}

    def test_me_with_valid_token_returns_user(self) -> None:
        response = self.client.get("/api/auth/me", **self._auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "gina")

    def test_me_without_token_returns_401(self) -> None:
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 401)

    def test_me_with_invalid_token_returns_401(self) -> None:
        response = self.client.get(
            "/api/auth/me", HTTP_AUTHORIZATION="Bearer not-a-real-token"
        )
        self.assertEqual(response.status_code, 401)

    def test_me_with_query_param_token_works(self) -> None:
        response = self.client.get(f"/api/auth/me?token={self.token.key}")
        self.assertEqual(response.status_code, 200)


class LogoutEndpointTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="hank", password="passw0rd-strong")
        self.token = AuthToken.issue(self.user)

    def test_logout_revokes_token(self) -> None:
        response = self.client.post(
            "/api/auth/logout", HTTP_AUTHORIZATION=f"Bearer {self.token.key}"
        )
        self.assertEqual(response.status_code, 200)
        self.token.refresh_from_db()
        self.assertFalse(self.token.is_active)

    def test_logout_without_token_returns_401(self) -> None:
        response = self.client.post("/api/auth/logout")
        self.assertEqual(response.status_code, 401)

    def test_logout_with_token_in_json_body_revokes(self) -> None:
        response = self.client.post(
            "/api/auth/logout",
            data=json.dumps({"token": self.token.key}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.token.refresh_from_db()
        self.assertFalse(self.token.is_active)


class UserCrudEndpointTests(TestCase):
    """`GET/PUT/DELETE /api/users/{id}`."""

    def setUp(self) -> None:
        self.client = Client()
        self.alice = User.objects.create_user(username="alice", password="passw0rd-strong")
        self.alice_token = AuthToken.issue(self.alice)
        self.bob = User.objects.create_user(username="bob", password="passw0rd-strong")
        self.bob_token = AuthToken.issue(self.bob)

    def _auth(self, token: str) -> dict[str, str]:
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_get_user_by_id(self) -> None:
        response = self.client.get(
            f"/api/users/{self.bob.pk}", **self._auth(self.alice_token.key)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "bob")

    def test_get_unknown_user_returns_404(self) -> None:
        response = self.client.get(
            "/api/users/9999", **self._auth(self.alice_token.key)
        )
        self.assertEqual(response.status_code, 404)

    def test_user_can_update_own_profile(self) -> None:
        response = self.client.put(
            f"/api/users/{self.alice.pk}",
            data=json.dumps(
                {
                    "email": "alice@example.com",
                    "first_name": "Alice",
                    "last_name": "Liddell",
                    "password": "",
                }
            ),
            content_type="application/json",
            **self._auth(self.alice_token.key),
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.email, "alice@example.com")
        self.assertEqual(self.alice.first_name, "Alice")

    def test_user_cannot_update_another_user(self) -> None:
        response = self.client.put(
            f"/api/users/{self.bob.pk}",
            data=json.dumps(
                {
                    "email": "evil@example.com",
                    "first_name": "Evil",
                    "last_name": "Hacker",
                    "password": "",
                }
            ),
            content_type="application/json",
            **self._auth(self.alice_token.key),
        )
        self.assertEqual(response.status_code, 403)
        self.bob.refresh_from_db()
        self.assertNotEqual(self.bob.email, "evil@example.com")

    def test_user_can_delete_self(self) -> None:
        response = self.client.delete(
            f"/api/users/{self.alice.pk}", **self._auth(self.alice_token.key)
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="alice").exists())

    def test_user_cannot_delete_another(self) -> None:
        response = self.client.delete(
            f"/api/users/{self.bob.pk}", **self._auth(self.alice_token.key)
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(User.objects.filter(username="bob").exists())

    def test_staff_can_list_users(self) -> None:
        staff = User.objects.create_user(
            username="root", password="passw0rd-strong", is_staff=True
        )
        staff_token = AuthToken.issue(staff)
        response = self.client.get("/api/users/", **self._auth(staff_token.key))
        self.assertEqual(response.status_code, 200)
        usernames = {item["username"] for item in response.json()}
        self.assertIn("alice", usernames)
        self.assertIn("bob", usernames)

    def test_non_staff_cannot_list_users(self) -> None:
        response = self.client.get("/api/users/", **self._auth(self.alice_token.key))
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_cannot_list_users(self) -> None:
        response = self.client.get("/api/users/")
        self.assertEqual(response.status_code, 401)


class JwtEndpointTests(TestCase):
    """`POST /api/auth/jwt` and `POST /api/auth/jwt/refresh` (django-ninja-jwt)."""

    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(
            username="jake", password="passw0rd-strong"
        )

    def test_jwt_obtain_pair_success(self) -> None:
        response = self.client.post(
            "/api/auth/jwt",
            data=json.dumps({"username": "jake", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("access", body)
        self.assertIn("refresh", body)

    def test_jwt_obtain_wrong_password_returns_401(self) -> None:
        response = self.client.post(
            "/api/auth/jwt",
            data=json.dumps({"username": "jake", "password": "wrong"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_jwt_refresh_returns_new_access(self) -> None:
        obtain = self.client.post(
            "/api/auth/jwt",
            data=json.dumps({"username": "jake", "password": "passw0rd-strong"}),
            content_type="application/json",
        )
        refresh = obtain.json()["refresh"]
        response = self.client.post(
            "/api/auth/jwt/refresh",
            data=json.dumps({"refresh": refresh}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())

    def test_jwt_refresh_invalid_token_returns_401(self) -> None:
        response = self.client.post(
            "/api/auth/jwt/refresh",
            data=json.dumps({"refresh": "not-a-jwt"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)


class AuthTokenModelTests(TestCase):
    def test_generated_key_is_256_alphanumeric(self) -> None:
        import string

        user = User.objects.create_user(username="ivy", password="passw0rd-strong")
        token = AuthToken.issue(user)
        self.assertEqual(len(token.key), 256)
        self.assertTrue(all(ch in string.ascii_letters + string.digits for ch in token.key))
        # Idempotent: another issue() produces a different value.
        token2 = AuthToken.issue(user)
        self.assertNotEqual(token.key, token2.key)

    def test_revoke_disables_token(self) -> None:
        user = User.objects.create_user(username="jay", password="passw0rd-strong")
        token = AuthToken.issue(user)
        token.revoke()
        token.refresh_from_db()
        self.assertFalse(token.is_active)
