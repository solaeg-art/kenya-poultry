from django.contrib import admin

from apps.privacy.models import ReportDefinition


@admin.register(ReportDefinition)
class ReportDefinitionAdmin(admin.ModelAdmin):
    list_display = ("version", "cohort_cutoff", "measurement_date")
