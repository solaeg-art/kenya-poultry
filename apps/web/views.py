"""Party pages: sign-in, terms, farmers, orders, lines (TASK-001 to
TASK-005). Server-rendered, no script framework (ADR-001).

Views never touch farmer-data models directly: they call the policy module
and the service functions, which apply each role's scope (ADR-004). A
build check enforces this (VER-102).
"""
import datetime as dt
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.core import policy
from apps.farmers import phones, registration
from apps.orders import delivery, evening, ordering
from apps.orders.models import Product
from apps.parties import auth
from apps.parties import services as party_services
from apps.parties.models import Group, TermsVersion
from apps.privacy import support
from apps.sms.catalogue import CHICK_COLLECTION_NOTE, ROLE_STATEMENT
from apps.web.decorators import party_required

ALL_PARTY_ROLES = (policy.ROLE_HELPER, policy.ROLE_SUPPLIER, policy.ROLE_PICKUP)


# ----------------------------------------------------------------- sign-in


def front(request):
    """The public front page, with the first sign-in step built in. A
    signed-in session goes straight to its own home page."""
    if getattr(request, "actor", None) is not None:
        return home(request)
    return render(request, "web/landing.html", {
        "role_statement": ROLE_STATEMENT["en"],
        "support_number": settings.KOMY_SUPPORT_NUMBER,
        # Every copy except production holds made-up data only (ADR-003).
        "test_copy": settings.ENVIRONMENT != "production",
    })


def signin(request):
    if request.method == "POST":
        phone = request.POST.get("phone", "")
        account = auth.start_signin(phone)
        request.session["signin_phone"] = phone
        roles = auth.roles_for(account) if account else []
        request.session["signin_roles"] = roles
        return redirect("signin-code")
    return render(request, "web/signin.html")


def signin_code(request):
    phone = request.session.get("signin_phone", "")
    roles = request.session.get("signin_roles") or list(ALL_PARTY_ROLES)
    if request.method == "POST":
        account, error = auth.finish_signin(request, phone, request.POST.get("code", ""), request.POST.get("role", ""))
        if error:
            return render(request, "web/signin_code.html", {"error": error, "roles": roles}, status=400)
        return redirect("komy-otp" if account.is_komy else "home")
    return render(request, "web/signin_code.html", {"roles": roles})


def signout(request):
    logout(request)
    return redirect("signin")


@party_required()
def home(request):
    actor = request.actor
    if actor.is_komy:
        return redirect("komy-home")
    party = _party(actor)
    if not policy.has_current_terms(party, actor.role):
        return redirect("terms")
    orders = list(policy.orders(actor).select_related("product", "group").order_by("-created_at"))
    states = [o.state for o in orders]
    if actor.role == policy.ROLE_HELPER:
        cards = policy.farmer_cards(actor)
        registered = sum(1 for c in cards if c.get("status") == "registered")
        stats = {"registered": registered, "pending": len(cards) - registered,
                 "open_orders": states.count("open"), "problems": policy.problems(actor).count()}
        shown = [o for o in orders if o.state == "open"]
    elif actor.role == policy.ROLE_SUPPLIER:
        stats = {s: states.count(s) for s in ("open", "going_ahead", "delivered", "held")}
        stats["problems"] = policy.problems(actor).count()
        shown = [o for o in orders if o.state in ("held", "draft", "open", "going_ahead")]
    else:
        stats = {"awaiting": states.count("going_ahead"), "delivered": states.count("delivered")}
        shown = orders[:10]
    return render(request, "web/home.html", {"role": actor.role, "stats": stats, "summaries": _summaries(shown),
                                             "party_name": party.contact_name or party.organisation})


def _summaries(orders):
    """Order rows for lists: the order plus how far it is towards going ahead."""
    rows = []
    for order in orders:
        farmers_count, quantity, _ = ordering.order_totals(order)
        rows.append({"order": order, "farmers": farmers_count, "quantity": quantity,
                     "min_farmers": ordering.MIN_FARMERS})
    return rows


