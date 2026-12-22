"""komy's "restore correction" cost entry for the picture pot (TASK-049,
design "Rollback" step (3)).

Run by hand, guided, once for every UTC day from the restore point's day:

    python manage.py record_picture_restore_correction 2027-06-14 3.25

The first value is the UTC day, the second the whole figure for that day on
OpenAI's usage page, in US dollars. It is recorded in full at the current
rate (each run adds). The output is the amount and the new recorded total.
"""
import datetime as dt
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError

from apps.core import clock
from apps.planner import claude_money, picture_money


class Command(BaseCommand):
    help = "Enter one UTC day's picture cost (US dollars) as a restore correction."

    def add_arguments(self, parser):
        parser.add_argument("day", help="the UTC day, as year-month-day")
        parser.add_argument("usd", help="the day's figure on OpenAI's usage page, in US dollars")

    def handle(self, *args, **options):
        try:
            day = dt.date.fromisoformat(options["day"])
            usd = Decimal(options["usd"].strip())
        except (ValueError, InvalidOperation):
            raise CommandError(
                "Type the day as year-month-day and the figure as a number, "
                "for example 2027-06-14 3.25.") from None
        if day > clock.now().astimezone(dt.timezone.utc).date():
            raise CommandError("That UTC day has not come yet.")
        if not usd.is_finite() or usd <= 0 or usd >= claude_money.COST_USD_MAX:
            raise CommandError(
                f"The figure must be above 0 and below {claude_money.COST_USD_MAX:,} dollars.")
        if usd != usd.quantize(Decimal("0.000001")):
            raise CommandError("Use at most 6 digits after the point.")
        try:
            kes, month, total = picture_money.record_restore_correction(day, usd)
        except LookupError:
            raise CommandError(
                "No exchange rate is set, so nothing was recorded. Set the rate on the planner "
                "page in the back office, then run this again.") from None
        self.stdout.write(
            f"Recorded KES {claude_money._num(kes)} for {day} in the month starting {month}. "
            f"Recorded picture cost for that month is now KES {claude_money._num(total)}.")
