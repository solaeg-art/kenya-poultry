"""Timed restore drill on a staging copy (TASK-006 AC5, VER-101). See
apps.ledger.drill for the steps and the safety checks."""
from django.core.management.base import BaseCommand

from apps.ledger.drill import Drill


class Command(BaseCommand):
    help = "Run the VER-101 restore drill on throwaway staging databases."

    def add_arguments(self, parser):
        parser.add_argument("--record", default="")

    def handle(self, *args, **options):
        Drill(self.stdout, self.style).handle(record=options["record"])
