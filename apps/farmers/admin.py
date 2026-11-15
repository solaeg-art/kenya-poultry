from django.contrib import admin

from apps.farmers.models import NoticeVersion


@admin.register(NoticeVersion)
class NoticeVersionAdmin(admin.ModelAdmin):
    list_display = ("version", "current", "published_at")
