"""Pydantic schemas for the articles API."""
from datetime import datetime

from ninja import Schema


class CategoryIn(Schema):
    name: str
    description: str = ""


class CategoryOut(Schema):
    id: int
    name: str
    slug: str
    description: str


class ArticleIn(Schema):
    title: str
    body: str
    category_id: int = 0
    is_published: bool = True


class ArticleUpdateIn(Schema):
    title: str = ""
    body: str = ""
    category_id: int = 0
    is_published: bool = True


class ArticleOut(Schema):
    id: int
    title: str
    body: str
    author_id: int
    author_username: str
    category: CategoryOut | None = None
    is_published: bool
    created_at: datetime
    updated_at: datetime


class MessageOut(Schema):
    detail: str


class ArticleListOut(Schema):
    """Paginated-ish listing response (no pagination library used)."""

    items: list[ArticleOut]
    total: int
