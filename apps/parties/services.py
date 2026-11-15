"""Groups, parties, checks and terms acceptance (TASK-001)."""
from django.db import transaction

from apps.core import audit, clock, policy
from apps.core.retention import three_years_from
from apps.farmers import phones
from apps.parties.models import Account, Group, Party, RoleAssignment, TermsAcceptance, TermsVersion


@transaction.atomic
def create_party(actor, *, kind, organisation, contact_name, phone, roles, is_lead_farmer=False):
    policy.require_komy(actor, "party.create")
    number = phones.normalise(phone)
    now = clock.now()
    party = Party.objects.create(
        kind=kind,
        organisation=organisation,
        contact_name=contact_name,
        phone=number,
        is_lead_farmer=is_lead_farmer,
        created_at=now,
        last_record_at=now,
        retain_until=three_years_from(now),
    )
    for role in roles:
        RoleAssignment.objects.create(party=party, role=role)
    Account.objects.create_account(number, party=party)
    phones.register_party_phone(party, number)
    audit.event(actor, "party.created", record=party, kind=kind, roles=list(roles))
    return party


@transaction.atomic
def record_check(actor, party, *, business_registration_ref=None, licensed_agrovet_ref=None):
    policy.require_komy(actor, "party.check")
    today = clock.today_eat()
    if business_registration_ref:
        party.business_registration_ref = business_registration_ref
        party.business_registration_checked_on = today
    if licensed_agrovet_ref:
        party.licensed_agrovet_ref = licensed_agrovet_ref
        party.licensed_agrovet_checked_on = today
    party.save()
    audit.event(actor, "party.check_recorded", record=party,
                business_registration=bool(business_registration_ref), licensed_agrovet=bool(licensed_agrovet_ref))


@transaction.atomic
def end_party(actor, party):
    policy.require_komy(actor, "party.end")
    party.ended_at = clock.now()
    party.save(update_fields=["ended_at"])
    revoke_sessions(actor, party)
    audit.event(actor, "party.ended", record=party)


@transaction.atomic
def revoke_sessions(actor, party):
    """Ends every session of the party at once (lost phone, NFR-008)."""
    policy.require_komy(actor, "party.revoke")
    Account.objects.filter(party=party).update(sessions_revoked_at=clock.now())
    audit.event(actor, "party.sessions_revoked", record=party)


@transaction.atomic
def create_group(actor, *, name, area, pickup_agrovet):
    policy.require_komy(actor, "group.create")
    if not RoleAssignment.objects.filter(party=pickup_agrovet, role="pickup", active=True).exists():
        raise ValueError("the pickup point must be an agrovet holding the pickup role")
    group = Group.objects.create(name=name, area=area, pickup_agrovet=pickup_agrovet)
    audit.event(actor, "group.created", record=group)
    return group


@transaction.atomic
def publish_terms(actor, *, role, version, text, duties):
    """A new terms version becomes current; every party must accept it
    again before acting (TASK-001 AC6)."""
    policy.require_komy(actor, "terms.publish")
    TermsVersion.objects.filter(role=role, current=True).update(current=False)
    terms = TermsVersion.objects.create(role=role, version=version, text=text, duties=list(duties), current=True)
    audit.event(actor, "terms.published", record=terms)
    return terms


@transaction.atomic
def accept_terms(actor):
    """The party in this session accepts the current terms for its role,
    recorded with version, duties list and date (Q-057)."""
    if actor is None or actor.role not in policy.PARTY_ROLES:
        policy.refuse(actor, "terms.accept", reason="not a party session")
    party = Party.objects.get(id=actor.party_id)
    terms = TermsVersion.objects.get(role=actor.role, current=True)
    acceptance, created = TermsAcceptance.objects.get_or_create(
        party=party,
        terms_version=terms,
        defaults={"duties": terms.duties, "accepted_at": clock.now(), "retain_until": three_years_from()},
    )
    if created:
        audit.event(actor, "terms.accepted", record=acceptance, terms_version=terms.version)
    return acceptance
