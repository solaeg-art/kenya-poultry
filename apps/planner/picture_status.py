"""The picture company's status record and the one gate (TASK-048, ADR-021).

A code-held record (picture_record.json, changed only by a release) says
whether the picture company may receive anything. One gate reads it:

* off production (every test copy) it gives only STAND_IN;
* in production it gives NO_KEY (the key is not set), NOT_YET (the
  acceptance or the lawyer's view reference is missing), ALLOWED (before the
  deadline, or the three steps recorded with the finding "adequate") or
  STOPPED (at or after the deadline without the three steps).

The start is the earliest launch time or first real sending time held in any
of the three places (platform database, the planner database's launch
record, this record); the deadline is 00:00 East Africa Time on the same day
of the next calendar month (komy's rule, DEC-036), or on the last day of
that month when it has no such day. Writing the launch time is SLICE-015;
here it is only read, and where none exists the gate acts as "before
launch". The first real sending time is written once into both databases
(ADR-021 (8)). Nothing here makes a request: the gate asks the provider
(picture_provider) which copy this is.
"""
import calendar
import copy
import datetime as dt
import hashlib
import json
import logging
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, connections

from apps.core import alerts, clock
from apps.planner import picture_provider

log = logging.getLogger(__name__)

RECORD_FILE = Path(__file__).resolve().parent / "picture_record.json"

STAND_IN = "stand-in"
NO_KEY = "no key"
NOT_YET = "not yet allowed"
ALLOWED = "allowed"
STOPPED = "stopped"

# The gate answers under which a new plan is marked "no pictures" for good.
NO_PICTURE_STATES = (NO_KEY, NOT_YET, STOPPED)

ADEQUATE = "adequate"
MOST_MONTHS = 3
TIME_FORM = "%Y-%m-%dT%H:%M:%SZ"
UNKNOWN_KEEPING_KEY = "picture.notice_keeping_unknown"
COMPANY_SLOT = "[company]"

ALERT_NEAR = "picture_deadline_near"
ALERT_STOPPED = "picture_stopped"
WARN_DAYS = 7


# --------------------------------------------------------------- the record


_cache = {}


def load_record(path=None):
    """The status record, parsed once per change of the file (its size and
    modification time), so a page render does not re-read it. A copy is
    returned, so no caller can change the cached record."""
    path = Path(path or RECORD_FILE)
    info = path.stat()
    key = (str(path), info.st_mtime_ns, info.st_size)
    if key not in _cache:
        _cache.clear()
        _cache[key] = json.loads(path.read_text(encoding="utf-8"))
    return copy.deepcopy(_cache[key])


def fingerprint(path=None):
    """The record's own fingerprint: SHA-256 of the file's bytes."""
    return hashlib.sha256(Path(path or RECORD_FILE).read_bytes()).hexdigest()


def fingerprint_groups(path=None):
    """The fingerprint as komy's page shows it: the whole SHA-256 in groups
    of 8 characters (a page holds no unbroken 32-character hex string)."""
    full = fingerprint(path)
    return " ".join(full[i:i + 8] for i in range(0, len(full), 8))


def format_time(moment):
    """Whole seconds UTC, as komy's page shows a time."""
    return moment.astimezone(dt.timezone.utc).replace(microsecond=0).strftime(TIME_FORM)


def parse_time(text):
    """A record time ("" gives None); anything but whole seconds UTC raises ValueError."""
    if not text:
        return None
    return dt.datetime.strptime(text, TIME_FORM).replace(tzinfo=dt.timezone.utc)


def _reference(record, name):
    entry = record.get(name) or {}
    return str(entry.get("reference") or "").strip()


def _three_steps(record):
    """(i), (ii) and (iii) all recorded, the finding "adequate"."""
    exception = record.get("exception_check") or {}
    return bool(_reference(record, "keeping_terms") and _reference(record, "terms_accepted")
                and _reference(record, "exception_check")
                and str(exception.get("finding") or "").strip().lower() == ADEQUATE)


# ------------------------------------------------------------ the deadline


def deadline_after(start, months=1):
    """00:00 East Africa Time on the same day `months` calendar months after
    the start's East Africa day, or on the last day of that month when it
    has no such day (31 January gives the last day of February)."""
    day = start.astimezone(clock.EAT).date()
    year, month = divmod(day.year * 12 + (day.month - 1) + months, 12)
    month += 1
    last = calendar.monthrange(year, month)[1]
    return dt.datetime(year, month, min(day.day, last), tzinfo=clock.EAT)


# ----------------------------------------------- the three places of the start


def _platform_row():
    from apps.planner.models import PictureCompany

    return PictureCompany.objects.filter(id=1).first()


