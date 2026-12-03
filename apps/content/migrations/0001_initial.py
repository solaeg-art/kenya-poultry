# Hand-written in the style of apps/academy/migrations/0001_academy_content.py
# (workers cannot run makemigrations; a test runs the autodetector with
# --check --dry-run so any mismatch between this migration and the models
# fails the suite). Additive only: one new table, no dependency on or change
# to any existing table.

import apps.core.clock
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='WrittenItem',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('kind', models.CharField(default='written', max_length=10)),
                ('placement', models.CharField(choices=[('blog', 'Blog article'), ('academy', 'Academy lesson')], max_length=10)),
                ('title_en', models.CharField(max_length=200)),
                ('title_sw', models.CharField(max_length=200)),
                ('text_en', models.TextField(blank=True, default='')),
                ('text_sw', models.TextField(blank=True, default='')),
                ('fingerprint', models.CharField(max_length=64)),
                ('author_account_id', models.CharField(max_length=40)),
                ('created_at', models.DateTimeField(default=apps.core.clock.now)),
                ('updated_at', models.DateTimeField(default=apps.core.clock.now)),
            ],
        ),
    ]