def _party(actor):
    from apps.parties.models import Party

    return Party.objects.get(id=actor.party_id)


@party_required(*ALL_PARTY_ROLES)
def terms(request):
    actor = request.actor
    current = TermsVersion.objects.filter(role=actor.role, current=True).first()
    if request.method == "POST":
        party_services.accept_terms(actor)
        messages.success(request, "Terms accepted.")
        return redirect("home")
    return render(request, "web/terms.html", {"terms": current})


# ----------------------------------------------------------------- farmers


@party_required(*ALL_PARTY_ROLES)
def farmer_list(request):
    actor = request.actor
    policy.require_active_party(actor, "farmer.list")
    return render(request, "web/farmer_list.html", {"cards": policy.farmer_cards(actor)})


@party_required(*ALL_PARTY_ROLES)
def farmer_detail(request, farmer_id):
    actor = request.actor
    policy.require_active_party(actor, "farmer.view")
    card = policy.farmer_card(actor, farmer_id)
    orders, lines = [], []
    if actor.role == policy.ROLE_HELPER:
        orders = list(policy.orders(actor, for_farmer_id=farmer_id))
        lines = [
            {"id": str(x.id), "order": str(x.order_id), "input": x.order.product.name, "quantity": x.quantity,
             "status": x.status, "order_state": x.order.state,
             "chicks": x.order.product.product_class == "chicks"}
            for x in policy.lines(actor).filter(farmer_id=farmer_id).order_by("-joined_at")
        ]
    return render(request, "web/farmer_detail.html", {"card": card, "orders": orders, "lines": lines,
                                                       "role_statement": ROLE_STATEMENT["en"]})


@party_required(policy.ROLE_HELPER)
def register_farmer(request):
    actor = request.actor
    policy.require_active_party(actor, "farmer.register")
    groups = Group.objects.order_by("name")
    if request.method == "POST":
        data = request.POST
        try:
            group = Group.objects.filter(id=data.get("group")).first() if data.get("group") else None
            registration.register(
                actor, name=data.get("name", ""), county=data.get("county", ""), segment=data.get("segment", ""),
                flock_size=int(data.get("flock_size") or 0), language=data.get("language", "en"),
                phone=data.get("phone", ""), location=data.get("location", ""), group=group,
            )
        except (registration.Ineligible, registration.PhoneRefused, phones.InvalidNumber) as exc:
            return render(request, "web/register.html", {"error": str(exc), "groups": groups, "counties": registration.KENYA_COUNTIES}, status=400)
        return render(request, "web/register_waiting.html")
    return render(request, "web/register.html", {"groups": groups, "counties": registration.KENYA_COUNTIES})


# ------------------------------------------------------------------ orders


@party_required(*ALL_PARTY_ROLES)
def order_list(request):
    actor = request.actor
    policy.require_active_party(actor, "order.list")
    return render(request, "web/order_list.html", {"summaries": _summaries(policy.orders(actor).select_related("product", "group").order_by("-created_at")),
                                                    "role_statement": ROLE_STATEMENT["en"]})


@party_required(*ALL_PARTY_ROLES)
def order_detail(request, order_id):
    actor = request.actor
    policy.require_active_party(actor, "order.view")
    order = policy.order(actor, order_id)
    rows = policy.line_rows(actor, order) if actor.role in (policy.ROLE_SUPPLIER, policy.ROLE_PICKUP) else []
    helper_lines = []
    shares = {str(k): v for k, v in delivery.cost_shares(order).items()}
    if actor.role == policy.ROLE_HELPER:
        helper_lines = [{**row, "share": shares.get(row["line_id"])} for row in policy.line_rows(actor, order)]
    farmers_count, quantity, _ = ordering.order_totals(order)
    return render(request, "web/order_detail.html", {
        "order": order, "rows": rows, "helper_lines": helper_lines, "farmers_count": farmers_count,
        "quantity": quantity, "role_statement": ROLE_STATEMENT["en"], "shares": shares,
        "chick_note": CHICK_COLLECTION_NOTE if order.product.product_class == "chicks" else None,
        "evening": _evening(actor, order),
        "helper_farmers": policy.farmer_cards(actor) if actor.role == policy.ROLE_HELPER else [],
    })


