"""TASK-065: the resume's progress record (a new platform table). Additive:
nothing is dropped, renamed or narrowed."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("planner", "0024_harmfinding_alter_resultmark_kind")]

    operations = [
        migrations.CreateModel(
            name="ResumeRun",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("versions", models.JSONField(default=list)),
                ("admitted_at", models.DateTimeField()),
                ("ended_at", models.DateTimeField(null=True)),
            ],
        ),
    ]
