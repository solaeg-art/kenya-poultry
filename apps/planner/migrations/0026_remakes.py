"""TASK-066: the remakes. Additive only: two picture columns (planner
database: the house details sent and the remake rule mark), the remake part of
a picture hold and the day's remake count (platform database). Nothing is
dropped, renamed or narrowed."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("planner", "0025_resume_run")]

    operations = [
        migrations.AddField(
            model_name="picture",
            name="details",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="picture",
            name="remake",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="picturehold",
            name="rest_kes",
            field=models.DecimalField(decimal_places=6, max_digits=18, null=True),
        ),
        migrations.CreateModel(
            name="RemakeCount",
            fields=[
                ("day", models.DateField(primary_key=True, serialize=False)),
                ("count", models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
