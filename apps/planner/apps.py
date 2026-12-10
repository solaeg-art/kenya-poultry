"""The farm planner (ADR-001): a new Django app inside the platform.

TASK-005's slice: the public two-language form (FR-001), the notice before
the submit button (FR-011), server-side validation against the made-up
ranges table with the plain refusal message (FR-009), the invalid-input
count, and the form token claimed once by a unique insert so a double tap
never makes two plans (ADR-005). The full rule engine (TASK-006) and the
full Claude client, stand-in and check (TASK-007) replace this slice's
thinnest pieces without changing the form or the addresses.
"""
import logging
import os
import sys
import warnings
from contextlib import contextmanager

from django.apps import AppConfig

# Migration commands that compare the models with the migration history
# (the two that build a model state: makemigrations and migrate).
MIGRATION_COMMANDS = frozenset({"makemigrations", "migrate"})

# Commands that never run the limits list check, under any settings: the
# migration commands (ADR-016 (8), packet Constraints (vii)).
NO_CHECK_COMMANDS = frozenset({"makemigrations", "migrate", "sqlmigrate"})

_state = {"original": None}


def command_name(argv):
    """The management command in an argv list: the first argument that is
    not an option, as Django's own command-line scan finds it."""
    for arg in argv[1:]:
        if not arg.startswith("-"):
            return arg
    return None


def startup_decision(argv, process, environment, modules):
    """What the ready step does about the limits list check (ADR-016 (8),
    Constraints (ii) and (vii)): "worker" runs the worker's start-up check
    (only with NAKURU_PROCESS "worker" and the "worker" command together);
    "session" runs the test fallback's in-process check (only with
    ENVIRONMENT "test" inside a pytest session that is not a management
    command); None runs nothing. makemigrations, migrate and sqlmigrate
    never run it, under any settings."""
    from apps.planner import limitsgate

    command = command_name(argv)
    if command in NO_CHECK_COMMANDS:
        return None
    if process == "worker" and command == "worker":
        return "worker"
    if (environment == "test" and "pytest" in modules
            and not limitsgate.is_management_command(argv)):
        return "session"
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
        from apps.planner.models import Plan

        model_state = ModelState.from_model(Plan)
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

        # Migration commands (and only they) see the plan model, so the
        # check "models match migrations" covers it (T-026).
        if command_name(sys.argv) in MIGRATION_COMMANDS:
            _switch_on()

        # The limits list check (ADR-016 (8)): only the background worker
        # runs it at its start, and a pytest session runs it once
        # in-process (the test fallback). Never raises: the worker's job
        # loop starts whatever happens here.
        from django.conf import settings

        try:
            from apps.planner import limitsgate

            decision = startup_decision(
                sys.argv, os.environ.get("NAKURU_PROCESS", "web"),
                getattr(settings, "ENVIRONMENT", None), sys.modules)
            if decision == "worker":
                with warnings.catch_warnings():
                    # The ready step reads and writes the status record on
                    # purpose, in the worker only (Constraints (ii)).
                    warnings.simplefilter("ignore", RuntimeWarning)
                    limitsgate.startup()
            elif decision == "session":
                limitsgate.run_session()
        except Exception as exc:  # noqa: BLE001 - nothing may stop the process
            # the same one line limitsgate.log_step writes (limitsgate itself
            # may be what failed to import)
            logging.getLogger("apps.planner.limitsgate").error(
                "limits check step %s failed: %s", "start-up check", type(exc).__name__)
