"""The Claude pot's reconciliation after a platform database restore
(TASK-040, design "Rollback" step (2), Claude pot only).

Run by hand, guided, by komy after the restore, with the planner switch off:

    python manage.py reconcile_claude_pot

It clears every running text attempt, then rebuilds the set-asides from what
each plan row holds: an entry of a kept plan is kept again, an entry of an
unconfirmed plan past its release time is released, a missing entry of a plan
still inside its release time is re-created. Running it again changes
nothing. It prints counts only.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.planner import claude_money, plans


class Command(BaseCommand):
    help = "After a restore: clear running attempts and put the Claude set-asides right."

    def handle(self, *args, **options):
        verdict, counts = plans.reconcile_claude_pot()
        if verdict == claude_money.NO_RATE:
            raise CommandError(
                "No exchange rate is set, so nothing was changed. Set the rate on the planner "
                "page in the back office, then run this again.")
        self.stdout.write(
            f"Set-asides re-created: {counts['recreated']}. Set-asides kept again: {counts['rekept']}. "
            f"Set-asides released: {counts['released']}. Running attempts cleared: {counts['cleared']}.")
        if counts["over_cap"]:
            self.stdout.write(
                "Warning: recorded cost plus open amounts is over the cap. New plans stay paused "
                "until room returns; no confirmed plan was dropped.")
