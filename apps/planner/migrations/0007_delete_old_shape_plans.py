"""TASK-019 (T-038): plans in the old answer shape are deleted before the
new answer shape is stored (ADR-018). The plan row's columns are unchanged:
the new answer shape and the step 1 outputs with the version and
fingerprint of every table used are kept in the same JSON columns, so this
migration changes data only. Forward only: a deleted plan is not restored."""
from django.db import migrations


def delete_old_shape_plans(apps, schema_editor):
    plan = apps.get_model("planner", "Plan")
    plan.objects.using(schema_editor.connection.alias).all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0006_limits_check_and_counts"),
    ]

    operations = [
        migrations.RunPython(delete_old_shape_plans, migrations.RunPython.noop),
    ]