def _evening(actor, order):
    """Delivery-evening facts for a chick order's agrovet and supplier."""
    if order.product.product_class != "chicks" or actor.role not in (policy.ROLE_PICKUP, policy.ROLE_SUPPLIER):
        return None
    report = getattr(order, "end_of_day_report", None)  # None until submitted
    return {"report": report, "delivered": order.state == "delivered",
            "report_by": evening.cutoff_at(order, evening.REPORT) if order.delivery_date else None}


def _back(order_id):
    return redirect("order-detail", order_id=order_id)


def _whole_number(raw):
    """A typed quantity: blank is None; anything but digits is refused with a
    message, never a server error."""
    raw = (raw or "").strip()
    if not raw:
        return None
    if not raw.isdigit() or not raw.isascii():
        raise ordering.OrderRefused("Enter the quantity as a whole number, for example 3.")
    return int(raw)


def _guarded(request, order_id, fn):
    try:
        fn()
    except ordering.OrderRefused as exc:
        messages.error(request, str(exc))
    return _back(order_id)


def _guarded_on_farmer(request, line, fn, done):
    """For helper actions on an order that is no longer open: helpers may open
    only open orders, so go back to the farmer's page instead of the order's."""
    try:
        fn()
    except ordering.OrderRefused as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, done)
    return redirect("farmer-detail", farmer_id=line.farmer_id)


@require_POST
@party_required(policy.ROLE_HELPER)
def join_order(request, order_id):
    return _guarded(request, order_id, lambda: ordering.join(
        request.actor, order_id, request.POST.get("farmer"), _whole_number(request.POST.get("quantity")) or 0))


@require_POST
@party_required(policy.ROLE_HELPER)
def leave_line(request, line_id):
    line = policy.line(request.actor, line_id, action="order.leave")
    return _guarded(request, line.order_id, lambda: ordering.leave_by_helper(request.actor, line_id))


@require_POST
@party_required(policy.ROLE_HELPER)
def dropout_line(request, line_id):
    line = policy.line(request.actor, line_id, action="order.dropout")
    return _guarded_on_farmer(request, line, lambda: ordering.record_dropout(request.actor, line_id),
                              "Dropout recorded.")


@require_POST
@party_required(policy.ROLE_HELPER)
def record_problem(request, line_id):
    line = policy.line(request.actor, line_id, action="problem.record")
    return _guarded_on_farmer(request, line, lambda: delivery.record_problem(
        request.actor, line_id, request.POST.get("problem_type", ""), _whole_number(request.POST.get("quantity"))),
        "Problem recorded.")


@party_required(policy.ROLE_SUPPLIER, policy.ROLE_HELPER)
def problem_list(request):
    actor = request.actor
    policy.require_active_party(actor, "problem.list")
    items = [
        {"order": str(p.order_id), "type": p.problem_type, "quantity": p.quantity, "recorded_at": p.recorded_at,
         "late": p.late}
        for p in policy.problems(actor).order_by("-recorded_at")
    ]
    return render(request, "web/problem_list.html", {"problems": items})


# --------------------------------------------------------------- supplier


@party_required(policy.ROLE_SUPPLIER)
def prices(request):
    actor = request.actor
    party = policy.require_active_party(actor, "price.list")
    products = Product.objects.order_by("name")
    if request.method == "POST":
        try:
            ordering.post_price(actor, product=Product.objects.get(id=request.POST["product"]),
                                ex_depot_price=Decimal(request.POST["price"]),
                                delivery_cost=Decimal(request.POST.get("delivery_cost") or 0))
            messages.success(request, "Price posted.")
        except (ordering.OrderRefused, InvalidOperation, KeyError) as exc:
            messages.error(request, str(exc) or "Check the price.")
        return redirect("prices")
    history = party.posted_prices.select_related("product").order_by("-posted_at")[:50]
    return render(request, "web/prices.html", {"products": products, "history": history})


