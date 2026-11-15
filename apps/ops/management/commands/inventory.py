"""Generate the component inventory from a deployment configuration
(TASK-008 AC1). Exits non-zero when a personal-data component is outside
Kenya. komy keeps the production configuration outside the repository."""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.ops import inventory


class Command(BaseCommand):
    help = "Render the component inventory and check Kenya residency."

    def add_arguments(self, parser):
        parser.add_argument("--config", required=True)
        parser.add_argument("--out", default="")

    def handle(self, *args, **options):
        text, problems = inventory.render_markdown(inventory.load(options["config"]))
        if options["out"]:
            Path(options["out"]).write_text(text, encoding="utf-8")
        self.stdout.write(text)
        if problems:
            raise CommandError(f"{len(problems)} residency or completeness problem(s)")
