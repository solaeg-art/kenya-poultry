"""The picture pot's reconciliation after a platform database restore
(TASK-049, design "Rollback" step (2), picture pot).

Run by hand, guided, by komy after the restore, with the planner switch off:

    python manage.py reconcile_picture_pot

It clears every running text attempt, then rebuilds the picture set-asides
from what each plan row holds. Running it again changes nothing. It prints
counts only.
"""
from django.core.management.base import BaseCommand

from apps.planner import plans


class Command(BaseCommand):
    help = "After a restore: clear running attempts and put the picture set-asides right."

    def handle(self, *args, **options):
        counts = plans.reconcile_picture_pot()
        self.stdout.write(
            f"Picture set-asides re-created: {counts['recreated']}. Set-asides kept again: {counts['rekept']}. "
            f"Set-asides released: {counts['released']}. Running attempts cleared: {counts['cleared']}.")
        if counts["over_budget"]:
            self.stdout.write(
                "Warning: recorded picture cost plus open amounts is over the budget. New plans stay "
                "paused until room returns; no confirmed plan was dropped.")
