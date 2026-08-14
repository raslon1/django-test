"""URL configuration for blog_backend project."""
import os

# Ninja tracks every NinjaAPI instance in a process-global list and refuses
# to build a second one with the same (title, version) tuple. During tests
# `urls.py` is imported more than once, which would raise. Skip the global
# registry altogether — for a single-process dev server or test runner this
# is harmless.
os.environ.setdefault("NINJA_SKIP_REGISTRY", "1")

from django.conf import settings  # noqa: E402
from django.conf.urls.static import static  # noqa: E402
from django.contrib import admin  # noqa: E402
from django.urls import path  # noqa: E402
from django.views.static import serve  # noqa: E402
from ninja import NinjaAPI  # noqa: E402

# Import the schema modules first: their classes are the targets for the
# forward-ref resolution below, and they must be in the namespace *before*
# any API router is imported (importing a router builds the auto-generated
# QueryParams/BodyParams/PathParams models eagerly).
from apps.articles import schemas as articles_schemas  # noqa: E402
from apps.comments import schemas as comments_schemas  # noqa: E402
from apps.users import schemas as users_schemas  # noqa: E402

api = NinjaAPI(
    title="Blog API",
    version="0.1.0",
    description="Backend for a small blog platform — auth, articles, comments.",
)


# Namespace of every user-defined Pydantic schema. Used to resolve the
# string annotations Ninja sees on the view functions.
_SCHEMA_NS: dict[str, type] = {}
for _mod in (users_schemas, articles_schemas, comments_schemas):
    for _attr in vars(_mod).values():
        if isinstance(_attr, type):
            _SCHEMA_NS[_attr.__name__] = _attr


# The view functions are wrapped by decorators like `@transaction.atomic`
# (see apps/articles/api.py), so any *string* annotation Ninja has to resolve
# (e.g. forward refs) may not be found in the view's `__globals__`. Patch
# `get_typed_annotation` to also resolve against the schema namespace, keeping
# `/api/docs` and the auto-generated OpenAPI models correct.
import ninja.signature.utils as _sig_utils  # noqa: E402

_orig_get_typed_annotation = _sig_utils.get_typed_annotation


def _patched_get_typed_annotation(param, globalns):  # type: ignore[no-untyped-def]
    annotation = param.annotation
    if isinstance(annotation, str):
        merged = {**globalns, **_SCHEMA_NS}
        resolved = _sig_utils.make_forwardref(annotation, merged)
        if resolved is not None:
            return resolved
    return annotation


_sig_utils.get_typed_annotation = _patched_get_typed_annotation  # type: ignore[assignment]

# Now that the patch is installed, import the routers. Each `@router.get/post/...`
# decorator builds its Operation (and the param models) at import time, so the
# annotations are resolved eagerly.
from apps.articles.api import articles_router, categories_router  # noqa: E402, I001
from apps.comments.api import comments_router  # noqa: E402, I001
from apps.users.api import auth_router, jwt_router, users_router  # noqa: E402, I001


if not getattr(api, "_blog_routers_attached", False):
    for r in (auth_router, users_router, articles_router, categories_router, comments_router):
        r.api = None
    api.add_router("/auth", auth_router, tags=["auth"])
    api.add_router("/auth", jwt_router, tags=["auth"])
    api.add_router("/users", users_router, tags=["users"])
    api.add_router("/articles", articles_router, tags=["articles"])
    api.add_router("/categories", categories_router, tags=["categories"])
    api.add_router("/articles", comments_router, tags=["comments"])
    api._blog_routers_attached = True  # type: ignore[attr-defined]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT, view=serve)
