"""The farm planner (ADR-001): a new Django app inside the platform.

TASK-005's slice: the public two-language form (FR-001), the notice before
the submit button (FR-011), server-side validation against the made-up
ranges table with the plain refusal message (FR-009), the invalid-input
count, and the form token claimed once by a unique insert so a double tap
never makes two plans (ADR-005). The full rule engine (TASK-006) and the
full Claude client, stand-in and check (TASK-007) replace this slice's
thinnest pieces without changing the form or the addresses.
"""
from django.apps import AppConfig


class PlannerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.planner"
    verbose_name = "Farm planner"
