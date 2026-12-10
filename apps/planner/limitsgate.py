"""The runtime drift check's gate, status record, worker runs and counts
(ADR-016 (7)(i), (8); packet TASK-015 Constraints (i) to (x)).

Only the background worker runs the check (`execute`): once at its own
start (the planner app's ready step, apps/planner/apps.py) and once per
EAT day inside `planner_sweep` (`daily`). After each run the worker
writes one status record in the platform database for the current
fingerprint and, on a fail or a run stopped at the time limit, sends the
"limits list check failed" alert through the existing alert function with
a dedupe key of the alert kind and the EAT date and a 24-hour window.

Web processes never run the check. `submits_open` reads the latest record
for the current fingerprint: a pass opens new submits; a fail or no
record closes them (the form page and the submit answer with the busy
message). Every other page, plan reading and the jobs are unaffected.

The test fallback: with no record for the fingerprint, and only with
ENVIRONMENT "test" inside a running pytest session that is not a
management command, the session's in-process result stands as the status
(`run_session`, called once by the ready step; it touches no database and
sends no alert).

Every error of the worker's runs is caught here: the step writes a "fail:
error" record where it can, still attempts the alert once, logs one line
holding the step's name and the exception's class only, and returns, so
the worker's job loop and the sweep's deletion and clearing always go on.
"""
import hashlib
import logging
import os
import sys

from django.conf import settings
from django.db.models import F

from apps.core import alerts, clock
from apps.planner import driftcheck, validator
from apps.planner.models import LimitsCheckStatus, LimitsCount

log = logging.getLogger(__name__)

ALERT_KIND = "limits list check failed"
DISAGREE_ALERT_KIND = "refusal disagreement"
ALERT_WINDOW_HOURS = 24
# Each worker run stops after this many seconds (packet Constraints (viii)).
TIME_LIMIT = 300
# A record older than this shows "stale" on komy's page: the daily run
# plus a 2-hour margin (Constraints (vi)).
STALE_AFTER_HOURS = 26

ERROR_REASON = "fail: error"

# The two counts (columns of the daily limits count row).
LIMITS_CHECK_FAILED = "limits_check_failed"
DISAGREE = "disagree"

_session = {"result": None}


# ------------------------------------------------------------ fingerprint

def current_fingerprint():
    """The answer-limits copy's fingerprint together with the fingerprints
    of the engine tables it is checked against, from the files this
    process has loaded (a cheap read)."""
    from apps.planner import tables

    parts = [validator.load_copy().fingerprint]
    parts += [tables.load_table(name).fingerprint for name in validator.ENGINE_TABLES]
    return hashlib.sha256("\n".join(parts).encode("ascii")).hexdigest()


def release():
    """The commit the worker runs, where the copy can read it: the
    release marker in the environment, else "unknown"."""
    return (os.environ.get("NAKURU_RELEASE") or "unknown")[:64]


# ------------------------------------------------------------- the status

def read_record(fingerprint):
    return LimitsCheckStatus.objects.filter(fingerprint=fingerprint).first()


def write_record(fingerprint, passed, reason):
    LimitsCheckStatus.objects.update_or_create(
        fingerprint=fingerprint,
        defaults={"passed": passed, "reason": reason[:200], "release": release(),
                  "checked_at": clock.now()},
    )


def is_management_command(argv):
    """True for a `manage.py` or `django-admin` process."""
    program = os.path.basename(argv[0]) if argv else ""
    return program in ("manage.py", "django-admin", "django-admin.py")


def fallback_applies():
    """The test fallback's two positive signs together: ENVIRONMENT is
    "test" (a value only config/settings/test.py sets) and a pytest
    session is running in a process that is not a management command."""
    return (getattr(settings, "ENVIRONMENT", None) == "test"
            and "pytest" in sys.modules
            and not is_management_command(sys.argv))


def submits_open():
    """May new submits start? The latest record for the current
    fingerprint decides: a pass opens, a fail closes. With no record the
    test fallback's session result stands, and otherwise submits stay
    closed. Any error reading the record closes new submits."""
    try:
        record = read_record(current_fingerprint())
        if record is not None:
            return bool(record.passed)
        if fallback_applies():
            return _session["result"] is True
        return False
    except Exception:  # noqa: BLE001 - a status that cannot be read closes new submits only
        return False


def run_session():
    """The fallback's once-per-session in-process run. No database, no
    alert; its result is kept for `submits_open`."""
    try:
        _session["result"] = bool(driftcheck.run(limit=TIME_LIMIT).ok)
    except Exception:  # noqa: BLE001 - a copy or table the check cannot read is a fail
        _session["result"] = False


# ------------------------------------------------------------- the counts

def count(kind):
    """Add one to today's count of the limits-check turn-aways or of the
    validator and engine disagreements; exactly one increment."""
    if kind not in (LIMITS_CHECK_FAILED, DISAGREE):
        raise ValueError(kind)
    day = clock.today_eat()
    LimitsCount.objects.get_or_create(day=day)
    LimitsCount.objects.filter(day=day).update(**{kind: F(kind) + 1})


