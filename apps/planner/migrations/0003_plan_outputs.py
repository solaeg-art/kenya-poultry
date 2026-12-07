# Hand-written (the plan model sits in the planner module's private
# registry, so makemigrations never sees it: T-016 review pass 2,
# finding 1). The plan row gains the columns TASK-006's Migration line
# names: the rule outputs, the result text, the version and fingerprint
# of every table used, and the running attempt with its start. Additive
# only, on the planner database (the router keeps it off the platform
# database); no edit of 0001 or 0002. No identity column is added.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('planner', '0002_plan'),
    ]

    operations = [
        migrations.AddField(
            model_name='plan',
            name='outputs',
            field=models.JSONField(default=dict),
        ),
        migrations.AddField(
            model_name='plan',
            name='result',
            field=models.TextField(default=''),
        ),
        migrations.AddField(
            model_name='plan',
            name='tables_used',
            field=models.JSONField(default=list),
        ),
        migrations.AddField(
            model_name='plan',
            name='attempt',
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.AddField(
            model_name='plan',
            name='attempt_started_at',
            field=models.DateTimeField(null=True),
        ),
    ]
