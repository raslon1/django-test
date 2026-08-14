from django.contrib import admin

from .models import Comment


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "article", "author", "created_at")
    list_filter = ("created_at",)
    search_fields = ("body", "author__username", "article__title")
    autocomplete_fields = ("article", "author")
