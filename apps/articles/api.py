"""Articles + Categories HTTP endpoints."""
import logging

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from apps.users.api import BearerAuth

from .models import Article, Category
from .schemas import (
    ArticleIn,
    ArticleListOut,
    ArticleOut,
    ArticleUpdateIn,
    CategoryIn,
    CategoryOut,
    MessageOut,
)

logger = logging.getLogger("apps.articles")

articles_router = Router()
categories_router = Router()

bearer_auth = BearerAuth()


def _to_out(article: Article) -> ArticleOut:
    return ArticleOut(
        id=article.pk,
        title=article.title,
        body=article.body,
        author_id=article.author_id,
        author_username=article.author.username,
        category=(
            CategoryOut(
                id=article.category.pk,
                name=article.category.name,
                slug=article.category.slug,
                description=article.category.description,
            )
            if article.category
            else None
        ),
        is_published=article.is_published,
        created_at=article.created_at,
        updated_at=article.updated_at,
    )


# --- Articles ----------------------------------------------------------------
@articles_router.get("/", response=ArticleListOut, auth=None)
def list_articles(request, author: int | None = None, category: int | None = None):
    """List published articles. Author/category filters are optional."""
    qs = Article.objects.select_related("author", "category").filter(is_published=True)
    if author is not None:
        qs = qs.filter(author_id=author)
    if category is not None:
        qs = qs.filter(category_id=category)
    items = [_to_out(a) for a in qs]
    return ArticleListOut(items=items, total=len(items))


@articles_router.get("/{article_id}", response=ArticleOut, auth=None)
def get_article(request, article_id: int):
    article = get_object_or_404(
        Article.objects.select_related("author", "category"), pk=article_id
    )
    return _to_out(article)


@articles_router.post("/", response={201: ArticleOut, 400: MessageOut}, auth=bearer_auth)
@transaction.atomic
def create_article(request, payload: ArticleIn):
    if not payload.title.strip() or not payload.body.strip():
        return 400, {"detail": "Title and body are required."}
    category = None
    if payload.category_id:
        category = get_object_or_404(Category, pk=payload.category_id)
    article = Article.objects.create(
        title=payload.title.strip(),
        body=payload.body,
        author=request.auth,
        category=category,
        is_published=payload.is_published,
    )
    article = Article.objects.select_related("author", "category").get(pk=article.pk)
    logger.info("article.created id=%s author=%s", article.pk, article.author_id)
    return 201, _to_out(article)


@articles_router.put("/{article_id}", response={200: ArticleOut, 403: MessageOut, 404: MessageOut}, auth=bearer_auth)
@transaction.atomic
def update_article(request, article_id: int, payload: ArticleUpdateIn):
    article = get_object_or_404(Article, pk=article_id)
    if article.author_id != request.auth.pk and not request.auth.is_staff:
        logger.warning(
            "article.update.forbidden user=%s article=%s", request.auth.pk, article.pk
        )
        return 403, {"detail": "You can only edit your own articles."}
    if payload.title:
        article.title = payload.title.strip()
    if payload.body:
        article.body = payload.body
    if payload.category_id:
        article.category = get_object_or_404(Category, pk=payload.category_id)
    article.is_published = payload.is_published
    article.save()
    article = Article.objects.select_related("author", "category").get(pk=article.pk)
    logger.info("article.updated id=%s by=%s", article.pk, request.auth.pk)
    return 200, _to_out(article)


@articles_router.delete(
    "/{article_id}",
    response={200: MessageOut, 403: MessageOut, 404: MessageOut},
    auth=bearer_auth,
)
@transaction.atomic
def delete_article(request, article_id: int):
    article = get_object_or_404(Article, pk=article_id)
    if article.author_id != request.auth.pk and not request.auth.is_staff:
        logger.warning(
            "article.delete.forbidden user=%s article=%s", request.auth.pk, article.pk
        )
        return 403, {"detail": "You can only delete your own articles."}
    pk = article.pk
    article.delete()
    logger.info("article.deleted id=%s by=%s", pk, request.auth.pk)
    return 200, {"detail": "Article deleted."}


# --- Categories --------------------------------------------------------------
@categories_router.get("/", response=list[CategoryOut], auth=None)
def list_categories(request):
    return [
        CategoryOut(
            id=c.pk, name=c.name, slug=c.slug, description=c.description
        )
        for c in Category.objects.all()
    ]


@categories_router.post("/", response={201: CategoryOut, 400: MessageOut}, auth=bearer_auth)
@transaction.atomic
def create_category(request, payload: CategoryIn):
    if not payload.name.strip():
        return 400, {"detail": "Name is required."}
    if Category.objects.filter(name__iexact=payload.name).exists():
        return 400, {"detail": "A category with that name already exists."}
    category = Category.objects.create(
        name=payload.name.strip(), description=payload.description
    )
    logger.info("category.created id=%s by=%s", category.pk, request.auth.pk)
    return 201, CategoryOut(
        id=category.pk,
        name=category.name,
        slug=category.slug,
        description=category.description,
    )


@categories_router.delete(
    "/{category_id}",
    response={200: MessageOut, 404: MessageOut},
    auth=bearer_auth,
)
@transaction.atomic
def delete_category(request, category_id: int):
    if not request.auth.is_staff:
        raise HttpError(403, "Only staff can delete categories.")
    category = get_object_or_404(Category, pk=category_id)
    pk = category.pk
    category.delete()
    logger.info("category.deleted id=%s by=%s", pk, request.auth.pk)
    return 200, {"detail": "Category deleted."}
