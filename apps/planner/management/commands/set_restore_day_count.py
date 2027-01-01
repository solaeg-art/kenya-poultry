"""Step (4) of the platform database restore (TASK-067, design "Rollback"):
set today's overall count of new plans to 60, when the restore point is today.

Run by hand, guided, by komy:

    python manage.py set_restore_day_count 2027-06-14

The value is today's day in East Africa Time; any other day is refused. It
changes nothing else, works with the planner switch off and needs no rate.
Running it again changes nothing. It prints the day and the count before and
after only.
"""
import datetime as dt

from django.core.management.base import BaseCommand, CommandError

from apps.planner import limits


class Command(BaseCommand):
    help = "After a restore: set today's overall count of new plans to the day's limit."

    def add_arguments(self, parser):
        parser.add_argument("day", help="today in East Africa Time, as year-month-day")

    def handle(self, *args, **options):
        try:
            day = dt.date.fromisoformat(options["day"])
        except ValueError:
            raise CommandError("Type the day as year-month-day, for example 2027-06-14.") from None
        try:
            before, after = limits.fill_today(day)
        except ValueError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(f"{day}: count of new plans was {before}, now {after}.")
