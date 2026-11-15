from django.contrib.admin.apps import AdminConfig


class KomyAdminConfig(AdminConfig):
    default_site = "apps.web.admin_site.KomyAdminSite"

    def ready(self):
        super().ready()
        from django.contrib.admin.models import LogEntry
        from django.db.models.signals import post_save

        from apps.web.admin_site import _log_admin_change

        post_save.connect(_log_admin_change, sender=LogEntry, dispatch_uid="admin-change-to-event-log")
