"""The re-sizing step for the Claude money limit (TASK-038, ADR-007, design
flow 17).

Run by hand at a release, with the new settings in force and before the new
web process starts (nothing runs it automatically):

    python manage.py resize_claude_money

When the recorded money settings differ from the running ones it sizes every
untouched set-aside to the new step 2 most-cost and records the new
settings; a set-aside that was drawn on and every running hold stay as they
are. Higher most-costs that would not fit under the cap change nothing and
the command stops with an error, so the old settings stay in use.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.planner import claude_money, picture_money


class Command(BaseCommand):
    help = "Size the untouched Claude set-asides to the new money settings, or refuse."

    def handle(self, *args, **options):
        verdict, count = claude_money.resize()
        if verdict == claude_money.REFUSED and not picture_money.holds_fit():
            raise CommandError(
                "3 picture holds exceed the per-plan limit, so nothing was changed and the old "
                "settings stay in use.")
        if verdict == claude_money.REFUSED:
            raise CommandError(
                "The higher most-costs would not fit under the cap, so nothing was changed "
                "and the old settings stay in use.")
        if verdict == claude_money.NO_RATE:
            raise CommandError("No exchange rate is set, so nothing was changed.")
        if verdict == claude_money.UNCHANGED:
            self.stdout.write("The recorded money settings already match; nothing changed.")
        else:
            self.stdout.write(f"The new money settings are recorded; {count} set-aside(s) re-sized.")
