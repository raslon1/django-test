"""Comment model — owned by an article + a user."""
from django.conf import settings
from django.db import models


class Comment(models.Model):
    article = models.ForeignKey(
        "articles.Article",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["article", "created_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"comment#{self.pk} on article#{self.article_id}"
