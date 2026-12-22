# Hand-written (workers cannot run makemigrations). TASK-048 (ADR-021 (2),
# (8)), additive only:
#   * the platform database's one picture-company row (a model, so the
#     router sends it to the platform database only);
#   * the planner database's one-row launch record, a plain table made by
#     SQL with no model (so the planner router sends it to the planner
#     database only, as migration 0005 does for its grants). It holds the
#     second copy of the launch time and the first real sending time. The
#     table is made by the schema owner, so the default rights set in
#     migration 0005 give the app role read, add, change and delete on it.
# Nothing existing is changed or removed.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0015_claude_day"),
    ]

    operations = [
        migrations.CreateModel(
            name="PictureCompany",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("launch_time", models.DateTimeField(null=True)),
                ("first_sending_time", models.DateTimeField(null=True)),
                ("near_alert_at", models.DateTimeField(null=True)),
                ("stopped_alert_at", models.DateTimeField(null=True)),
            ],
        ),
        migrations.RunSQL(
            sql="""
CREATE TABLE planner_picturelaunch (
    id smallint PRIMARY KEY CHECK (id = 1),
    launch_time timestamptz NULL,
    first_sending_time timestamptz NULL
);
""",
            reverse_sql="DROP TABLE planner_picturelaunch;",
        ),
    ]
