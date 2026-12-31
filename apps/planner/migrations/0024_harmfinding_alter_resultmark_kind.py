"""TASK-064: komy's findings (a new platform table) and the "withdrawn" mark
(a new value of an existing column). Additive: nothing is dropped, renamed or
narrowed."""
import apps.core.clock
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0023_result_mark"),
    ]

    operations = [
        migrations.CreateModel(
            name="HarmFinding",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("at", models.DateTimeField(default=apps.core.clock.now)),
                ("versions", models.JSONField(default=list)),
            ],
        ),
        migrations.AlterField(
            model_name="resultmark",
            name="kind",
            field=models.CharField(
                choices=[
                    ("pending", "not settled yet"),
                    ("held", "held until resume"),
                    ("held_step2", "step 2 held"),
                    ("kept_in_pause", "kept during a pause"),
                    ("withdrawn", "Confirm withdrawn by a finding"),
                ],
                max_length=16,
            ),
        ),
    ]
