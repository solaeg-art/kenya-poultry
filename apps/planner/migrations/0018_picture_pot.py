# TASK-049 (ADR-019): the picture pot's platform-database tables (month,
# set-asides, budget passes, days, recorded settings). Additive only: five new
# tables, nothing existing changed or removed; the router keeps them off the
# planner database. Reversible.

import apps.core.clock
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0017_plan_no_pictures"),
    ]

    operations = [
        migrations.CreateModel(
            name="PictureDay",
            fields=[
                ("day", models.DateField(primary_key=True, serialize=False)),
                ("paused", models.BooleanField(default=False)),
                ("late_pictures", models.PositiveIntegerField(default=0)),
                ("late_no_room", models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name="PictureEntry",
            fields=[
                (
                    "ref",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "kind",
                    models.CharField(
                        choices=[("set_aside", "set aside")],
                        max_length=12,
                    ),
                ),
                (
                    "state",
                    models.CharField(
                        choices=[("open", "open"), ("released", "released")],
                        default="open",
                        max_length=12,
                    ),
                ),
                ("kes", models.DecimalField(decimal_places=6, max_digits=18)),
                ("release_at", models.DateTimeField(null=True)),
                ("shown_at", models.DateTimeField(null=True)),
                ("created_at", models.DateTimeField(default=apps.core.clock.now)),
                ("closed_at", models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name="PictureMonth",
            fields=[
                ("month", models.DateField(primary_key=True, serialize=False)),
                ("budget_kes", models.DecimalField(decimal_places=6, max_digits=18)),
                (
                    "recorded_kes",
                    models.DecimalField(decimal_places=6, default=0, max_digits=18),
                ),
            ],
        ),
        migrations.CreateModel(
            name="PicturePass",
            fields=[
                (
                    "ref",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("month", models.DateField()),
                ("kes", models.DecimalField(decimal_places=6, max_digits=18)),
                ("at", models.DateTimeField(default=apps.core.clock.now)),
            ],
        ),
        migrations.CreateModel(
            name="PictureSettings",
            fields=[
                (
                    "id",
                    models.PositiveSmallIntegerField(
                        default=1, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("fingerprint", models.CharField(max_length=64)),
                ("recorded_at", models.DateTimeField(default=apps.core.clock.now)),
            ],
        ),
    ]
