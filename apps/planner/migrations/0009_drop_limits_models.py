"""TASK-023 (ADR-016 (5), ADR-018): the two retired limits models are
dropped from the platform database: the daily counts of the limits list
check (LimitsCount) and the check's status record (LimitsCheckStatus).
Nothing kept reads either. Forward only: a dropped table is not restored,
so a platform backup comes before this runs on any hosted copy. The
planner router keeps both names in its platform list so this migration
runs on the platform database, where 0006 created them."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0008_table_error_count"),
    ]

    operations = [
        migrations.DeleteModel(name="LimitsCheckStatus"),
        migrations.DeleteModel(name="LimitsCount"),
    ]
