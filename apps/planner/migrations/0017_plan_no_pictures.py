# Hand-written (workers cannot run makemigrations). TASK-048 (ADR-021 (4)):
# the plan row's "no pictures" mark, set at a new step 1 when the picture
# gate says no key, not yet allowed or stopped. Additive: one yes/no column
# with a default, in the planner database (the router keeps it off the
# platform database). No existing migration is changed.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0016_picture_company"),
    ]

    operations = [
        migrations.AddField(
            model_name="plan",
            name="no_pictures",
            field=models.BooleanField(default=False),
        ),
    ]