def count_turned_away():
    """A form page or submit turned away by the closed gate. A count that
    cannot be written never stops the busy message."""
    try:
        count(LIMITS_CHECK_FAILED)
    except Exception:  # noqa: BLE001
        pass


def disagreement(listed, refused):
    """One refusal where the validator and the engine disagreed: one added
    to the day's count and the "refusal disagreement" alert, at most once
    per EAT day. Answer codes only; neither step may stop the refusal
    page."""
    try:
        count(DISAGREE)
    except Exception:  # noqa: BLE001
        pass
    try:
        alerts.send(
            DISAGREE_ALERT_KIND,
            "The validator and the engine disagreed on a refusal "
            f"(validator: {', '.join(listed) or 'none'}; engine: {', '.join(refused) or 'none'}).",
            dedupe_key=f"{DISAGREE_ALERT_KIND}:{clock.today_eat().isoformat()}",
            dedupe_hours=ALERT_WINDOW_HOURS,
        )
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------- worker runs

def log_step(step, exc):
    log.error("limits check step %s failed: %s", step, type(exc).__name__)


def _alert(reason, fingerprint):
    short = fingerprint[:12] if fingerprint else "none"
    alerts.send(
        ALERT_KIND,
        f"The limits list check failed ({reason}); release {release()}, fingerprint {short}. "
        "New planner submits are closed until a check passes.",
        dedupe_key=f"{ALERT_KIND}:{clock.today_eat().isoformat()}",
        dedupe_hours=ALERT_WINDOW_HOURS,
    )


PASS = "pass"
FAIL = "fail"
NO_RECORD = "no record"


def execute(step):
    """One worker run of the check: the check, the record and the alert.
    Never raises. Returns what really happened: "pass" (a pass record was
    written), "fail" (a fail record was written, the check failed or
    erred) or "no record" (no record could be written, so new submits
    stay closed). The alert is attempted whenever submits stay closed: a
    failed check, an error in the check, or a record that could not be
    written, even after a passing check (readiness-028 F-092)."""
    fingerprint = None
    result = None
    try:
        fingerprint = current_fingerprint()
        result = driftcheck.run(limit=TIME_LIMIT)
    except Exception as exc:  # noqa: BLE001 - any error of the check itself
        log_step(step, exc)
    passed = bool(result is not None and result.ok)
    reason = ERROR_REASON if result is None else result.reason
    if fingerprint is None:
        try:
            fingerprint = current_fingerprint()
        except Exception:  # noqa: BLE001 - nothing to key a record by
            fingerprint = None
    written = False
    if fingerprint is not None:
        try:
            write_record(fingerprint, passed, reason)
            written = True
        except Exception as exc:  # noqa: BLE001 - no record: new submits stay closed
            log_step(step, exc)
    if not (passed and written):
        try:
            _alert(reason if not passed else "record not written", fingerprint)
        except Exception as exc:  # noqa: BLE001 - the alert's own error is caught too
            log_step(step, exc)
    if not written:
        return NO_RECORD
    return PASS if passed else FAIL


def startup():
    """The worker's start-up run (the planner app's ready step)."""
    return execute("start-up check")


def daily():
    """The daily run, called by planner_sweep: on the first sweep of the
    EAT day (no record for the fingerprint from today). Skipped under the
    test fallback, whose in-process result stands. Returns None when not
    run, else what `execute` returns. Never raises."""
    try:
        if fallback_applies():
            return None
        due = True
        try:
            record = read_record(current_fingerprint())
            if record is not None and (
                    record.checked_at.astimezone(clock.EAT).date() >= clock.today_eat()):
                due = False
        except Exception:  # noqa: BLE001 - an unreadable record or copy: run, which handles it
            due = True
        if not due:
            return None
        return execute("daily check")
    except Exception as exc:  # noqa: BLE001 - nothing here may stop the sweep
        log_step("daily check", exc)
        return "fail"


# ------------------------------------------------------- komy's page text

def status_text():
    """One line for komy's planner page: the latest record for the current
    fingerprint, or "no current pass"."""
    try:
        fingerprint = current_fingerprint()
        record = read_record(fingerprint)
    except Exception:  # noqa: BLE001
        return "Limits list check: no current pass (the check could not be read)."
    if record is None:
        return "Limits list check: no current pass."
    age = clock.now() - record.checked_at
    hours, minutes = divmod(int(age.total_seconds() // 60), 60)
    parts = [
        f"Limits list check: {'pass' if record.passed else 'fail'}",
        f"checked {record.checked_at.astimezone(clock.EAT).strftime('%Y-%m-%d %H:%M')} EAT",
        f"age {hours} h {minutes} min",
        f"release {record.release or 'unknown'}",
        f"fingerprint {fingerprint[:12]}",
    ]
    if not record.passed:
        parts.append(f"reason: {record.reason or 'none'}")
    if age.total_seconds() > STALE_AFTER_HOURS * 3600:
        parts.append("stale")
    return "; ".join(parts) + "."
