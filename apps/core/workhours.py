"""Working hours for the support clock (NFR-005, Q-079 c) and working days
(Q-036).

A working hour is a clock hour, East Africa Time, on a working day: Monday
to Friday, 00:00 to 24:00, excluding the Kenyan public holidays in komy's
holiday list. The list is read on every call, so a holiday added while a
clock runs takes effect at once.
"""
import datetime as dt

from apps.core import clock
from apps.core.models import Holiday


def _holidays():
    return set(Holiday.objects.values_list("date", flat=True))


def is_working_day(d, holidays=None):
    if d.weekday() >= 5:
        return False
    holidays = _holidays() if holidays is None else holidays
    return d not in holidays


def working_seconds_between(start, end):
    """Seconds of working time between two aware datetimes."""
    if end <= start:
        return 0
    holidays = _holidays()
    start = start.astimezone(clock.EAT)
    end = end.astimezone(clock.EAT)
    total = 0.0
    day = start.date()
    while day <= end.date():
        if is_working_day(day, holidays):
            day_start = clock.start_of_day_eat(day)
            lo = max(start, day_start)
            hi = min(end, day_start + dt.timedelta(days=1))
            if hi > lo:
                total += (hi - lo).total_seconds()
        day += dt.timedelta(days=1)
    return total


def add_working_hours(start, hours):
    """The moment at which `hours` working hours have passed since start."""
    holidays = _holidays()
    remaining = dt.timedelta(hours=hours)
    cursor = start.astimezone(clock.EAT)
    while True:
        day_end = clock.start_of_day_eat(cursor.date()) + dt.timedelta(days=1)
        if is_working_day(cursor.date(), holidays):
            available = day_end - cursor
            if available >= remaining:
                return cursor + remaining
            remaining -= available
        cursor = day_end


def one_working_day_after(start):
    """End of the next working day after start (komy call tasks are due
    within one working day)."""
    holidays = _holidays()
    day = start.astimezone(clock.EAT).date() + dt.timedelta(days=1)
    while not is_working_day(day, holidays):
        day += dt.timedelta(days=1)
    return clock.start_of_day_eat(day) + dt.timedelta(days=1)
