"""Django admin registrations for users + auth tokens."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import AuthToken, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Stock admin — kept explicit so the app shows up in the admin index."""


@admin.register(AuthToken)
class AuthTokenAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "key", "is_active", "created_at", "last_used_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("user__username", "key")
    readonly_fields = ("key", "created_at", "last_used_at")
