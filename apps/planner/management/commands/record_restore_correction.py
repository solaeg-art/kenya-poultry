"""komy's "restore correction" cost entry (TASK-040, design "Rollback" step
(3)).

Run by hand, guided, once for every UTC day from the restore point's day:

    python manage.py record_restore_correction 2027-06-14 3.25

The first value is the UTC day, the second the whole figure for that day on
Anthropic's usage page, in US dollars. It is recorded in full at the current
rate (each run adds; the safe side is to count more). The output is the
amount and the new recorded total only.
"""
import datetime as dt

from django.core.management.base import BaseCommand, CommandError

from apps.planner import claude_money


class Command(BaseCommand):
    help = "Enter one UTC day's Claude cost (US dollars) as a restore correction."

    def add_arguments(self, parser):
        parser.add_argument("day", help="the UTC day, as year-month-day")
        parser.add_argument("usd", help="the day's figure on Anthropic's usage page, in US dollars")

    def handle(self, *args, **options):
        try:
            day = dt.date.fromisoformat(options["day"])
        except ValueError:
            raise CommandError("Type the day as year-month-day, for example 2027-06-14.") from None
        try:
            kes, month, total = claude_money.record_restore_correction(day, options["usd"])
        except ValueError as error:
            raise CommandError(str(error)) from None
        except LookupError:
            raise CommandError(
                "No exchange rate is set, so nothing was recorded. Set the rate on the planner "
                "page in the back office, then run this again.") from None
        self.stdout.write(
            f"Recorded KES {claude_money._num(kes)} for {day} in the month starting {month}. "
            f"Recorded Claude cost for that month is now KES {claude_money._num(total)}.")
