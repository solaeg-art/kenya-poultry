"""Routes the access log to its own connection (see config.settings.base)."""


class AuditRouter:
    def _is_access_log(self, model):
        # Django's database cache passes a bare internal model without label_lower.
        return getattr(model._meta, "label_lower", None) == "core.accesslog"

    def db_for_read(self, model, **hints):
        return "audit" if self._is_access_log(model) else None

    def db_for_write(self, model, **hints):
        return "audit" if self._is_access_log(model) else None

    def allow_relation(self, obj1, obj2, **hints):
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == "default"
