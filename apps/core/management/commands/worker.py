"""The worker process: runs the SMS outbox and every scheduled job
(ADR-001: one image, a web process and a worker process)."""
import time

from django.core.management.base import BaseCommand

from apps.core import jobs


class Command(BaseCommand):
    help = "Run the outbox and scheduled jobs. Use --once for a single pass."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--sleep", type=int, default=20)

    def handle(self, *args, **options):
        while True:
            results = jobs.run_due()
            if results:
                self.stdout.write(", ".join(f"{k}={'ok' if v else 'FAILED'}" for k, v in results.items()))
            if options["once"]:
                return
            time.sleep(options["sleep"])
