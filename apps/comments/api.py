"""Comments HTTP endpoints.

Mounted under `/api/articles/{id}/comments` AND a flat
`/api/articles/comments` collection route so a client can either
list all comments or scope to one article.
"""
import logging

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router

from apps.articles.models import Article
from apps.users.api import BearerAuth

from .models import Comment
from .schemas import CommentIn, CommentOut, CommentUpdateIn, MessageOut

logger = logging.getLogger("apps.comments")

# Note: the comments router is mounted under `/api/articles` (see urls.py),
# so the `list_article_comments` route becomes
#     GET /api/articles/{article_id}/comments
comments_router = Router()
bearer_auth = BearerAuth()


def _to_out(comment: Comment) -> CommentOut:
    return CommentOut(
        id=comment.pk,
        article_id=comment.article_id,
        author_id=comment.author_id,
        author_username=comment.author.username,
        body=comment.body,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


@comments_router.get("/{article_id}/comments", response=list[CommentOut], auth=None)
def list_article_comments(request, article_id: int):
    get_object_or_404(Article, pk=article_id)
    qs = Comment.objects.select_related("author").filter(article_id=article_id)
    return [_to_out(c) for c in qs]


@comments_router.post(
    "/{article_id}/comments",
    response={201: CommentOut, 400: MessageOut, 404: MessageOut},
    auth=bearer_auth,
)
@transaction.atomic
def create_comment(request, article_id: int, payload: CommentIn):
    if not payload.body.strip():
        return 400, {"detail": "Comment body cannot be empty."}
    article = get_object_or_404(Article, pk=article_id)
    comment = Comment.objects.create(
        article=article, author=request.auth, body=payload.body.strip()
    )
    comment = Comment.objects.select_related("author").get(pk=comment.pk)
    logger.info(
        "comment.created id=%s article=%s author=%s", comment.pk, article.pk, request.auth.pk
    )
    return 201, _to_out(comment)


@comments_router.put(
    "/comments/{comment_id}",
    response={200: CommentOut, 403: MessageOut, 404: MessageOut},
    auth=bearer_auth,
)
@transaction.atomic
def update_comment(request, comment_id: int, payload: CommentUpdateIn):
    comment = get_object_or_404(Comment, pk=comment_id)
    if comment.author_id != request.auth.pk and not request.auth.is_staff:
        logger.warning(
            "comment.update.forbidden user=%s comment=%s", request.auth.pk, comment.pk
        )
        return 403, {"detail": "You can only edit your own comments."}
    comment.body = payload.body.strip()
    comment.save()
    comment = Comment.objects.select_related("author").get(pk=comment.pk)
    logger.info("comment.updated id=%s by=%s", comment.pk, request.auth.pk)
    return 200, _to_out(comment)


@comments_router.delete(
    "/comments/{comment_id}",
    response={200: MessageOut, 403: MessageOut, 404: MessageOut},
    auth=bearer_auth,
)
@transaction.atomic
def delete_comment(request, comment_id: int):
    comment = get_object_or_404(Comment, pk=comment_id)
    if comment.author_id != request.auth.pk and not request.auth.is_staff:
        logger.warning(
            "comment.delete.forbidden user=%s comment=%s", request.auth.pk, comment.pk
        )
        return 403, {"detail": "You can only delete your own comments."}
    pk = comment.pk
    comment.delete()
    logger.info("comment.deleted id=%s by=%s", pk, request.auth.pk)
    return 200, {"detail": "Comment deleted."}
