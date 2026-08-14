"""User and AuthToken models.

`AuthToken` is a server-issued, opaque 256-character credential used for
authorization. It is not a JWT — it's a random alphanumeric string stored
in the DB and matched by `key` on each request.
"""
from __future__ import annotations

import secrets
import string

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


def _generate_key(length: int = 256) -> str:
    """Return a cryptographically random alphanumeric key of `length` characters."""
    # 62 chars; secrets.choice is CSPRNG-safe. We aim for 256 chars per spec.
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class User(AbstractUser):
    """Standard AbstractUser — kept as a separate model so we can extend it later."""

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"


class AuthToken(models.Model):
    """An opaque, server-issued token used to authenticate a `User`.

    - `key` is 256 random alphanumeric characters (per spec).
    - A user can hold many tokens (e.g. one per device).
    - `created_at` / `last_used_at` help with auditing.
    """

    key = models.CharField(
        max_length=256,
        unique=True,
        default=_generate_key,
        editable=False,
        help_text="256-character opaque token presented by the client.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="auth_tokens",
    )
    created_at = models.DateTimeField(default=timezone.now)
    last_used_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "auth token"
        verbose_name_plural = "auth tokens"
        indexes = [models.Index(fields=["user"]), models.Index(fields=["is_active"])]
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.key[:8]}…"

    # --- helpers ------------------------------------------------------------
    def touch(self) -> None:
        """Stamp `last_used_at` without writing every other field."""
        self.last_used_at = timezone.now()
        AuthToken.objects.filter(pk=self.pk).update(last_used_at=self.last_used_at)

    @classmethod
    def issue(cls, user: User) -> AuthToken:
        """Mint a brand-new 256-char token for `user`."""
        return cls.objects.create(user=user)

    def revoke(self) -> None:
        """Disable the token; keep the row for audit purposes."""
        self.is_active = False
        self.save(update_fields=["is_active"])