@party_required(policy.ROLE_SUPPLIER)
def new_order(request):
    actor = request.actor
    policy.require_active_party(actor, "order.draft")
    if request.method == "POST":
        data = request.POST
        try:
            order = ordering.create_draft(
                actor, group=Group.objects.get(id=data["group"]), product=Product.objects.get(id=data["product"]),
                locked_price=Decimal(data["locked_price"]), delivery_cost=Decimal(data.get("delivery_cost") or 0),
                delivery_date=dt.date.fromisoformat(data["delivery_date"]) if data.get("delivery_date") else None,
                minimum_quantity=int(data["minimum_quantity"]),
            )
            ordering.open_order(actor, order.id)
        except (ordering.OrderRefused, InvalidOperation, KeyError, ValueError) as exc:
            messages.error(request, str(exc) or "Check the order details.")
            return redirect("new-order")
        return _back(order.id)
    return render(request, "web/new_order.html", {"groups": Group.objects.order_by("name"),
                                                   "products": Product.objects.order_by("name")})


@require_POST
@party_required(policy.ROLE_SUPPLIER)
def supplier_action(request, order_id, action):
    actor = request.actor
    actions = {
        "open": lambda: ordering.open_order(actor, order_id),
        "relock": lambda: ordering.relock(actor, order_id, Decimal(request.POST.get("locked_price") or 0)),
        "cancel-held": lambda: ordering.cancel_held(actor, order_id),
        "withdraw": lambda: ordering.withdraw_lock(actor, order_id),
        "accept": lambda: ordering.supplier_decides(actor, order_id, "accept"),
        "cancel": lambda: ordering.supplier_decides(actor, order_id, "cancel"),
    }
    if action not in actions:
        return redirect("order-list")
    return _guarded(request, order_id, actions[action])


@require_POST
@party_required(policy.ROLE_SUPPLIER)
def record_deposit(request, line_id):
    line = policy.line(request.actor, line_id, action="deposit.record")
    return _guarded(request, line.order_id, lambda: delivery.record_deposit(
        request.actor, line_id, Decimal(request.POST.get("amount") or 0)))


@require_POST
@party_required(policy.ROLE_SUPPLIER)
def confirm_refund(request, deposit_id):
    delivery.confirm_refund(request.actor, deposit_id)
    return redirect("order-list")


# ----------------------------------------------------------------- pickup


@require_POST
@party_required(policy.ROLE_PICKUP)
def mark_delivered(request, order_id):
    return _guarded(request, order_id, lambda: delivery.mark_delivered(request.actor, order_id))


@require_POST
@party_required(policy.ROLE_PICKUP)
def submit_report(request, order_id):
    entries = {key[5:]: value for key, value in request.POST.items() if key.startswith("line-")}
    return _guarded(request, order_id, lambda: evening.submit_report(request.actor, order_id, entries))


@require_POST
@party_required(policy.ROLE_SUPPLIER)
def confirm_take_back(request, line_id):
    line = policy.line(request.actor, line_id, action="chicks.take_back")
    return _guarded(request, line.order_id, lambda: evening.confirm_take_back(request.actor, line_id))


@require_POST
@party_required(policy.ROLE_PICKUP)
def mark_collection(request, line_id):
    line = policy.line(request.actor, line_id, action="line.collection")
    return _guarded(request, line.order_id, lambda: delivery.mark_collection(
        request.actor, line_id, request.POST.get("collected") == "yes"))


# ---------------------------------------------------------------- support


@party_required(policy.ROLE_HELPER)
def support_request(request):
    actor = request.actor
    policy.require_active_party(actor, "support.create")
    if request.method == "POST":
        farmer_id = request.POST.get("farmer") or None
        support.log_request(actor, channel="helper", category=request.POST.get("category", "other"),
                            summary=request.POST.get("summary", ""), farmer_id=farmer_id)
        messages.success(request, "Support request sent to the platform.")
        return redirect("home")
    return render(request, "web/support.html", {"cards": policy.farmer_cards(actor)})

