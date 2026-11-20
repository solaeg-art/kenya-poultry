from django.db import migrations, models


class Migration(migrations.Migration):
    """Queue order for the outbox: messages queued at the same instant are
    sent in the order they were queued (expand only; additive)."""

    dependencies = [("sms", "0002_outboxmessage_code_owner_id_and_more")]

    operations = [
        migrations.RunSQL("CREATE SEQUENCE IF NOT EXISTS sms_outbox_seq;", "DROP SEQUENCE IF EXISTS sms_outbox_seq;"),
        migrations.AddField(
            model_name="outboxmessage",
            name="seq",
            field=models.BigIntegerField(
                db_default=models.Func(models.Value("sms_outbox_seq"), function="nextval"), editable=False),
        ),
    ]