def _planner_row():
    """(launch time, first sending time) of the planner database's launch
    record, or (None, None) when it has no row or does not answer: a lost
    copy never moves the start later (the other copies still hold it)."""
    try:
        with connections["planner"].cursor() as cursor:
            cursor.execute("SELECT launch_time, first_sending_time FROM planner_picturelaunch WHERE id = 1")
            row = cursor.fetchone()
    except DatabaseError:
        return None, None
    return row if row else (None, None)


def held(record=None):
    """Every launch time and first real sending time held, by place."""
    record = record if record is not None else load_record()
    platform = _platform_row()
    planner_launch, planner_first = _planner_row()
    return {
        "launch": {
            "platform": platform.launch_time if platform else None,
            "planner": planner_launch,
            "record": parse_time(record.get("launch_time", "")),
        },
        "first": {
            "platform": platform.first_sending_time if platform else None,
            "planner": planner_first,
            "record": parse_time(record.get("first_sending_time", "")),
        },
    }


def _earliest(values):
    values = [v for v in values if v is not None]
    return min(values) if values else None


def launch_time(record=None):
    """The earliest launch time held anywhere, or None."""
    return _earliest(held(record)["launch"].values())


def first_sending_time(record=None):
    """The earliest first real sending time held anywhere, or None."""
    return _earliest(held(record)["first"].values())


def start_time(record=None):
    """The start: the earliest launch time or first real sending time held
    in any place (Q-157)."""
    places = held(record)
    return _earliest(list(places["launch"].values()) + list(places["first"].values()))


# ---------------------------------------------------------------- the gate


def _key_set():
    return bool(str(getattr(settings, "PLANNER_PICTURE_CREDENTIAL", "") or "").strip())


def status(record=None, now=None):
    """The gate's full answer: {"state", "start", "deadline", "exception"}.
    `deadline` is None before launch (no start held) and for STAND_IN, NO_KEY
    and NOT_YET; `exception` is True once the three steps are recorded
    "adequate"."""
    record = record if record is not None else load_record()
    now = now or clock.now()
    answer = {"state": None, "start": None, "deadline": None, "exception": _three_steps(record)}
    if not picture_provider.is_production():
        answer["state"] = STAND_IN
        return answer
    if not _key_set():
        answer["state"] = NO_KEY
        return answer
    if not (_reference(record, "risk_017_acceptance") and _reference(record, "lawyer_view")):
        answer["state"] = NOT_YET
        return answer
    start = start_time(record)
    answer["start"] = start
    if start is not None:
        answer["deadline"] = deadline_after(start, int(record["rule_months"]))
    if answer["exception"] or answer["deadline"] is None or now < answer["deadline"]:
        answer["state"] = ALLOWED
    else:
        answer["state"] = STOPPED
    return answer


def gate(record=None, now=None):
    """The gate's state alone: asked at every new step 1 and before every
    picture admission."""
    return status(record, now)["state"]


# ------------------------------------------------- the first real sending


def _write_planner(moment):
    """Keep the planner launch record's first sending time, once."""
    with connections["planner"].cursor() as cursor:
        cursor.execute(
            "INSERT INTO planner_picturelaunch (id, launch_time, first_sending_time) VALUES (1, NULL, %s) "
            "ON CONFLICT (id) DO UPDATE SET first_sending_time = "
            "COALESCE(planner_picturelaunch.first_sending_time, EXCLUDED.first_sending_time)", [moment])


def _write_platform(moment):
    from apps.planner.models import PictureCompany

    PictureCompany.objects.get_or_create(id=1)
    PictureCompany.objects.filter(id=1, first_sending_time__isnull=True).update(first_sending_time=moment)


def record_first_sending(record=None, now=None):
    """Write the first real sending time once, in whole seconds UTC, into
    the platform database and the planner database's launch record, with the
    earliest-value rule: a value already held anywhere is copied to the other
    place, never replaced. Returns the time held."""
    record = record if record is not None else load_record()
    now = (now or clock.now()).replace(microsecond=0)
    places = held(record)["first"]
    value = _earliest(places.values()) or now
    if places["platform"] is None:
        _write_platform(value)
    # the platform row is written first and the value it actually holds is
    # copied to the planner record, so two admissions at once cannot leave
    # the copies different
    held_now = _platform_row().first_sending_time
    if places["planner"] is None:
        _write_planner(held_now)
    return held_now


def admit(record=None, now=None):
    """Called before every picture admission (the picture loop, TASK-051):
    the gate's answer, and under ALLOWED the first real sending time is
    written once. Under every other state nothing is written."""
    record = record if record is not None else load_record()
    state = gate(record, now)
    if state == ALLOWED:
        record_first_sending(record, now)
    return state


# ------------------------------------------------------------- the notice


