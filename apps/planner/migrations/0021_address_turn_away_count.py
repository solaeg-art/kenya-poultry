from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("planner", "0020_daily_limit_count")]

    operations = [
        migrations.CreateModel(
            name="AddressTurnAwayCount",
            fields=[
                ("day", models.DateField(primary_key=True, serialize=False)),
                ("turned_away", models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
