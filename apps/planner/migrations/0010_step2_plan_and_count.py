# TASK-027 (I-002 SLICE-010): additive. The plan's state list gains
# "confirming" and "step2" (a state-only change: no column is added or
# changed, and the stored values of existing plans are unchanged, so they
# read as step 1); the step 2 count (platform database) holds a day and a
# number and nothing about any farmer. The router sends each operation to
# its own database; 0001 to 0009 are untouched.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('planner', '0009_drop_limits_models'),
    ]

    operations = [
        migrations.CreateModel(
            name='Step2Count',
            fields=[
                ('day', models.DateField(primary_key=True, serialize=False)),
                ('count', models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.AlterField(
            model_name='plan',
            name='state',
            field=models.CharField(choices=[('writing', 'writing'), ('preliminary', 'preliminary'), ('confirming', 'confirming'), ('step2', 'step2')], max_length=20),
        ),
    ]
