"""TASK-059: the test-only part that runs inside the closed copy's web
processes and worker. `tests/planner_closed_copy_settings.py` loads it; no
production setting, hook or variable knows about it.

One small control file, named by NAKURU_CLOSED_COPY_CONTROL and written by the
test, holds the made-up moment the copy's clock shows and what the AI stand-in
answers next. Each web response also names the process that served it, so the
run can tell the two web processes apart.
"""
import datetime as dt
import json
import os
from pathlib import Path

from django.apps import AppConfig

CONTROL = "NAKURU_CLOSED_COPY_CONTROL"
SERVED_BY = "X-Closed-Copy-Process"
# Made-up budgets, lower than the shipped ones and above what the day can use.
BUDGETS = {"PLANNER_CLAUDE_CAP_KES": "600", "PLANNER_PICTURE_BUDGET_KES": "2000"}
WITHHELD_REPLY = "[space]\nThe house holds 999 birds.\n[money]\nFeed."


def write_control(path, moment, answer):
    """Replace the control file in one step, so no reader sees half of it."""
    draft = Path(f"{path}.new")
    draft.write_text(json.dumps({"now": moment.isoformat(), "answer": answer}), encoding="utf-8")
    os.replace(draft, path)


def _read():
    return json.loads(Path(os.environ[CONTROL]).read_text(encoding="utf-8"))


def moment():
    return dt.datetime.fromisoformat(_read()["now"])


class ClosedCopy(AppConfig):
    name = "tests.planner_closed_copy"

    def ready(self):
        from apps.planner import standin

        record = standin.record

        def controlled(*args, **kwargs):
            answer = _read()["answer"]
            if answer == "good":
                standin.behave(standin.GOOD)
            elif answer == "withheld":
                standin.script(WITHHELD_REPLY)
            elif answer == "no answer":
                standin.behave(standin.ERROR)
            else:
                standin.answer(*answer)
            return record(*args, **kwargs)

        standin.record = controlled


def served_by(get_response):
    def middleware(request):
        response = get_response(request)
        response[SERVED_BY] = str(os.getpid())
        return response

    return middleware
