"""The farm planner (ADR-001): a new Django app inside the platform.

The public two-language form (FR-001), the notice before the submit button
(FR-011), the plain checks of a submit with the named-back refusal lines
(FR-009), the counts, and the form token claimed once by a unique insert so
a double tap never makes two plans (ADR-005). The ready step installs the
log controls and, for migration commands only, shows the plan model to the
migration state. It runs no other check (ADR-016 (5), TASK-023).
"""
import logging
import sys
from contextlib import contextmanager

from django.apps import AppConfig

# Migration commands that compare the models with the migration history
# (the two that build a model state: makemigrations and migrate).
MIGRATION_COMMANDS = frozenset({"makemigrations", "migrate"})

_state = {"original": None}


def command_name(argv):
    """The management command in an argv list: the first argument that is
    not an option, as Django's own command-line scan finds it."""
    for arg in argv[1:]:
        if not arg.startswith("-"):
            return arg
    return None


def _switch_on():
    """Make Django's migration state include the plan model (owner
    decision (a), T-026). The plan model lives in the planner module's own
    registry (models.py) so the platform-wide model list, and every test
    that walks it, never sees it. makemigrations and migrate build their
    "what the models say" state with ProjectState.from_apps from that
    platform-wide list, so without this they would report the plan table
    as removed. Process-wide and not thread-safe: it replaces
    ProjectState.from_apps until _switch_off() puts the original back, so
    use it only in a migration command or a single-threaded test."""
    if _state["original"] is not None:
        return
    from django.db.migrations.state import ModelState, ProjectState

    original = ProjectState.__dict__["from_apps"]
    base = original.__func__

    def from_apps(cls, apps):
        state = base(cls, apps)
        from apps.planner.models import Picture, Plan

        for model in (Plan, Picture):
            model_state = ModelState.from_model(model)
            state.models[(model_state.app_label, model_state.name_lower)] = model_state
        return state

    ProjectState.from_apps = classmethod(from_apps)
    _state["original"] = original


def _switch_off():
    if _state["original"] is None:
        return
    from django.db.migrations.state import ProjectState

    ProjectState.from_apps = _state["original"]
    _state["original"] = None


@contextmanager
def plan_in_migration_state():
    """Show the plan model to migration checks inside a block (the guard
    test), then restore Django exactly as it was. Test-only, process-wide,
    not thread-safe. If a migration command already switched it on for the
    whole process, the block leaves it on."""
    already = _state["original"] is not None
    _switch_on()
    try:
        yield
    finally:
        if not already:
            _switch_off()


class PlannerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.planner"
    verbose_name = "Farm planner"

    def ready(self):
        # Log controls (TASK-008): the base settings are not changed, so
        # the redaction filter and the AI library's log levels are
        # installed here, in every switch state.
        from apps.planner import logs

        logs.install()

        # The picture company's record and the production refusals
        # (TASK-048, ADR-021 (3), (5), (9)): a record or setting that must
        # never run stops the copy from starting.
        from apps.planner import picture_status

        picture_status.startup_check()

        # TASK-049: money settings in which 3 picture holds exceed the
        # per-plan limit stop the copy from starting.
        from apps.planner import picture_money

        picture_money.startup_check()

        # TASK-070 (ADR-014): on production a missing setting keeps the
        # planner closed. It is logged here and never stops the start.
        from apps.planner import launch_checks

        for refusal, setting in launch_checks.refusals():
            logging.getLogger(__name__).warning("planner: closed: %s; setting %s", refusal, setting)

        # Migration commands (and only they) see the plan model, so the
        # check "models match migrations" covers it (T-026).
        if command_name(sys.argv) in MIGRATION_COMMANDS:
            _switch_on()
