from django.contrib import admin

from .models import Entitlement, Publication


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "access_type", "price_minor", "currency", "is_listed", "published_at")
    list_filter = ("access_type", "is_listed", "currency")
    search_fields = ("title", "slug", "owner__username")


@admin.register(Entitlement)
class EntitlementAdmin(admin.ModelAdmin):
    list_display = ("user", "publication", "source", "starts_at", "expires_at")
    list_filter = ("source",)
    search_fields = ("user__username", "publication__title", "publication__slug")
