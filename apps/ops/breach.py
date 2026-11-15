"""Breach register workflow (NFR-008, Q-050, TASK-008 AC4).

A party's report is recorded with discovery route and times; komy revokes
the reporting helper's sessions; an ODPC notification is prepared from the
entry (komy sends it within 72 hours of awareness); and the list of farmers
likely harmed is produced for SMS.
"""
from django.db import transaction

from apps.core import audit, clock, policy
from apps.core.retention import three_years_from
from apps.farmers.models import Farmer, HelperChoice
from apps.ops.models import BreachRecord
from apps.parties import services as party_services
from apps.parties.models import Party
from apps.sms import outbox


@transaction.atomic
def record_report(actor, *, route, discovered_at, aware_at, summary, reported_by_party_id=None):
    policy.require_komy(actor, "breach.record")
    record = BreachRecord.objects.create(
        discovery_route=route, discovered_at=discovered_at, aware_at=aware_at, summary=summary,
        reported_by_party_id=reported_by_party_id, created_at=clock.now(), retain_until=three_years_from(),
    )
    audit.event(actor, "breach.recorded", record=record, route=route)
    return record


@transaction.atomic
def revoke_reporter_sessions(actor, breach_id):
    record = BreachRecord.objects.select_for_update().get(id=breach_id)
    party = Party.objects.get(id=record.reported_by_party_id)
    party_services.revoke_sessions(actor, party)
    record.sessions_revoked_at = clock.now()
    record.save(update_fields=["sessions_revoked_at"])
    return record


def affected_farmers(record):
    """Farmers likely harmed by a helper's lost phone: those who chose that
    helper (the only farmers a helper session can see, Q-052 c)."""
    with policy.system_scope("breach.affected"):
        ids = HelperChoice.objects.filter(helper_id=record.reported_by_party_id, ended_at__isnull=True).values_list(
            "farmer_id", flat=True)
        return list(Farmer.objects.filter(id__in=list(ids)).values_list("id", flat=True))


@transaction.atomic
def produce_farmer_list(actor, breach_id):
    policy.require_komy(actor, "breach.farmers")
    record = BreachRecord.objects.select_for_update().get(id=breach_id)
    record.farmers_told = [str(x) for x in affected_farmers(record)]
    record.farmers_list_produced_at = clock.now()
    record.save(update_fields=["farmers_told", "farmers_list_produced_at"])
    audit.event(actor, "breach.farmer_list", record=record, count=len(record.farmers_told))
    return record.farmers_told


@transaction.atomic
def prepare_odpc_notice(actor, breach_id):
    """Drafts the ODPC notification from the register entry. It names no
    farmer: counts, categories, times and measures only."""
    policy.require_komy(actor, "breach.odpc")
    record = BreachRecord.objects.select_for_update().get(id=breach_id)
    eat = clock.EAT
    if record.sessions_revoked_at:
        measures = (f"Measures: sessions of the reporting party revoked at "
                    f"{record.sessions_revoked_at.astimezone(eat):%Y-%m-%d %H:%M} EAT; affected farmers to be told by SMS.\n")
    else:
        measures = "Measures: session revocation pending.\n"
    text = (
        "Notification of a personal data breach to the Office of the Data Protection Commissioner\n"
        f"Controller: komy's Kenyan company (data controller for the Nakuru poultry group buying pilot)\n"
        f"Discovered: {record.discovered_at.astimezone(eat):%Y-%m-%d %H:%M} EAT via {record.discovery_route}\n"
        f"Controller aware: {record.aware_at.astimezone(eat):%Y-%m-%d %H:%M} EAT "
        f"(72-hour limit: {record.odpc_deadline.astimezone(eat):%Y-%m-%d %H:%M} EAT)\n"
        f"Nature: {record.summary}\n"
        "Data categories: farmer names, phone numbers, group and order details. No flock size or repayment data is "
        "visible to helpers.\n"
        f"Data subjects likely affected: {len(record.farmers_told) + record.farmers_told_deleted_count}\n"
        + measures
    )
    record.odpc_notice_text = text
    record.odpc_notice_prepared_at = clock.now()
    record.save(update_fields=["odpc_notice_text", "odpc_notice_prepared_at"])
    audit.event(actor, "breach.odpc_prepared", record=record)
    return text


@transaction.atomic
def tell_farmers(actor, breach_id):
    policy.require_komy(actor, "breach.tell")
    record = BreachRecord.objects.select_for_update().get(id=breach_id)
    with policy.system_scope("breach.tell"):
        for farmer in Farmer.objects.filter(id__in=record.farmers_told):
            outbox.queue_to_farmer(farmer, "breach.notice", {})
    record.farmers_told_at = clock.now()
    record.save(update_fields=["farmers_told_at"])
    audit.event(actor, "breach.farmers_told", record=record, count=len(record.farmers_told))


@transaction.atomic
def record_odpc_notified(actor, breach_id):
    policy.require_komy(actor, "breach.odpc_notified")
    record = BreachRecord.objects.select_for_update().get(id=breach_id)
    record.odpc_notified_at = clock.now()
    record.save(update_fields=["odpc_notified_at"])
    audit.event(actor, "breach.odpc_notified", record=record)
