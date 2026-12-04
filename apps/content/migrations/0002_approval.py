# Hand-written in the style of 0001_initial.py (workers cannot run
# makemigrations; the existing test runs the autodetector with
# --check --dry-run so any mismatch between this migration and the models
# fails the suite). Additive only: two new tables for packet TASK-003's
# approval records and withdrawals; no change to any existing table, so
# WrittenItem keeps exactly the fields T-002 gave it (its tests require
# that) and withdrawal is a record of its own.

import apps.core.clock
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('content', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='ItemApproval',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('rule_confirmed', models.BooleanField(default=False)),
                ('no_building_measurements', models.BooleanField(default=False)),
                ('no_group_buying_supplier', models.BooleanField(default=False)),
                ('people_agreed', models.BooleanField(default=False)),
                ('fingerprint', models.CharField(max_length=64)),
                ('approved_at', models.DateTimeField(default=apps.core.clock.now)),
                ('approved_by_account_id', models.CharField(max_length=40)),
                ('cleared', models.BooleanField(default=False)),
                ('item', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                           related_name='+', to='content.writtenitem')),
            ],
        ),
        migrations.CreateModel(
            name='ItemWithdrawal',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('withdrawn_at', models.DateTimeField(default=apps.core.clock.now)),
                ('withdrawn_by_account_id', models.CharField(max_length=40)),
                ('item', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                              related_name='+', to='content.writtenitem')),
            ],
        ),
    ]
