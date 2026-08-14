"""Auth + users HTTP endpoints exposed via Django Ninja."""
import logging

from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.security import HttpBearer
from ninja_jwt.exceptions import TokenError
from ninja_jwt.tokens import RefreshToken

from .auth import _extract_token
from .managers import login_user, logout_user, register_user
from .models import AuthToken
from .schemas import (
    JWTPairIn,
    JWTPairOut,
    JWTRefreshIn,
    JWTRefreshOut,
    LoginIn,
    MessageOut,
    RegisterIn,
    TokenOut,
    UserOut,
    UserUpdateIn,
)

User = get_user_model()
auth_logger = logging.getLogger("apps.auth")
users_logger = logging.getLogger("apps.users")

auth_router = Router()
users_router = Router()
jwt_router = Router()


class BearerAuth(HttpBearer):
    """Class-based HttpBearer so the OpenAPI doc shows a security scheme.

    Looks for the token in the `Authorization: Bearer <token>` header first,
    and falls back to `?token=<token>` for clients that cannot set headers
    (browsers, `curl --get`, etc.).
    """

    def authenticate(self, request, token):  # type: ignore[override]
        if not token:
            return None
        try:
            db_token = AuthToken.objects.select_related("user").get(
                key=token, is_active=True
            )
        except AuthToken.DoesNotExist:
            return None
        db_token.touch()
        return db_token.user

    def __call__(self, request):  # type: ignore[override]
        """Override to support `?token=` query strings in addition to the header."""
        raw = _extract_token(request)
        if raw is None:
            return None
        return self.authenticate(request, raw)


# Mount the bearer scheme so /docs advertises a security option.
bearer_auth = BearerAuth()


# --- Auth endpoints ----------------------------------------------------------
@auth_router.post("/register", response={201: TokenOut, 400: MessageOut}, auth=None)
def register(request, payload: RegisterIn):
    """Create a new user and return a freshly minted 256-character token."""
    if len(payload.username) < 3:
        return 400, {"detail": "Username must be at least 3 characters long."}
    if len(payload.password) < 8:
        return 400, {"detail": "Password must be at least 8 characters long."}
    if User.objects.filter(username=payload.username).exists():
        return 400, {"detail": "A user with that username already exists."}
    user, token = register_user(
        username=payload.username, password=payload.password, email=payload.email
    )
    return 201, TokenOut(
        token=token.key,
        token_id=token.pk,
        user_id=user.pk,
        created_at=token.created_at,
    )


@auth_router.post("/login", response={200: TokenOut, 401: MessageOut}, auth=None)
def login(request, payload: LoginIn):
    """Exchange username/password for a 256-character token."""
    token = login_user(username=payload.username, password=payload.password)
    if token is None:
        return 401, {"detail": "Invalid credentials."}
    return TokenOut(
        token=token.key,
        token_id=token.pk,
        user_id=token.user_id,
        created_at=token.created_at,
    )


@auth_router.post("/logout", response=MessageOut, auth=bearer_auth)
def logout(request):
    """Revoke the token used for this request."""
    user = request.auth
    # bearer_auth's authenticate() returned the user, but we still need the token row.
    key = _extract_token(request) or ""
    try:
        token = AuthToken.objects.get(key=key, user=user, is_active=True)
    except AuthToken.DoesNotExist:
        return 200, {"detail": "Already logged out."}
    logout_user(token)
    return 200, {"detail": "Logged out."}


@auth_router.get("/me", response=UserOut, auth=bearer_auth)
def me(request):
    user = request.auth
    return UserOut(
        id=user.pk,
        username=user.username,
        email=user.email,
        is_active=user.is_active,
        date_joined=user.date_joined,
    )


# --- User CRUD (admin-style, owner-only for self-edit) -----------------------
@users_router.get("/", response=list[UserOut], auth=bearer_auth)
def list_users(request):
    if not request.auth.is_staff:
        from ninja.errors import HttpError

        raise HttpError(403, "Only staff can list users.")
    return [
        UserOut(
            id=u.pk,
            username=u.username,
            email=u.email,
            is_active=u.is_active,
            date_joined=u.date_joined,
        )
        for u in User.objects.order_by("id")
    ]


@users_router.get("/{user_id}", response=UserOut, auth=bearer_auth)
def get_user(request, user_id: int):
    user = get_object_or_404(User, pk=user_id)
    return UserOut(
        id=user.pk,
        username=user.username,
        email=user.email,
        is_active=user.is_active,
        date_joined=user.date_joined,
    )


@users_router.put("/{user_id}", response=UserOut, auth=bearer_auth)
@transaction.atomic
def update_user(request, user_id: int, payload: UserUpdateIn):
    if request.auth.pk != user_id and not request.auth.is_staff:
        from ninja.errors import HttpError

        raise HttpError(403, "You can only edit your own profile.")
    user = get_object_or_404(User, pk=user_id)
    user.email = payload.email
    user.first_name = payload.first_name
    user.last_name = payload.last_name
    if payload.password:
        user.set_password(payload.password)
    user.save()
    users_logger.info("user.updated by=%s target=%s", request.auth.pk, user.pk)
    return UserOut(
        id=user.pk,
        username=user.username,
        email=user.email,
        is_active=user.is_active,
        date_joined=user.date_joined,
    )


@users_router.delete("/{user_id}", response=MessageOut, auth=bearer_auth)
@transaction.atomic
def delete_user(request, user_id: int):
    if request.auth.pk != user_id and not request.auth.is_staff:
        from ninja.errors import HttpError

        raise HttpError(403, "You can only delete your own account.")
    user = get_object_or_404(User, pk=user_id)
    user_pk = user.pk
    user.delete()
    users_logger.info("user.deleted by=%s target=%s", request.auth.pk, user_pk)
    return {"detail": "User deleted."}


# --- JWT (django-ninja-jwt bonus) -------------------------------------------
@jwt_router.post("/jwt", response={200: JWTPairOut, 401: MessageOut}, auth=None)
def jwt_obtain_pair(request, payload: JWTPairIn):
    """Exchange username/password for a JWT access/refresh pair."""
    user = authenticate(username=payload.username, password=payload.password)
    if user is None or not user.is_active:
        auth_logger.warning("jwt.obtain.failed username=%s", payload.username)
        return 401, {"detail": "Invalid credentials."}
    refresh = RefreshToken.for_user(user)
    auth_logger.info("jwt.obtain.ok user_id=%s", user.pk)
    return JWTPairOut(access=str(refresh.access_token), refresh=str(refresh))


@jwt_router.post(
    "/jwt/refresh", response={200: JWTRefreshOut, 401: MessageOut}, auth=None
)
def jwt_refresh(request, payload: JWTRefreshIn):
    """Swap a still-valid refresh token for a fresh access token."""
    try:
        refresh = RefreshToken(payload.refresh)
        access = str(refresh.access_token)
    except TokenError:
        auth_logger.warning("jwt.refresh.failed")
        return 401, {"detail": "Invalid or expired refresh token."}
    auth_logger.info("jwt.refresh.ok user_id=%s", refresh.payload.get("user_id"))
    return JWTRefreshOut(access=access)
