from django.contrib import admin

from apps.parties.models import TermsVersion


@admin.register(TermsVersion)
class TermsVersionAdmin(admin.ModelAdmin):
    list_display = ("role", "version", "current", "published_at")
