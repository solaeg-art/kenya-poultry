"""TASK-068: the test-only part added to TASK-059's closed copy. Only
`tests/planner_task068_settings.py` loads it; no production setting, hook or
variable knows about it.

Inside the copy's web processes and worker it does three things:

- the made-up table versions of the folder NAKURU_TASK068_TABLES are read as
  loaded tables;
- every request to either AI stand-in adds one line to a file beside the
  control file, so the test can count the requests of all processes;
- a named gate, listed in the control file, holds a request at that point until
  the test removes the name: "admit", "confirm" and "remake" just before the
  locked step of a submit, a Confirm and a remake, "picture" just before the
  locked step of a picture admission, "claude" while a text request waits.
"""
import os
import threading
import time
from pathlib import Path

from django.apps import AppConfig

from tests import planner_closed_copy

TABLES = "NAKURU_TASK068_TABLES"
GATE_SECONDS = 80


def arrivals(control, name):
    """How many requests have reached the gate `name`."""
    control = Path(control)
    return len(list(control.parent.glob(f"{control.name}.at-{name}.*")))


def requests_file(control):
    return Path(f"{control}.requests")


def _control():
    return os.environ[planner_closed_copy.CONTROL]


def _gate(name):
    if name not in planner_closed_copy._read().get("gates", []):
        return
    Path(f"{_control()}.at-{name}.{os.getpid()}-{threading.get_ident()}").touch()
    deadline = time.monotonic() + GATE_SECONDS
    while name in planner_closed_copy._read().get("gates", []):
        if time.monotonic() > deadline:
            raise RuntimeError(f"the test never released the gate {name}")
        time.sleep(0.02)


def _asked(kind):
    with requests_file(_control()).open("a", encoding="utf-8") as out:
        out.write(f"{kind}\n")


def _wrap(module, name, before):
    real = getattr(module, name)

    def wrapped(*args, **kwargs):
        before()
        return real(*args, **kwargs)

    setattr(module, name, wrapped)


class Task068Copy(AppConfig):
    name = "tests.planner_task068_copy"

    def ready(self):
        from apps.planner import claude_money, findings, picture_loop, picture_standin, standin

        real = findings.table_dirs
        findings.table_dirs = lambda: real() + [Path(os.environ[TABLES])]

        def claude():
            _asked("claude")
            _gate("claude")

        _wrap(standin, "record", claude)
        _wrap(picture_standin, "answer", lambda: _asked("picture"))
        _wrap(claude_money, "admit", lambda: _gate("admit"))
        _wrap(claude_money, "confirm_admit", lambda: _gate("confirm"))
        _wrap(claude_money, "admit_remake", lambda: _gate("remake"))
        _wrap(picture_loop, "_take", lambda: _gate("picture"))
