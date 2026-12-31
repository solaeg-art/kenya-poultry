"""TASK-059: the settings of the closed copy's web processes and worker: the
test settings, the made-up budgets, the clock read from the control file and
the test-only part of `tests/planner_closed_copy.py`. Only the run of
`tests/test_planner_task059.py` names this module."""
from apps.core import clock
from config.settings.test import *  # noqa: F401,F403
from config.settings.test import INSTALLED_APPS, MIDDLEWARE
from tests import planner_closed_copy

clock.now = planner_closed_copy.moment

INSTALLED_APPS = [*INSTALLED_APPS, "tests.planner_closed_copy.ClosedCopy"]
MIDDLEWARE = [*MIDDLEWARE, "tests.planner_closed_copy.served_by"]
globals().update(planner_closed_copy.BUDGETS)
# no settings value of the front door: the copy's own environment value counts
PLANNER_FRONT_DOOR = None
