from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("planner", "0021_address_turn_away_count")]

    operations = [
        migrations.CreateModel(
            name="ReportCount",
            fields=[
                ("month", models.DateField(primary_key=True, serialize=False)),
                ("wrong_plan", models.PositiveIntegerField(default=0)),
                ("harm", models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name="HarmPause",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("state", models.CharField(choices=[("open", "open"), ("resuming", "resuming")], max_length=10)),
                ("opened_at", models.DateTimeField()),
            ],
        ),
        migrations.CreateModel(
            name="HarmTurnAwayCount",
            fields=[
                ("day", models.DateField(primary_key=True, serialize=False)),
                ("turned_away", models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
