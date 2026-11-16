"""The single access-policy module (ADR-004).

Every read or change of farmer data goes through here. It takes the acting
user and the one role chosen for the session and returns scoped querysets,
field-limited views, or refuses. Refusals are written to the access log and
surfaced to the data-owner (NFR-008).

Scopes (Q-052, Q-046, 05 Classification, purpose and access):
- helper: farmers who chose them: name, phone, group and order details;
  never flock size or repayment data.
- supplier: farmer name, phone and quantities on its own orders only.
- pickup agrovet: farmer name, phone, quantities and collection status on
  orders it delivers only.
- no combined view across one agrovet's roles: a session holds one role.
- komy: as controller, reads every record in the back office; nothing is
  hidden from komy (financing reads would be access-logged; none exist).
- nobody acts before accepting the current terms for the role (Q-057).
"""
import contextlib
import datetime as dt
from dataclasses import dataclass

from apps.core import alerts, audit, clock
from apps.core.guard import _scope

ROLE_KOMY = "komy"
ROLE_HELPER = "helper"
ROLE_SUPPLIER = "supplier"
ROLE_PICKUP = "pickup"
PARTY_ROLES = (ROLE_HELPER, ROLE_SUPPLIER, ROLE_PICKUP)

BURST_LIMIT = 5  # more than 5 refusals from one user in an hour alerts at once


@dataclass(frozen=True)
class Actor:
    account_id: str
    role: str
    party_id: str | None = None

    @property
    def is_komy(self):
        return self.role == ROLE_KOMY


class Refused(Exception):
    """An out-of-scope read or change, or an action before accepted terms."""

    def __init__(self, reason, *, status=403):
        super().__init__(reason)
        self.reason = reason
        self.status = status


@contextlib.contextmanager
def system_scope(purpose):
    """Enter policy scope for a named system purpose: a scheduled job, a
    service step acting on an already-authorised request, or SMS handling.
    Only code paths that have already passed the policy checks below, or
    that act for the system (jobs, inbound SMS from the registered number),
    enter it."""
    token = _scope.set(purpose)
    try:
        yield
    finally:
        _scope.reset(token)


def _scoped(qs):
    return qs.mark_scoped()


# ---------------------------------------------------------------- refusals


def refuse(actor, action, *, subject="", record_type="", record_id="", reason="out of scope"):
    """Log a refused attempt, raise the burst alert if needed, and raise."""
    audit.access(actor, action, "refused", subject=subject, record_type=record_type, record_id=record_id)
    if actor is not None and actor.account_id:
        _check_burst(actor)
    raise Refused(reason)


def _check_burst(actor):
    from apps.core.models import AccessLog

    since = clock.now() - dt.timedelta(hours=1)
    count = AccessLog.objects.filter(actor_id=actor.account_id, outcome="refused", at__gte=since).count()
    if count > BURST_LIMIT:
        alerts.send(
            "refused_access_burst",
            f"{count} refused attempts in the last hour by actor {actor.account_id} ({actor.role}).",
            dedupe_key=f"burst:{actor.account_id}",
            dedupe_hours=1,
        )


# ------------------------------------------------------------------- terms


def has_current_terms(party, role):
    from apps.parties.models import TermsAcceptance, TermsVersion

    current = TermsVersion.objects.filter(role=role, current=True).first()
    if current is None:
        return False
    return TermsAcceptance.objects.filter(party=party, terms_version=current).exists()


def require_active_party(actor, action):
    """The party must exist, not be ended or suspended where the action
    needs it, and must have accepted the current terms for the session's
    role (Q-057)."""
    from apps.parties.models import Party

    if actor is None or actor.role not in PARTY_ROLES or not actor.party_id:
        refuse(actor, action, reason="not a party session")
    party = Party.objects.get(id=actor.party_id)
    if party.ended_at is not None:
        refuse(actor, action, reason="party has ended")
    if not has_current_terms(party, actor.role):
        refuse(actor, action, reason="current terms not accepted")
    return party


