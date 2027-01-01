"""The planner's hourly job (TASK-008, ADR-015): plans are deleted 30 days
after the last visit, and attempts stuck in "writing" or "confirming", and
stopped remakes (TASK-066), for more than 5 minutes are cleared and counted
once as not made.

The job runs on every copy in every switch state and never reads the
switch (ADR-014): old plans must go whether or not the public form is on.
It is idempotent: a second run finds nothing more to do. It takes no lock
on the call slots and never waits for a running request.

The sweep runs no other check (TASK-023 removed the daily limits list
check, ADR-016 (5)) except the daily alert while no exchange rate is set
(TASK-036), the hourly release of due Claude set-asides (TASK-037), on the 1st, komy's monthly
summary (TASK-039) and, over the day just ended, the withheld and not-made
shares (TASK-058); it also retries the finding step (TASK-064) and finishes an
unfinished resume (TASK-065). Its run record
holds only the two numbers.
"""
import logging

from django.db import Error as DatabaseFailure
from django.db import connections

from apps.planner import claude_alerts, claude_money, findings, picture_loop, picture_status, plans, resume
from apps.planner.models import ClaudeTidyRun

log = logging.getLogger(__name__)


def _planner_answers():
    """Does the planner database answer right now?"""
    try:
        with connections["planner"].cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except DatabaseFailure:
        return False


def _monthly_summary():
    """komy's summary on the 1st (TASK-039), after the releases and recording
    so that it can never stop them; its failure is logged, not raised."""
    try:
        claude_money.monthly_summary()
    except Exception:  # noqa: BLE001 - the hourly money steps must not depend on the summary
        log.exception("the monthly summary could not be sent")


def _picture_alerts():
    """The picture company's two alerts (TASK-048, ADR-021 (7)): 7 days
    before the deadline and when the stop begins, once each. Off production
    the gate gives only the stand-in and this does nothing. Its failure is
    logged, not raised, so it can never stop the hourly money steps."""
    try:
        picture_status.run_alerts()
    except Exception:  # noqa: BLE001 - the hourly money steps must not depend on the alerts
        log.exception("the picture alerts could not be checked")


def _share_alerts():
    """komy's alerts about the day just ended (TASK-058). Its failure is
    logged, not raised, so it can never stop the hourly money steps."""
    try:
        claude_alerts.judge_ended_day()
    except Exception:  # noqa: BLE001 - the hourly money steps must not depend on the alerts
        log.exception("the day's shares could not be judged")


def _finding_step():
    """komy's finding step again (TASK-064). Its failure is logged, not raised,
    so it can never stop the hourly money steps (TASK-065)."""
    try:
        findings.run_step()
    except Exception:  # noqa: BLE001 - the hourly money steps must not depend on the finding step
        log.exception("the finding step could not finish")


def _finish_resume():
    """Finish an unfinished resume (TASK-065, design flow 7). A refused or
    failed one stays resuming and never stops the hourly money steps."""
    try:
        resume.finish()
    except resume.Refused:
        log.warning("the resume is refused; the harm pause stays")
    except Exception:  # noqa: BLE001 - the hourly money steps must not depend on the resume
        log.exception("the resume could not be finished")


def pictures():
    """The body of the `planner_pictures` job: keep the picture loop alive and
    return at once (TASK-051, ADR-020 (1))."""
    return picture_loop.ensure()


def sweep():
    """The body of the job; the numbers go into the run row. Besides the money
    and plan steps named below it retries komy's finding step (TASK-064) and
    then finishes an unfinished resume (TASK-065).

    TASK-038: the steps that need no planner read run first and always (due
    set-asides, holds past their budget plus 10 minutes, released entries,
    the daily rate alert), so a lost planner database never stops them. The
    planner-reading steps (stopped-attempt clearing, 30-day deletion, set-asides
    without a live plan, set-asides of shown plans, kept-time copy-back) run
    next; when the planner database cannot be read they are skipped, the
    failed reach is recorded in the platform database and the error is raised
    again, so the job's own failure record and the 3-hour heartbeat alert
    still fire. The return and the run row keep exactly the two numbers; the
    other counts go to `ClaudeTidyRun`."""
    run = ClaudeTidyRun(planner_reached=True)
    cleared = deleted = 0
    failure = None
    try:
        claude_money.rate_alert()
        run.due_released = claude_money.release_due()
        run.holds_recorded = claude_money.record_stopped_holds()
        picture_loop.stop_holds()
        _monthly_summary()
        _picture_alerts()
        _share_alerts()
        try:
            cleared = plans.clear_stale_attempts()
            _finding_step()                     # TASK-064: after the stuck attempts went back
            _finish_resume()                    # TASK-065: after the finding step
            deleted = plans.delete_expired()
            run.orphans_released = claude_money.release_without_plan(plans.set_asides_with_a_plan)
            run.shown_released = claude_money.release_shown(plans.set_asides_of_shown_plans)
            plans.copy_back_kept_times()
            picture_loop.stop_pictures()
            picture_loop.release_complete()
        except DatabaseFailure as error:
            # a failed planner reach only when the planner database does not
            # answer; a platform-database error is raised the same way but is
            # not recorded as a failed planner reach (review finding 2)
            run.planner_reached = _planner_answers()
            failure = error
        run.entries_deleted = claude_money.delete_released()
    finally:
        run.cleared, run.deleted = cleared, deleted
        run.save()
    if failure is not None:
        raise failure
    return {"deleted": deleted, "cleared": cleared}
