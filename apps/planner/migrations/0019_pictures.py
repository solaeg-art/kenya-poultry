# TASK-051 (ADR-019 (5), ADR-020 (1)), additive only: the planner database's
# picture table and four new platform-database tables (holds, call leases,
# the loop's row, counts). Nothing existing is changed or removed; the router
# sends each model to its own database. The app role gets its rights on the
# picture table from the default rights of migration 0005. Reversible.

import apps.core.clock
import uuid
from django.db import migrations, models

ref = lambda: models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)  # noqa: E731
now = lambda: models.DateTimeField(default=apps.core.clock.now)  # noqa: E731
amount = lambda **kw: models.DecimalField(decimal_places=6, max_digits=18, **kw)  # noqa: E731


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0018_picture_pot"),
    ]

    operations = [
        migrations.CreateModel(
            name="Picture",
            fields=[
                ("id", ref()),
                ("plan_id", models.UUIDField(db_index=True)),
                ("number", models.PositiveSmallIntegerField()),
                ("lang", models.CharField(max_length=2)),
                ("state", models.CharField(
                    choices=[("wanted", "wanted"), ("running", "running"), ("made", "made"), ("failed", "failed")],
                    max_length=10)),
                ("reason", models.CharField(blank=True, default="", max_length=20)),
                ("attempt", models.PositiveIntegerField(default=1)),
                ("from_visit", models.BooleanField(default=False)),
                ("attempt_ref", models.UUIDField(null=True)),
                ("generation", models.PositiveIntegerField(null=True)),
                ("wanted_at", now()),
                ("started_at", models.DateTimeField(null=True)),
                ("ended_at", models.DateTimeField(null=True)),
                ("key_hash", models.CharField(blank=True, db_index=True, default="", max_length=64)),
                ("image_format", models.CharField(blank=True, default="", max_length=10)),
                ("size", models.PositiveIntegerField(default=0)),
                ("data", models.BinaryField(null=True)),
                ("model", models.CharField(blank=True, default="", max_length=100)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("plan_id", "number"), name="planner_picture_one_each")],
            },
        ),
        migrations.CreateModel(
            name="PictureHold",
            fields=[
                ("ref", ref()),
                ("set_aside_ref", models.UUIDField(null=True)),
                ("from_rest", models.BooleanField(default=False)),
                ("state", models.CharField(choices=[("open", "open"), ("closed", "closed")], default="open",
                                           max_length=8)),
                ("started", models.BooleanField(default=False)),
                ("kes", amount()),
                ("cost_kes", amount(null=True)),
                ("estimated", models.BooleanField(default=False)),
                ("created_at", now()),
                ("closed_at", models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name="PictureLease",
            fields=[
                ("hold_ref", models.UUIDField(editable=False, primary_key=True, serialize=False)),
                ("worker", models.UUIDField()),
                ("generation", models.PositiveIntegerField()),
                ("started_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
            ],
        ),
        migrations.CreateModel(
            name="PictureLoop",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True,
                                                        serialize=False)),
                ("generation", models.PositiveIntegerField(default=0)),
                ("beaten", models.PositiveIntegerField(default=0)),
                ("heartbeat_at", now()),
                ("lasting_until", models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name="PictureCount",
            fields=[
                ("ref", ref()),
                ("day", models.DateField()),
                ("outcome", models.CharField(max_length=20)),
                ("count", models.PositiveIntegerField(default=0)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("day", "outcome"), name="planner_picturecount_day")],
            },
        ),
    ]
