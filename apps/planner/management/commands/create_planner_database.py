"""Create the planner database on a copy (ADR-002, Q-063; the owner's
answer to Q3 added this command to the task).

Test copies and the build run the planner database as a second database
in the existing database server, created once by this command run as the
existing schema owner, with the same roles as the other aliases. The
build needs no command: pytest creates its own test databases. Usage:

    NAKURU_PROCESS=owner python manage.py create_planner_database
"""
import os
import sys

import psycopg
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the planner database on this copy, as the existing schema owner (ADR-002, Q-063)."

    def handle(self, *args, **options):
        database = settings.DATABASES["planner"]
        name = database["NAME"]
        user = os.environ.get("NAKURU_DB_OWNER_USER")
        password = os.environ.get("NAKURU_DB_OWNER_PASSWORD")
        if not user or not password:
            sys.exit("NAKURU_DB_OWNER_USER and NAKURU_DB_OWNER_PASSWORD are required: "
                     "the command runs as the existing schema owner (Q-063).")
        with psycopg.connect(
            host=database["HOST"], port=database["PORT"], dbname="postgres",
            user=user, password=password, autocommit=True,
        ) as connection:
            exists = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
            ).fetchone()
            if exists:
                self.stdout.write(f"planner database {name} already exists")
                return
            connection.execute(f'CREATE DATABASE "{name}"')
            self.stdout.write(f"created planner database {name}")
