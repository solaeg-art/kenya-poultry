"""The planner's hourly job (TASK-008, ADR-015): plans are deleted 30 days
after the last visit, and attempts stuck in "writing" for more than 5
minutes are cleared and counted once as not made.

The job runs on every copy in every switch state and never reads the
switch (ADR-014): old plans must go whether or not the public form is on.
It is idempotent: a second run finds nothing more to do. It takes no lock
on the call slots and never waits for a running request.

The sweep runs no other check (TASK-023 removed the daily limits list
check, ADR-016 (5)) except the daily alert while no exchange rate is set
(TASK-036) and the hourly release of due Claude set-asides (TASK-037); its run record holds only the two numbers.
"""
from apps.planner import claude_money, plans


def sweep():
    """The body of the job; the numbers go into the run row."""
    cleared = plans.clear_stale_attempts()
    deleted = plans.delete_expired()
    # TASK-036: the daily alert while no exchange rate is set. A side effect
    # through the existing alert function; the return and the run record
    # keep exactly the two numbers.
    claude_money.rate_alert()
    # TASK-037: every Claude set-aside past its release time is released,
    # and a plan's missing kept time is copied back from the ledger. Neither
    # adds a key to the return or the run record.
    claude_money.release_due()
    plans.copy_back_kept_times()
    return {"deleted": deleted, "cleared": cleared}