def require_komy(actor, action):
    if actor is None or not actor.is_komy:
        refuse(actor, action, reason="komy only")


# ----------------------------------------------------------------- farmers


def _helper_farmer_ids(party_id):
    from apps.farmers.models import HelperChoice

    with system_scope("policy.helper_scope"):
        return list(
            HelperChoice.objects.filter(helper_id=party_id, ended_at__isnull=True).values_list("farmer_id", flat=True)
        )


def farmers(actor):
    """Farmers this actor may see as people (cards)."""
    from apps.farmers.models import Farmer

    qs = Farmer.objects.all()
    if actor.is_komy:
        return _scoped(qs)
    if actor.role == ROLE_HELPER:
        return _scoped(qs.filter(id__in=_helper_farmer_ids(actor.party_id)))
    if actor.role == ROLE_SUPPLIER:
        return _scoped(qs.filter(order_lines__order__supplier_id=actor.party_id).distinct())
    if actor.role == ROLE_PICKUP:
        return _scoped(qs.filter(order_lines__order__group__pickup_agrovet_id=actor.party_id).distinct())
    return _scoped(qs.none())


# Fields each role may see on a farmer (Q-052). Flock size never leaves komy.
FARMER_FIELDS = {
    ROLE_KOMY: ["id", "name", "phone", "county", "location", "segment", "flock_size", "language", "group", "status"],
    ROLE_HELPER: ["id", "name", "phone", "group", "language", "status"],
    ROLE_SUPPLIER: ["id", "name", "phone"],
    ROLE_PICKUP: ["id", "name", "phone"],
}


def farmer_card(actor, farmer_id, action="farmer.view"):
    """A dict of the fields this role may see for one farmer, or refusal."""
    farmer = farmers(actor).filter(id=farmer_id).select_related("group").first()
    if farmer is None:
        refuse(actor, action, subject=farmer_id, record_type="farmers.farmer", record_id=farmer_id)
    return _card(actor, farmer)


def _card(actor, farmer):
    from apps.farmers.models import Phone

    card = {}
    for field in FARMER_FIELDS[actor.role]:
        if field == "phone":
            with system_scope("policy.card"):
                phone = Phone.objects.filter(farmer_id=farmer.id).first()
            card["phone"] = phone.number if phone else ""
        elif field == "group":
            card["group"] = farmer.group.name if farmer.group_id else ""
        else:
            card[field] = getattr(farmer, field)
    return card


def farmer_cards(actor):
    return [_card(actor, f) for f in farmers(actor).select_related("group").order_by("name")]


def can_act_for(actor, farmer_id):
    """A helper may act only for farmers who chose them, and only after
    accepting the current helper terms. An agrovet acts for farmers only in
    a helper-role session (Q-077 (1))."""
    if actor.is_komy:
        return True
    if actor.role != ROLE_HELPER:
        return False
    return str(farmer_id) in {str(x) for x in _helper_farmer_ids(actor.party_id)}


def require_act_for(actor, farmer_id, action):
    if not actor.is_komy:
        require_active_party(actor, action)
    if not can_act_for(actor, farmer_id):
        refuse(actor, action, subject=farmer_id, record_type="farmers.farmer", record_id=farmer_id)


# ------------------------------------------------------------------ orders


def orders(actor, for_farmer_id=None):
    """Orders this actor may see. Order rows hold no farmer data; helpers see
    open orders of the groups of farmers who chose them."""
    from apps.farmers.models import Farmer
    from apps.orders.models import GroupOrder

    qs = GroupOrder.objects.select_related("product", "group", "supplier", "group__pickup_agrovet")
    if actor.is_komy:
        return qs
    if actor.role == ROLE_SUPPLIER:
        return qs.filter(supplier_id=actor.party_id)
    if actor.role == ROLE_PICKUP:
        return qs.filter(group__pickup_agrovet_id=actor.party_id)
    if actor.role == ROLE_HELPER:
        ids = _helper_farmer_ids(actor.party_id)
        if for_farmer_id is not None:
            ids = [i for i in ids if str(i) == str(for_farmer_id)]
        with system_scope("policy.helper_groups"):
            group_ids = list(Farmer.objects.filter(id__in=ids).values_list("group_id", flat=True))
        return qs.filter(group_id__in=group_ids, state=GroupOrder.OPEN)
    return qs.none()


