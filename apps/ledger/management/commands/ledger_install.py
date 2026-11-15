"""Install the staging ledger stand-in schema in both stores (owner
credential). Production stores are chosen through SPIKE-008 (LP-1)."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.ledger import standin


class Command(BaseCommand):
    help = "Install the ledger stand-in schema in the primary and copy stores."

    def handle(self, *args, **options):
        if "standin" not in settings.LEDGER_ADAPTER:
            raise CommandError("this installs the staging stand-in only")
        standin.install("primary")
        standin.install("copy")
        self.stdout.write("ledger stand-in installed in both stores")
