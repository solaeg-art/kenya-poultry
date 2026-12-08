"""The daily log-age check (ADR-005, CON-006, TASK-011 AC4).

A timer on the server rotates and trims the host journal each night and
writes a small status file: the age of the oldest remaining entry and the
time of that run. The worker reads the file, read-only, once a day and
alerts komy, through the existing alert function, when the oldest entry is
over 6 days old, or the file is missing or unreadable, or the run time in it
is over 2 days old. The job returns what it read, so the job-run record keeps
it for every day. No internet address, message or personal data is read,
written or alerted: ages and times only.
"""
import datetime as dt
import os

from apps.core import alerts, clock
from apps.core.models import JobRun

JOB = "log_age"
KIND = "log_age"
MAX_OLDEST = dt.timedelta(days=6)
MAX_RUN_AGE = dt.timedelta(days=2)
DEFAULT_STATUS_FILE = "/var/lib/nakuru-logs/status"
MISSING = "missing"


def status_path():
    return os.environ.get("NAKURU_LOG_STATUS_FILE", DEFAULT_STATUS_FILE)


def read_status(path=None):
    """(oldest-entry age in seconds, time of the timer run) or None when the
    file is missing or cannot be understood."""
    try:
        with open(path or status_path(), encoding="ascii", errors="replace") as handle:
            fields = dict(line.strip().split("=", 1) for line in handle if "=" in line)
        age = int(fields["oldest_entry_age_seconds"])
        run_at = dt.datetime.fromisoformat(fields["run_at"].replace("Z", "+00:00"))
    except (OSError, KeyError, ValueError):
        return None
    if age < 0 or run_at.tzinfo is None:
        return None
    return age, run_at


def _words(seconds):
    return f"{seconds // 86400} days {seconds % 86400 // 3600} hours"


def check():
    now = clock.now()
    status = read_status()
    problems = []
    if status is None:
        problems.append("the status file is missing or unreadable")
        counts = {"oldest_entry_age_seconds": MISSING, "timer_run_at": MISSING}
    else:
        age, run_at = status
        counts = {"oldest_entry_age_seconds": age, "timer_run_at": run_at.isoformat()}
        if dt.timedelta(seconds=age) > MAX_OLDEST:
            problems.append(f"the oldest log entry is {_words(age)} old (limit 6 days)")
        if now - run_at > MAX_RUN_AGE:
            problems.append(f"the daily log trim last ran {_words(int((now - run_at).total_seconds()))} ago (limit 2 days)")
    if problems:
        alerts.send(KIND, "Log age check: " + "; ".join(problems) + ". See the log-limits steps in docs/runbooks/hosted-staging.md.")
    counts["alerted"] = bool(problems)
    return counts


def recent_runs_text(limit=10):
    """The job's last runs in plain words, for deploy/server/host/check-logs.sh."""
    runs = list(JobRun.objects.filter(job=JOB).order_by("-started_at")[:limit])
    if not runs:
        return "  No run yet."
    lines = []
    for run in runs:
        when = run.started_at.astimezone(clock.EAT).strftime("%Y-%m-%d %H:%M")
        counts = run.counts or {}
        age = counts.get("oldest_entry_age_seconds", MISSING)
        age_text = age if age == MISSING else _words(int(age))
        lines.append(f"  {when}: " + ("finished" if run.ok else "FAILED")
                     + f"; oldest entry {age_text}; timer ran {counts.get('timer_run_at', MISSING)}"
                     + ("; alerted komy" if counts.get("alerted") else "; no alert"))
    return "\n".join(lines)
