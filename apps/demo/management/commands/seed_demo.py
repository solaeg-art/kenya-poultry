"""Create (or with --reset, recreate) the local demo databases and fill them
with the synthetic demo world. Local demo settings only; run as the schema
owner:

    set NAKURU_PROCESS=owner
    python manage.py seed_demo --reset --settings=config.settings.demo
"""
import os

import psycopg
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from apps.demo import phone, seed


class Command(BaseCommand):
    help = "Create and fill the local demo databases with synthetic data."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="drop the demo databases first")

    def handle(self, *args, **options):
        if not getattr(settings, "DEMO", False):
            raise CommandError("seed_demo runs only with --settings=config.settings.demo")
        db = settings.DATABASES["default"]
        names = [db["NAME"], settings.LEDGER["PRIMARY_DB"], settings.LEDGER["COPY_DB"]]
        if not all(name.startswith("nakuru_demo") for name in names):
            raise CommandError("refusing: the demo databases must be named nakuru_demo*")
        if os.environ.get("NAKURU_PROCESS") != "owner":
            raise CommandError("run as the schema owner: set NAKURU_PROCESS=owner")

        connections.close_all()
        ledger = settings.LEDGER
        self._ensure(db["HOST"], db["PORT"], db["USER"], db["PASSWORD"], [names[0]], options["reset"])
        self._ensure(ledger["HOST"], ledger["PORT"], ledger["OWNER_USER"], ledger["OWNER_PASSWORD"], names[1:],
                     options["reset"])

        for path in (phone.inbox_path(), phone.labels_path()):
            if path.exists():
                path.unlink()
        call_command("migrate", verbosity=0)
        call_command("ledger_install")
        try:
            labels = seed.populate(on_reply=phone.record_reply)
            labels.update(seed.populate_chicks())
        except seed.AlreadySeeded as exc:
            raise CommandError(str(exc)) from exc
        phone.save_labels(labels)
        self.stdout.write(f"demo seeded: {len(labels)} synthetic phones; open http://127.0.0.1:8000/demo/phones/")

    def _ensure(self, host, port, user, password, names, reset):
        with psycopg.connect(host=host, port=port, dbname="postgres", user=user, password=password,
                             autocommit=True) as conn:
            for name in names:
                exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
                if exists and reset:
                    conn.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
                    exists = None
                if not exists:
                    conn.execute(f'CREATE DATABASE "{name}"')
