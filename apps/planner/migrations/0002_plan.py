# Hand-written (workers cannot run makemigrations). The planner
# database's first table: the plan row (ADR-002), identified only by the
# SHA-256 hash of the form token, unique. No identity column: the id is a
# random UUID. TASK-006 extends this shape. The router keeps this
# migration off the platform database.

import apps.core.clock
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('planner', '0001_arrangement_and_counts'),
    ]

    operations = [
        migrations.CreateModel(
            name='Plan',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('token_hash', models.CharField(max_length=64, unique=True)),
                ('state', models.CharField(choices=[('writing', 'writing'), ('preliminary', 'preliminary')], max_length=20)),
                ('inputs', models.JSONField(default=dict)),
                ('created_at', models.DateTimeField(default=apps.core.clock.now)),
                ('updated_at', models.DateTimeField(default=apps.core.clock.now)),
                ('last_visit', models.DateTimeField(default=apps.core.clock.now)),
            ],
        ),
    ]
