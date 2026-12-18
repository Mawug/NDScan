from django.contrib import admin

from .models import Target


@admin.register(Target)
class TargetAdmin(admin.ModelAdmin):
    list_display = ("url", "owner", "created_at", "verified_at")
    search_fields = ("url", "owner__email")
    readonly_fields = ("verification_token",)
