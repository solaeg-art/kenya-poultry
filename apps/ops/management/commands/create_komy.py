"""Create komy's back-office account with an authenticator device (TB2).

Prints the otpauth URI once so komy can add it to an authenticator app.
The secret is never written to the repository or a log.
"""
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.farmers import phones
from apps.parties.models import Account


class Command(BaseCommand):
    help = "Create komy's account and authenticator device."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True)

    def handle(self, *args, **options):
        number = phones.normalise(options["phone"])
        if Account.objects.filter(is_komy=True).exists():
            raise CommandError("a komy account already exists; use the back-office recovery runbook instead")
        account = Account.objects.create_account(number, is_komy=True)
        device = TOTPDevice.objects.create(user=account, name="komy authenticator", confirmed=True)
        self.stdout.write("Add this to your authenticator app now; it is shown only once:")
        self.stdout.write(device.config_url)
