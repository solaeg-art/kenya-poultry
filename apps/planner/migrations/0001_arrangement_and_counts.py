# Hand-written (workers cannot run makemigrations). Additive only: the two
# platform-database tables of the planner (ADR-002): the arrangement record
# (ADR-008) and the daily invalid-input count (FR-009, shared with
# TASK-009). The router keeps this migration off the planner database, and
# the plan row's migration (0002) off the platform database.

import apps.core.clock
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Arrangement',
            fields=[
                ('id', models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ('value', models.CharField(choices=[('standard_30_day', 'standard 30-day keeping'), ('zero_retention', 'zero data retention')], max_length=20)),
            ],
        ),
        migrations.CreateModel(
            name='InvalidInputCount',
            fields=[
                ('day', models.DateField(primary_key=True, serialize=False)),
                ('count', models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
