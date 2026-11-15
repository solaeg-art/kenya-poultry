"""The platform's single source of 'now', so tests can control time.

Every rule that depends on time (sessions, code expiry, close at day 7,
retention dates, working hours) reads clock.now(). Tests move it with
clock.set() / clock.advance(); production never does.
"""
import datetime as dt
from zoneinfo import ZoneInfo

from django.utils import timezone

EAT = ZoneInfo("Africa/Nairobi")

_frozen = None


def now():
    return _frozen if _frozen is not None else timezone.now()


def set(value):  # noqa: A001 - deliberate short name for tests
    global _frozen
    if value is not None and timezone.is_naive(value):
        value = value.replace(tzinfo=EAT)
    _frozen = value


def advance(**kwargs):
    set(now() + dt.timedelta(**kwargs))


def reset():
    set(None)


def today_eat():
    return now().astimezone(EAT).date()


def eat(year, month, day, hour=0, minute=0, second=0):
    return dt.datetime(year, month, day, hour, minute, second, tzinfo=EAT)


def start_of_day_eat(d):
    return dt.datetime(d.year, d.month, d.day, tzinfo=EAT)


def quarter_start(value):
    """First day of the calendar quarter (Q-068), as an EAT date."""
    if isinstance(value, dt.datetime):
        value = value.astimezone(EAT).date()
    month = 3 * ((value.month - 1) // 3) + 1
    return dt.date(value.year, month, 1)


def add_years(d, years):
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def add_months(value, months):
    month0 = value.month - 1 + months
    year = value.year + month0 // 12
    month = month0 % 12 + 1
    import calendar

    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)
