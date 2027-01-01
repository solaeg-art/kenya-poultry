"""TASK-068: the settings of the run's closed copy: TASK-059's copy settings
and the test-only part of `tests/planner_task068_copy.py`. Only the run of
`tests/test_planner_task068.py` names this module."""
from tests.planner_closed_copy_settings import *  # noqa: F401,F403
from tests.planner_closed_copy_settings import INSTALLED_APPS

INSTALLED_APPS = [*INSTALLED_APPS, "tests.planner_task068_copy.Task068Copy"]
