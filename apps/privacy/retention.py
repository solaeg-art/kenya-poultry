"""Nightly retention run (TASK-006 AC2, FR-010, NFR-002, ADR-007).

- every record past its retain-until date is deleted, ledger entry first,
  with counts-only logging;
- contact data 6 months after a farmer leaves (apps.farmers.membership);
- outbound SMS bodies older than 30 days reduced to the template id;
  outbox rows purged 30 days after sending; masked unparseable inbound text
  cleared after 7 days;
- party personal data per Q-067: kept while the party takes part and 3
  years after its last record, then reduced to a tombstone;
- event and access log entries past 3 years deleted under the retention
  role, the only path that changes log entries (ADR-004);
- after the run, any record still past its date alerts komy.
"""
import datetime as dt

from django.apps import apps as django_apps
from django.db import transaction

from apps.core import alerts, audit, clock, policy
from apps.core.models import AccessLog, EventLog
from apps.farmers import membership
from apps.ledger import writeahead
from apps.sms.models import OutboxMessage, SmsMessage

BODY_DAYS = 30
OUTBOX_DAYS = 30
BATCH = 500


def retained_models():
    """Every model with a retain-until date, except the logs and parties,
    which have their own steps."""
    skip = {EventLog, AccessLog}
    out = []
    for model in django_apps.get_models():
        if model in skip or model._meta.label_lower == "parties.party":
            continue
        if any(f.name == "retain_until" for f in model._meta.get_fields()):
            out.append(model)
    return out


def _past(model, today):
    return model._base_manager.filter(retain_until__lt=today)


def purge_past_retention(today=None):
    today = today or clock.today_eat()
    counts = {}
    with policy.system_scope("job.retention"):
        for model in retained_models():
            while True:
                ids = list(_past(model, today).values_list("pk", flat=True)[:BATCH])
                if not ids:
                    break
                with transaction.atomic():
                    writeahead.entry("purge", ids, {"model": model._meta.label_lower, "reason": "retention"})
                    model._base_manager.filter(pk__in=ids).delete()
                counts[model._meta.label_lower] = counts.get(model._meta.label_lower, 0) + len(ids)
        from django.db import connections

        for model, alias in ((EventLog, "default"), (AccessLog, "audit")):
            with transaction.atomic(using=alias):
                with connections[alias].cursor() as cursor:
                    cursor.execute("SET LOCAL ROLE nakuru_retention")
                n = model.objects.using(alias).filter(retain_until__lt=today).delete()[0]
                if n:
                    counts[model._meta.label_lower] = n
    return counts


def reduce_bodies(now=None):
    now = now or clock.now()
    with policy.system_scope("job.retention_bodies"):
        reduced = SmsMessage.objects.filter(direction=SmsMessage.OUT, at__lt=now - dt.timedelta(days=BODY_DAYS)).exclude(body="").update(body="")
        purged = OutboxMessage.objects.filter(
            status__in=[OutboxMessage.SENT, OutboxMessage.FAILED], created_at__lt=now - dt.timedelta(days=OUTBOX_DAYS)
        ).delete()[0]
        masked = SmsMessage.objects.filter(masked_text_expires_at__lte=now).exclude(masked_text="").update(masked_text="")
    return {"bodies_reduced": reduced, "outbox_purged": purged, "masked_cleared": masked}


def tombstone_parties(today=None):
    """Q-067: a party past 3 years after its last record keeps only a
    tombstone (actor id via its account, organisation and role)."""
    from apps.farmers.models import Phone
    from apps.parties.models import Account, Party

    today = today or clock.today_eat()
    done = 0
    for party in Party.objects.filter(retain_until__lt=today, tombstoned_at__isnull=True):
        with transaction.atomic(), policy.system_scope("job.party_retention"):
            phone_ids = list(Phone.objects.filter(party=party).values_list("id", flat=True))
            writeahead.entry("delete", [party.id, *phone_ids], {"reason": "party_retention"})
            Phone.objects.filter(party=party).delete()
            party.contact_name = ""
            party.phone = ""
            party.tombstoned_at = clock.now()
            party.save(update_fields=["contact_name", "phone", "tombstoned_at"])
            Account.objects.filter(party=party).update(is_active=False, phone=f"t-{party.id.hex[:18]}")
            done += 1
    return done


def nightly(now=None):
    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    result = {
        "contact_deleted": membership.delete_contact_data(now),
        "pending_rejoins_lapsed": membership.lapse_pending_rejoins(now),
        "purged": purge_past_retention(today),
        "parties_tombstoned": tombstone_parties(today),
        **reduce_bodies(now),
    }
    audit.event(None, "job.retention_nightly", **{k: v for k, v in result.items() if k != "purged"},
                purged_total=sum(result["purged"].values()))
    remaining = records_past_retention(today)
    if remaining:
        alerts.send("retention_overdue", f"{remaining} records past retain-until after the nightly run.")
    return result


def records_past_retention(today=None):
    today = today or clock.today_eat()
    total = 0
    with policy.system_scope("retention.check"):
        for model in retained_models() + [EventLog, AccessLog]:
            total += model._base_manager.filter(retain_until__lt=today).count()
    return total
