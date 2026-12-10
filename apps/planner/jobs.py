"""The planner's hourly job (TASK-008, ADR-015): plans are deleted 30 days
after the last visit, and attempts stuck in "writing" for more than 5
minutes are cleared and counted once as not made.

The job runs on every copy in every switch state and never reads the
switch (ADR-014): old plans must go whether or not the public form is on.
It is idempotent: a second run finds nothing more to do. It takes no lock
on the call slots and never waits for a running request.

TASK-015 (ADR-016 (8)): on the first sweep of each EAT day, after the
deletion and the clearing, the worker runs the limits list check (at most
5 minutes). It never raises, so an error in it cannot stop the sweep; it
runs in every switch state.
"""
from apps.planner import limitsgate, plans


def sweep():
    """The body of the job; the numbers go into the run row."""
    cleared = plans.clear_stale_attempts()
    deleted = plans.delete_expired()
    counts = {"deleted": deleted, "cleared": cleared}
    checked = limitsgate.daily()
    if checked is not None:
        counts["limits_check"] = checked
    return counts