def notice_line(lang, record=None):
    """The picture-company line of the notice and "What we keep" (FR-011,
    ADR-021 (5)): "we do not yet know how long it keeps what it receives"
    until (i) is recorded, then the approved keeping line the record names."""
    from apps.planner import wording

    record = record if record is not None else load_record()
    key = record["keeping_line_key"] if _reference(record, "keeping_terms") else UNKNOWN_KEEPING_KEY
    return wording.text(key, lang).replace(COMPANY_SLOT, record["company"])


# ------------------------------------------------------------ the component check


def inventory_state(record=None, now=None):
    """The component check's reading of the picture company (ADR-021 (6)):
    (text, fails). The text is shown beside the component; `fails` is True
    when the check must fail for it."""
    record = record if record is not None else load_record()
    answer = status(record, now)
    state = answer["state"]
    if state == STAND_IN:
        return "not sending (stand-in only)", False
    if state == NO_KEY:
        return "not sending (no key)", False
    if state == ALLOWED and answer["exception"]:
        return "allowed by exception", False
    if state == ALLOWED:
        if answer["deadline"] is None:
            return "allowed by accepted risk until 1 month after launch", False
        return f"allowed by accepted risk until {answer['deadline'].astimezone(clock.EAT):%Y-%m-%d}", False
    return f"not allowed ({state})", True


# ------------------------------------------------------------------ alerts


def run_alerts(record=None, now=None):
    """The two alerts, once each, through the existing alert function, with
    no farmer data: 7 days before the deadline, and when STOPPED begins.
    Returns the kinds sent. Off production and under NO_KEY or NOT_YET there
    is nothing to say."""
    from apps.planner.models import PictureCompany

    record = record if record is not None else load_record()
    now = now or clock.now()
    answer = status(record, now)
    sent = []
    if answer["state"] not in (ALLOWED, STOPPED) or answer["exception"] or answer["deadline"] is None:
        return sent
    PictureCompany.objects.get_or_create(id=1)
    row = PictureCompany.objects.get(id=1)
    day = f"{answer['deadline'].astimezone(clock.EAT):%Y-%m-%d}"
    if answer["state"] == STOPPED:
        if row.stopped_alert_at is None:
            alerts.send(ALERT_STOPPED, f"Pictures have stopped: the deadline {day} passed without the three steps recorded.")
            PictureCompany.objects.filter(id=1, stopped_alert_at__isnull=True).update(stopped_alert_at=now)
            sent.append(ALERT_STOPPED)
    elif now >= answer["deadline"] - dt.timedelta(days=WARN_DAYS) and row.near_alert_at is None:
        alerts.send(ALERT_NEAR, f"Pictures stop on {day} unless the three steps are recorded (7 days left).")
        PictureCompany.objects.filter(id=1, near_alert_at__isnull=True).update(near_alert_at=now)
        sent.append(ALERT_NEAR)
    return sent


# ----------------------------------------------------------------- startup


def startup_problems(record=None, *, environment=None, standin_on=None, provider=None):
    """Everything that must stop a copy from starting, as plain lines:
    a rule that could pass 3 months after the start, a time in another form,
    a keeping-terms reference without an approved keeping line, and, in
    production, the stand-in switch on or a provider but the real one
    (ADR-021 (3), (5), (9), ADR-014). Arguments default to the running
    site's own."""
    from apps.planner import wording

    record = record if record is not None else load_record()
    environment = environment if environment is not None else getattr(settings, "ENVIRONMENT", "")
    standin_on = standin_switch_on() if standin_on is None else standin_on
    provider = provider if provider is not None else picture_provider.current()
    problems = []
    months = record.get("rule_months")
    if not isinstance(months, int) or isinstance(months, bool) or not 1 <= months <= MOST_MONTHS:
        problems.append(f"the picture record's rule could give a deadline later than {MOST_MONTHS} months after the start")
    for name in ("launch_time", "first_sending_time"):
        try:
            parse_time(record.get(name, ""))
        except (ValueError, TypeError):
            problems.append(f"the picture record's {name} is not whole seconds UTC")
    if _reference(record, "keeping_terms") and record.get("keeping_line_key") not in wording.ENTRIES:
        problems.append("the picture record holds a keeping-terms reference but no approved keeping line")
    if environment == "production":
        if standin_on:
            problems.append("the picture stand-in switch is on in production")
        if provider is not picture_provider.REAL:
            problems.append("the picture provider in production is not the real one")
    return problems


def standin_switch_on():
    """The picture stand-in switch: PLANNER_PICTURE_STANDIN when set, else on
    off production and off in production, so no copy needs a value."""
    value = getattr(settings, "PLANNER_PICTURE_STANDIN", None)
    if value is None or str(value).strip() == "":
        return getattr(settings, "ENVIRONMENT", "") != "production"
    return str(value).strip().lower() in ("on", "true", "yes", "1")


def startup_check():
    """Refuse to start (raise) when startup_problems finds anything."""
    problems = startup_problems()
    if problems:
        raise ImproperlyConfigured("; ".join(problems))