def order(actor, order_id, action="order.view"):
    obj = orders(actor).filter(id=order_id).first()
    if obj is None:
        refuse(actor, action, record_type="orders.grouporder", record_id=order_id)
    return obj


def lines(actor, order_obj=None):
    """Order lines this actor may see."""
    from apps.orders.models import OrderLine

    qs = OrderLine.objects.select_related("farmer", "order", "order__product")
    if order_obj is not None:
        qs = qs.filter(order=order_obj)
    if actor.is_komy:
        return _scoped(qs)
    if actor.role == ROLE_SUPPLIER:
        return _scoped(qs.filter(order__supplier_id=actor.party_id))
    if actor.role == ROLE_PICKUP:
        return _scoped(qs.filter(order__group__pickup_agrovet_id=actor.party_id))
    if actor.role == ROLE_HELPER:
        return _scoped(qs.filter(farmer_id__in=_helper_farmer_ids(actor.party_id)))
    return _scoped(qs.none())


def line_rows(actor, order_obj):
    """Field-limited rows for an order's lines: name, phone, quantity, and
    for the pickup agrovet the collection status (Q-052)."""
    rows = []
    for line in lines(actor, order_obj).filter(status="joined").order_by("joined_at"):
        card = _card(actor if actor.role in FARMER_FIELDS else actor, line.farmer)
        row = {"line_id": str(line.id), "name": card.get("name"), "phone": card.get("phone"), "quantity": line.quantity}
        chick = line.order.product.product_class == "chicks"
        if actor.role in (ROLE_PICKUP, ROLE_KOMY) or (chick and actor.role == ROLE_SUPPLIER):
            # The supplier of a chick order sees which lines it must take
            # back (Q-058, Q-089 (5)).
            row["collection"] = line.collection
        if chick and actor.role in (ROLE_SUPPLIER, ROLE_PICKUP, ROLE_KOMY):
            row["take_back_at"] = line.take_back_confirmed_at
            row["take_back_late"] = line.take_back_late
            from apps.orders.evening import final_state

            row["final_state"] = final_state(line)
        rows.append(row)
    return rows


def line(actor, line_id, action="line.view"):
    obj = lines(actor).filter(id=line_id).first()
    if obj is None:
        refuse(actor, action, record_type="orders.orderline", record_id=line_id)
    return obj


def problems(actor):
    """Delivery problems: the supplier of the order and komy see them
    (TASK-005 AC4); a helper sees those of farmers who chose them."""
    from apps.orders.models import DeliveryProblem

    qs = DeliveryProblem.objects.select_related("order", "order__product")
    if actor.is_komy:
        return _scoped(qs)
    if actor.role == ROLE_SUPPLIER:
        return _scoped(qs.filter(order__supplier_id=actor.party_id))
    if actor.role == ROLE_HELPER:
        return _scoped(qs.filter(farmer_id__in=_helper_farmer_ids(actor.party_id)))
    return _scoped(qs.none())


def deposits(actor):
    from apps.orders.models import Deposit

    qs = Deposit.objects.select_related("line", "line__order")
    if actor.is_komy:
        return _scoped(qs)
    if actor.role == ROLE_SUPPLIER:
        return _scoped(qs.filter(line__order__supplier_id=actor.party_id))
    return _scoped(qs.none())


def komy_scoped(actor, queryset, action):
    """Back-office reads of any guarded model: komy only."""
    require_komy(actor, action)
    return _scoped(queryset)


def komy_records(actor, model, action, **filters):
    """Back-office list of a guarded model, for komy as controller."""
    require_komy(actor, action)
    return _scoped(model._default_manager.filter(**filters))
