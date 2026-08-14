"""Unit tests for the articles + categories API."""
import json
from unittest import TestCase

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.articles.models import Article, Category
from apps.users.models import AuthToken

User = get_user_model()
pytestmark = pytest.mark.django_db


def _auth_header(token: str) -> dict[str, str]:
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


class ArticleListTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.author = User.objects.create_user(username="kate", password="passw0rd-strong")
        Article.objects.create(author=self.author, title="A1", body="x")
        Article.objects.create(author=self.author, title="A2", body="y", is_published=False)

    def test_list_returns_only_published(self) -> None:
        response = self.client.get("/api/articles/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["items"][0]["title"], "A1")

    def test_list_filter_by_author(self) -> None:
        other = User.objects.create_user(username="leo", password="passw0rd-strong")
        Article.objects.create(author=other, title="by-leo", body="x")
        response = self.client.get(f"/api/articles/?author={other.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)
        self.assertEqual(response.json()["items"][0]["title"], "by-leo")

    def test_list_does_not_require_auth(self) -> None:
        # No auth header at all — should still work for an unauthenticated read.
        response = self.client.get("/api/articles/")
        self.assertEqual(response.status_code, 200)


class ArticleDetailTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.author = User.objects.create_user(username="mona", password="passw0rd-strong")
        self.article = Article.objects.create(author=self.author, title="T", body="B")

    def test_get_article(self) -> None:
        response = self.client.get(f"/api/articles/{self.article.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "T")
        self.assertEqual(response.json()["author_username"], "mona")

    def test_get_unknown_article_returns_404(self) -> None:
        response = self.client.get("/api/articles/9999")
        self.assertEqual(response.status_code, 404)


class ArticleCreateTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="nina", password="passw0rd-strong")
        self.token = AuthToken.issue(self.user)

    def test_create_article_success(self) -> None:
        response = self.client.post(
            "/api/articles/",
            data=json.dumps({"title": "Hello", "body": "World"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 201, response.content)
        article = Article.objects.get()
        self.assertEqual(article.author, self.user)
        self.assertEqual(article.title, "Hello")

    def test_create_article_with_category(self) -> None:
        cat = Category.objects.create(name="Tech")
        response = self.client.post(
            "/api/articles/",
            data=json.dumps({"title": "T", "body": "B", "category_id": cat.pk}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Article.objects.get().category, cat)

    def test_create_without_auth_returns_401(self) -> None:
        response = self.client.post(
            "/api/articles/",
            data=json.dumps({"title": "T", "body": "B"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_create_with_empty_title_returns_400(self) -> None:
        response = self.client.post(
            "/api/articles/",
            data=json.dumps({"title": "", "body": "B"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 400)


class ArticleUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.author = User.objects.create_user(username="oscar", password="passw0rd-strong")
        self.author_token = AuthToken.issue(self.author)
        self.other = User.objects.create_user(username="peggy", password="passw0rd-strong")
        self.other_token = AuthToken.issue(self.other)
        self.article = Article.objects.create(author=self.author, title="orig", body="orig")

    def test_author_can_update(self) -> None:
        response = self.client.put(
            f"/api/articles/{self.article.pk}",
            data=json.dumps({"title": "new"}),
            content_type="application/json",
            **_auth_header(self.author_token.key),
        )
        self.assertEqual(response.status_code, 200)
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, "new")

    def test_other_user_cannot_update(self) -> None:
        response = self.client.put(
            f"/api/articles/{self.article.pk}",
            data=json.dumps({"title": "hijacked"}),
            content_type="application/json",
            **_auth_header(self.other_token.key),
        )
        self.assertEqual(response.status_code, 403)
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, "orig")

    def test_author_can_delete(self) -> None:
        response = self.client.delete(
            f"/api/articles/{self.article.pk}", **_auth_header(self.author_token.key)
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())

    def test_other_user_cannot_delete(self) -> None:
        response = self.client.delete(
            f"/api/articles/{self.article.pk}", **_auth_header(self.other_token.key)
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.article.pk).exists())

    def test_unauthenticated_cannot_update(self) -> None:
        response = self.client.put(
            f"/api/articles/{self.article.pk}",
            data=json.dumps({"title": "anon"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)


class CategoryTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.user = User.objects.create_user(username="quinn", password="passw0rd-strong")
        self.token = AuthToken.issue(self.user)

    def test_list_categories_does_not_require_auth(self) -> None:
        Category.objects.create(name="Tech")
        response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_list_categories_empty_returns_empty_list(self) -> None:
        response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_create_category_success(self) -> None:
        response = self.client.post(
            "/api/categories/",
            data=json.dumps({"name": "Travel", "description": "around the world"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Category.objects.count(), 1)
        self.assertEqual(Category.objects.get().slug, "travel")

    def test_create_duplicate_category_returns_400(self) -> None:
        Category.objects.create(name="Food")
        response = self.client.post(
            "/api/categories/",
            data=json.dumps({"name": "food"}),
            content_type="application/json",
            **_auth_header(self.token.key),
        )
        self.assertEqual(response.status_code, 400)

    def test_create_category_without_auth_returns_401(self) -> None:
        response = self.client.post(
            "/api/categories/",
            data=json.dumps({"name": "Music"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_delete_category_by_staff(self) -> None:
        staff = User.objects.create_user(
            username="staff-cat", password="passw0rd-strong", is_staff=True
        )
        staff_token = AuthToken.issue(staff)
        cat = Category.objects.create(name="Old")
        response = self.client.delete(
            f"/api/categories/{cat.pk}", **_auth_header(staff_token.key)
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Category.objects.filter(pk=cat.pk).exists())

    def test_delete_category_by_non_staff_returns_403(self) -> None:
        cat = Category.objects.create(name="Protected")
        response = self.client.delete(
            f"/api/categories/{cat.pk}", **_auth_header(self.token.key)
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Category.objects.filter(pk=cat.pk).exists())
