"""Pydantic schemas for the comments API."""
from datetime import datetime

from ninja import Schema


class CommentIn(Schema):
    body: str


class CommentUpdateIn(Schema):
    body: str


class CommentOut(Schema):
    id: int
    article_id: int
    author_id: int
    author_username: str
    body: str
    created_at: datetime
    updated_at: datetime


class MessageOut(Schema):
    detail: str
