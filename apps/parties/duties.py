"""Named duties that rules depend on (Q-057, Q-058; SLICE-002 TASK-001).

Terms versions carry a free-text duties list. A duty that a rule checks is
one of the exact strings below: komy includes it, word for word, in the
duties list when publishing a terms version for that role, and a party
carries the duty when its acceptance of its role's current terms
version lists it. Publishing new terms makes every party of that role
accept again before acting (TASK-001 AC6 of SLICE-001), so nothing here
changes terms on its own.
"""

# The supplier of a live day-old chick order (Q-058, Q-063).
CHICK_TAKE_BACK = (
    "Day-old chicks: take back care of chicks still not collected at 21:00 East Africa Time on delivery day, "
    "and confirm each take-back on the platform. Any cost is settled with the farmer, not on the platform."
)

# The pickup agrovet of a group that receives day-old chicks (Q-058, Q-063).
CHICK_HOLDING = (
    "Day-old chicks: hold uncollected chicks safely to the end of delivery day, and submit the end-of-day "
    "collection report by 18:00 East Africa Time so komy and the supplier are told."
)

CHICK_DUTIES = {"supplier": CHICK_TAKE_BACK, "pickup": CHICK_HOLDING}


def current_accepted_duties(party, role):
    """Duties the party accepted with its role's current terms version;
    empty when it has not accepted the current version."""
    from apps.parties.models import TermsAcceptance

    acceptance = (TermsAcceptance.objects.filter(party=party, terms_version__role=role, terms_version__current=True)
                  .first())
    return list(acceptance.duties) if acceptance else []


def carries(party, role, duty):
    return duty in current_accepted_duties(party, role)


def missing_chick_duties(supplier, pickup_agrovet):
    """The reasons a chick order cannot open, one per missing duty."""
    missing = []
    if not carries(supplier, "supplier", CHICK_TAKE_BACK):
        missing.append("the supplier has not accepted current terms that carry the chick take-back duty")
    if not carries(pickup_agrovet, "pickup", CHICK_HOLDING):
        missing.append("the group's pickup agrovet has not accepted current terms that carry the chick holding duty")
    return missing
