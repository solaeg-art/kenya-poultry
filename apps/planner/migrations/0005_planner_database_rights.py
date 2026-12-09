# Hand-written (workers cannot run makemigrations). Rights only, no model:
# the planner database was created by the planner command as the owner, and
# nobody gave the app role (nakuru_app, the group of the web and worker
# logins) any right on its tables, so every plan request failed and the
# 30-day deletion could not run (I-002 TASK-012).
#
# A migration without a model is sent by the planner router to the planner
# database only; on the platform database it is recorded and runs nothing.
# It runs as the schema owner, through `migrate --database planner`.
#
# The app role gets exactly what the platform database gives it on a table
# (read, add, change, delete) and nothing more: no TRUNCATE, REFERENCES or
# TRIGGER, no grant option, no PUBLIC grant. The planner's migration-record
# table (django_migrations) is deliberately left without any right for it:
# no planner code reads it. The retention role gets nothing: no planner code
# takes that role. Tables are named, not granted with "ALL TABLES", so no
# other table is ever covered by accident; the default rights cover the
# tables the owner adds later.

from django.db import migrations

GRANTS = """
GRANT SELECT, INSERT, UPDATE, DELETE ON planner_plan TO nakuru_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nakuru_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO nakuru_app;
"""

REVOKES = """
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE USAGE, SELECT ON SEQUENCES FROM nakuru_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM nakuru_app;
REVOKE SELECT, INSERT, UPDATE, DELETE ON planner_plan FROM nakuru_app;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('planner', '0004_outcome_counts_and_plan_times'),
    ]

    operations = [
        migrations.RunSQL(GRANTS, REVOKES),
    ]
