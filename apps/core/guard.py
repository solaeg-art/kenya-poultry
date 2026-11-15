"""Runtime guard for farmer data (ADR-004, VER-102).

Models that hold farmer data use GuardedManager. Any query on them that
runs outside the access-policy module raises UnscopedAccess. A query is in
scope when the policy module built it (scoped queryset) or when it runs
inside policy.system_scope(), which jobs and service steps enter with a
named purpose.

Static coverage (tests/test_build_checks.py) adds the build-time half:
views, admin modules and jobs may not touch these managers directly.
"""
import contextvars

from django.db import models

_scope = contextvars.ContextVar("policy_scope", default=None)


class UnscopedAccess(Exception):
    """Farmer data was read without the access-policy module."""


def current_scope():
    return _scope.get()


class GuardedQuerySet(models.QuerySet):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._policy_scoped = False

    def _clone(self):
        clone = super()._clone()
        clone._policy_scoped = self._policy_scoped
        return clone

    def _chain(self):
        chained = super()._chain()
        chained._policy_scoped = self._policy_scoped
        return chained

    def _check(self):
        if not self._policy_scoped and _scope.get() is None:
            raise UnscopedAccess(f"{self.model._meta.label} read outside the access policy")

    def _fetch_all(self):
        if self._result_cache is None:
            self._check()
        super()._fetch_all()

    def count(self):
        self._check()
        return super().count()

    def exists(self):
        self._check()
        return super().exists()

    def aggregate(self, *args, **kwargs):
        self._check()
        return super().aggregate(*args, **kwargs)

    def iterator(self, *args, **kwargs):
        self._check()
        return super().iterator(*args, **kwargs)

    def update(self, **kwargs):
        self._check()
        return super().update(**kwargs)

    def delete(self):
        self._check()
        return super().delete()

    def mark_scoped(self):
        clone = self._chain()
        clone._policy_scoped = True
        return clone


class GuardedManager(models.Manager.from_queryset(GuardedQuerySet)):
    pass
