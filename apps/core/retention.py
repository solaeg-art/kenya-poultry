"""Retain-until dates set at write (FR-010, ADR-007)."""
import datetime as dt

from apps.core import clock


def three_years_from(value=None):
    value = value or clock.now()
    if isinstance(value, dt.datetime):
        value = value.astimezone(clock.EAT).date()
    return clock.add_years(value, 3)
