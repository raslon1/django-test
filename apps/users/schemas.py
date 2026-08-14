"""Pydantic schemas for the users API."""
from datetime import datetime

from ninja import Schema


class RegisterIn(Schema):
    username: str
    password: str
    email: str = ""


class LoginIn(Schema):
    username: str
    password: str


class TokenOut(Schema):
    token: str
    token_id: int
    user_id: int
    created_at: datetime


class UserOut(Schema):
    id: int
    username: str
    email: str = ""
    is_active: bool
    date_joined: datetime


class MessageOut(Schema):
    detail: str


class UserUpdateIn(Schema):
    """Full-replacement payload for `PUT /api/users/{id}`.

    All fields are required (no `Optional`) because Django Ninja can't
    distinguish "field omitted" from "field set to null" when every property
    defaults to `None` — a `QueryParams` schema then refuses to build.
    """

    email: str
    first_name: str
    last_name: str
    password: str = ""


class JWTPairIn(Schema):
    """Credentials for `POST /api/auth/jwt`."""

    username: str
    password: str


class JWTPairOut(Schema):
    access: str
    refresh: str


class JWTRefreshIn(Schema):
    refresh: str


class JWTRefreshOut(Schema):
    access: str
