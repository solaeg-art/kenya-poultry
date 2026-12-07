# Hand-written (workers cannot run makemigrations). Additive only: the two
# platform-database tables of TASK-007 (the daily outcome counts and the
# plan-time histogram). They hold nothing about any farmer or plan. The
# router keeps this migration off the planner database.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('planner', '0003_plan_outputs'),
    ]

    operations = [
        migrations.CreateModel(
            name='OutcomeCount',
            fields=[
                ('day', models.DateField(primary_key=True, serialize=False)),
                ('requested', models.PositiveIntegerField(default=0)),
                ('withheld', models.PositiveIntegerField(default=0)),
                ('not_made', models.PositiveIntegerField(default=0)),
                ('turned_away', models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name='PlanTimeBucket',
            fields=[
                ('second', models.PositiveIntegerField(primary_key=True, serialize=False)),
                ('count', models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
