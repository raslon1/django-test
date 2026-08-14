"""Unit tests for the comments API."""
import json
from unittest import TestCase

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.articles.models import Article
from apps.comments.models import Comment
from apps.users.models import AuthToken

User = get_user_model()
pytestmark = pytest.mark.django_db


def _auth_header(token: str) -> dict[str, str]:
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


class CommentListTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.author = User.objects.create_user(username="rita", password="passw0rd-strong")
        self.article = Article.objects.create(author=self.author, title="t", body="b")
        Comment.objects.create(article=self.article, author=self.author, body="c1")
        Comment.objects.create(article=self.article, author=self.author, body="c2")

    def test_list_comments_for_article(self) -> None:
        response = self.client.get(f"/api/articles/{self.article.pk}/comments")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 2)

    def test_list_comments_for_unknown_article_returns_404(self) -> None:
        response = self.client.get("/api/articles/9999/comments")
        self.assertEqual(response.status_code, 404)


class CommentCreateTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="sam", password="passw0rd-strong")
        self.token = AuthToken.issue(self.user)
        self.article = Article.objects.create(author=self.user, title="t", body="b")

    def test_create_comment_success(self) -> None:
        response = self.client.post(
            f"/api/articles/{self.article.pk}/comments",
            data=json.dumps({"body": "nice post"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 201, response.content)
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.user)
        self.assertEqual(comment.body, "nice post")

    def test_create_empty_body_returns_400(self) -> None:
        response = self.client.post(
            f"/api/articles/{self.article.pk}/comments",
            data=json.dumps({"body": "   "}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 400)

    def test_create_without_auth_returns_401(self) -> None:
        response = self.client.post(
            f"/api/articles/{self.article.pk}/comments",
            data=json.dumps({"body": "x"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_create_for_unknown_article_returns_404(self) -> None:
        response = self.client.post(
            "/api/articles/9999/comments",
            data=json.dumps({"body": "x"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 404)


class CommentUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.author = User.objects.create_user(username="tom", password="passw0rd-strong")
        self.author_token = AuthToken.issue(self.author)
        self.other = User.objects.create_user(username="uma", password="passw0rd-strong")
        self.other_token = AuthToken.issue(self.other)
        self.article = Article.objects.create(author=self.author, title="t", body="b")
        self.comment = Comment.objects.create(
            article=self.article, author=self.author, body="orig"
        )

    def test_author_can_update(self) -> None:
        response = self.client.put(
            f"/api/articles/comments/{self.comment.pk}",
            data=json.dumps({"body": "edited"}),
            content_type="application/json",
            **_auth_header(self.author_token.key),
        )
        self.assertEqual(response.status_code, 200)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "edited")

    def test_other_user_cannot_update(self) -> None:
        response = self.client.put(
            f"/api/articles/comments/{self.comment.pk}",
            data=json.dumps({"body": "hacked"}),
            content_type="application/json",
            **_auth_header(self.other_token.key),
        )
        self.assertEqual(response.status_code, 403)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "orig")

    def test_author_can_delete(self) -> None:
        response = self.client.delete(
            f"/api/articles/comments/{self.comment.pk}",
            **_auth_header(self.author_token.key),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_other_user_cannot_delete(self) -> None:
        response = self.client.delete(
            f"/api/articles/comments/{self.comment.pk}",
            **_auth_header(self.other_token.key),
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_unauthenticated_cannot_update(self) -> None:
        response = self.client.put(
            f"/api/articles/comments/{self.comment.pk}",
            data=json.dumps({"body": "x"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)
