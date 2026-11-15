"""Completeness report of the text catalogue for the product-owner's
approval (TASK-008 AC5, LP-7)."""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.ops import catalogue_report


class Command(BaseCommand):
    help = "Write the text catalogue completeness report."

    def add_arguments(self, parser):
        parser.add_argument("--out", default="")

    def handle(self, *args, **options):
        text, problems = catalogue_report.render()
        if options["out"]:
            Path(options["out"]).write_text(text, encoding="utf-8")
        self.stdout.write(text)
        if problems:
            raise CommandError(f"{len(problems)} catalogue problem(s)")
