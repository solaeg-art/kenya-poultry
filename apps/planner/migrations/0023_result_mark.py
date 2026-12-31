import uuid

from django.db import migrations, models

import apps.core.clock


class Migration(migrations.Migration):

    dependencies = [("planner", "0022_harm_reports")]

    operations = [
        migrations.CreateModel(
            name="ResultMark",
            fields=[
                ("ref", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("entry_ref", models.UUIDField(db_index=True)),
                ("kind", models.CharField(choices=[("pending", "not settled yet"), ("held", "held until resume"), ("held_step2", "step 2 held"), ("kept_in_pause", "kept during a pause")], max_length=16)),
                ("at", models.DateTimeField(default=apps.core.clock.now)),
            ],
            options={
                "constraints": [models.UniqueConstraint(fields=("entry_ref", "kind"), name="planner_resultmark_one_each")],
            },
        ),
    ]
