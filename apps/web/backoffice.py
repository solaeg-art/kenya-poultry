"""komy's back office: custom views in the komy role that go through the
policy module like every other role (04 back-office contract, ADR-002).
komy, as controller, reads every record; every change is event-logged.

Pages are rendered with one generic template from simple page specs:
tables (headers and rows) and forms (fields and an action).
"""
import csv
import datetime as dt

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django_otp import login as otp_login
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.academy.run import RunRefused
from apps.academy.services import TipRefused
from apps.core import audit, clock, policy, switches
from apps.core.models import AccessLog, Holiday, OutageEntry, Switch
from apps.farmers import membership, registration
from apps.ops import breach as breach_ops
from apps.ops.models import BreachRecord
from apps.orders import delivery, ordering
from apps.orders.models import GroupOrder
from apps.parties import services as party_services
from apps.parties.models import Group, Party
from apps.privacy import pilot, rights, support
from apps.web.decorators import komy_required


def page(request, title, *, tables=(), forms=(), text=(), status=200):
    return render(request, "web/komy_page.html", {"title": title, "tables": tables, "forms": forms, "text": text},
                  status=status)


def table(caption, headers, rows):
    return {"caption": caption, "headers": headers, "rows": rows}


def form(action, button, fields, method="post"):
    return {"action": action, "button": button, "fields": fields, "method": method}


def field(name, label, kind="text", options=None, value=""):
    return {"name": name, "label": label, "kind": kind, "options": options or [], "value": value}


def link(url, text):
    return {"link": url, "text": text}


def _post(request, fn, ok_message, back):
    try:
        fn()
        messages.success(request, ok_message)
    except (ValueError, ordering.OrderRefused, rights.RequestRefused, switches.SwitchRefused, TipRefused, RunRefused,
            membership.ClearRefused,
            registration.PhoneRefused, policy.Refused) as exc:
        messages.error(request, str(getattr(exc, "reason", exc)))
    return redirect(back)


def _dt(value):
    return value.astimezone(clock.EAT).strftime("%Y-%m-%d %H:%M") if value else "-"


# ------------------------------------------------------------- sign-in 2FA


def otp(request):
    """komy's authenticator second factor (TB2)."""
    actor = getattr(request, "actor", None)
    if actor is None or not actor.is_komy:
        return redirect("signin")
    if request.method == "POST":
        token = request.POST.get("token", "")
        for device in TOTPDevice.objects.filter(user=request.user, confirmed=True):
            if device.verify_token(token):
                otp_login(request, device)
                audit.event(actor, "session.second_factor_verified")
                return redirect("komy-home")
        messages.error(request, "That authenticator code is not valid.")
    return page(request, "Authenticator code", forms=[form("/komy/otp/", "Verify", [field("token", "6-digit code")])])


HOME_SECTIONS = [
    ("Run the pilot", [
        ("/komy/groups/", "Groups", "Groups and their pickup agrovets", "people"),
        ("/komy/parties/", "Parties, checks and terms", "Helpers, suppliers, agrovets", "doc"),
        ("/komy/farmers/", "Farmers", "Membership, groups, number changes", "bird"),
        ("/komy/orders/", "Orders and guardrail", "Every order and its price check", "cart"),
        ("/komy/problems/", "Delivery problems", "Contact the supplier once per problem", "alert"),
        ("/komy/call-tasks/", "Call tasks", "Calls due to farmers", "phone"),
        ("/komy/tips/", "SMS learning tips", "Write, approve and order tips", "doc"),
    ]),
    ("Farmers' rights and support", [
        ("/komy/requests/", "Data requests", "Access, correction, deletion", "shield"),
        ("/komy/support/", "Support requests", "Answer within 24 working hours", "help"),
    ]),
    ("Safety and operations", [
        ("/komy/switches/", "Feature switches", "What is on in this release", "switch"),
        ("/komy/refusals/", "Refused access attempts", "Last 7 days", "shield"),
        ("/komy/outages/", "Outage log", "Downtime records", "alert"),
        ("/komy/breaches/", "Breach register", "Incidents and notifications", "doc"),
        ("/komy/holidays/", "Kenyan public holidays", "Used for working hours", "calendar"),
        ("/komy/report/", "Pilot report", "Figures and export", "chart"),
        ("/config-admin/", "Configuration", "Catalogue, notice, terms, report definition", "grid"),
    ]),
]


@komy_required
def home(request):
    from apps.privacy.models import DataSubjectRequest, SupportRequest

    actor = request.actor
    states = list(policy.orders(actor).values_list("state", flat=True))
    stats = [
        ("/komy/farmers/", policy.farmers(actor).count(), "Farmers"),
        ("/komy/orders/", states.count("open"), "Open orders"),
        ("/komy/requests/", policy.komy_records(actor, DataSubjectRequest, "rights.list", deidentified=False)
         .filter(done_at__isnull=True).count(), "Open data requests"),
        ("/komy/support/", policy.komy_records(actor, SupportRequest, "support.list", deidentified=False)
         .filter(answered_at__isnull=True).count(), "Unanswered support"),
    ]
    return render(request, "web/komy_home.html", {"stats": stats, "sections": HOME_SECTIONS,
                                                  "problems": policy.problems(actor).count()})


# --------------------------------------------------------- groups, parties


@komy_required
def groups(request):
    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: party_services.create_group(
            actor, name=request.POST["name"], area=request.POST["area"],
            pickup_agrovet=Party.objects.get(id=request.POST["agrovet"])), "Group created.", "komy-groups")
    agrovets = [(str(p.id), p.organisation) for p in Party.objects.filter(roles__role="pickup").distinct()]
    rows = [[g.name, g.area, g.pickup_agrovet.organisation] for g in Group.objects.select_related("pickup_agrovet")]
    return page(request, "Groups", tables=[table("Groups", ["Name", "Area", "Pickup agrovet"], rows)],
                forms=[form("/komy/groups/", "Create group", [
                    field("name", "Name"), field("area", "Area"), field("agrovet", "Pickup agrovet", "select", agrovets)])])


@komy_required
def parties(request):
    actor = request.actor
    if request.method == "POST":
        roles = request.POST.getlist("roles") or [request.POST.get("roles", "")]
        return _post(request, lambda: party_services.create_party(
            actor, kind=request.POST["kind"], organisation=request.POST["organisation"],
            contact_name=request.POST["contact_name"], phone=request.POST["phone"], roles=[r for r in roles if r],
            is_lead_farmer=request.POST.get("lead_farmer") == "yes"), "Party created.", "komy-parties")
    rows = [[link(f"/komy/parties/{p.id}/", p.organisation), p.kind, ", ".join(p.roles.values_list("role", flat=True)),
             "yes" if p.is_checked else "no", "ended" if p.ended_at else "active"] for p in Party.objects.order_by("organisation")]
    return page(request, "Parties", tables=[table("Parties", ["Organisation", "Kind", "Roles", "Checked", "Status"], rows)],
                forms=[form("/komy/parties/", "Create party", [
                    field("kind", "Kind", "select", [("helper", "helper"), ("supplier", "supplier"), ("agrovet", "agrovet")]),
                    field("organisation", "Organisation"), field("contact_name", "Contact person"), field("phone", "Phone"),
                    field("roles", "Roles", "multiselect", [("helper", "helper"), ("supplier", "supplier"), ("pickup", "pickup agrovet")]),
                    field("lead_farmer", "Lead farmer", "select", [("no", "no"), ("yes", "yes")])])])


@komy_required
def party_detail(request, party_id):
    actor = request.actor
    party = Party.objects.get(id=party_id)
    back = f"/komy/parties/{party_id}/"
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "check":
            return _post(request, lambda: party_services.record_check(
                actor, party, business_registration_ref=request.POST.get("business_registration_ref") or None,
                licensed_agrovet_ref=request.POST.get("licensed_agrovet_ref") or None), "Check recorded.", back)
        if action == "revoke":
            return _post(request, lambda: party_services.revoke_sessions(actor, party), "All sessions ended.", back)
        if action == "end":
            return _post(request, lambda: party_services.end_party(actor, party), "Party ended.", back)
    acceptances = [[a.terms_version.role, a.terms_version.version, "; ".join(a.duties), _dt(a.accepted_at)]
                   for a in party.acceptances.select_related("terms_version")]
    info = [["Kind", party.kind], ["Contact", party.contact_name], ["Phone", party.phone],
            ["Business registration", f"{party.business_registration_ref} ({party.business_registration_checked_on})"],
            ["Licensed agrovet record", f"{party.licensed_agrovet_ref or '-'} ({party.licensed_agrovet_checked_on or '-'})"],
            ["Suspended (3 problems in 6 months)", "yes" if ordering.is_suspended(party) else "no"],
            ["Ended", _dt(party.ended_at)]]
    return page(request, party.organisation, tables=[
        table("Party", ["Field", "Value"], info),
        table("Terms acceptances", ["Role", "Version", "Duties", "Accepted"], acceptances)],
        forms=[form(back, "Record checks", [field("action", "", "hidden", value="check"),
                                            field("business_registration_ref", "Business registration ref"),
                                            field("licensed_agrovet_ref", "Licensed agrovet record ref")]),
               form(back, "Revoke all sessions (lost phone)", [field("action", "", "hidden", value="revoke")]),
               form(back, "End party", [field("action", "", "hidden", value="end")])])


# ----------------------------------------------------------------- farmers


@komy_required
def farmers(request):
    actor = request.actor
    cards = policy.farmer_cards(actor)
    rows = [[link(f"/komy/farmers/{c['id']}/", c["name"] or "(contact deleted)"), c["segment"], c["group"], c["status"]]
            for c in cards]
    candidates = membership.inactive_candidates()
    return page(request, "Farmers", tables=[
        table("Farmers", ["Name", "Segment", "Group", "Status"], rows),
        table("Inactive 12 months with no reply to the check SMS (komy may mark left)", ["Farmer"],
              [[link(f"/komy/farmers/{fid}/", str(fid))] for fid in candidates])])


@komy_required
def farmer_detail(request, farmer_id):
    actor = request.actor
    back = f"/komy/farmers/{farmer_id}/"
    if request.method == "POST":
        action = request.POST.get("action")
        actions = {
            "assign_group": lambda: _assign_group(actor, farmer_id, request.POST.get("group")),
            "leave": lambda: membership.komy_record_leave(actor, farmer_id),
            "mark_inactive": lambda: membership.komy_mark_inactive(actor, farmer_id),
            "identity_call": lambda: registration.record_identity_call(
                actor, farmer_id, "number_change", request.POST.get("result", "confirmed"), request.POST.get("note", "")),
            "number_change": lambda: registration.request_number_change(actor, farmer_id, request.POST.get("new_number", "")),
            "rights": lambda: rights.log_request(actor, farmer_id=farmer_id, request_type=request.POST["type"],
                                                 channel=request.POST["channel"]),
            "clear_opt_out": lambda: membership.clear_opt_out(actor, farmer_id, request.POST.get("route", ""),
                                                              request.POST.get("call_task") or None),
            "support": lambda: support.log_request(actor, channel=request.POST.get("channel", "call"),
                                                   category=request.POST.get("category", "other"),
                                                   summary=request.POST.get("summary", ""), farmer_id=farmer_id),
        }
        if action in actions:
            return _post(request, actions[action], "Done.", back)
    card = policy.farmer_card(actor, farmer_id)
    groups_ = [(str(g.id), g.name) for g in Group.objects.order_by("name")]
    from apps.farmers.models import CallTask, OptOut

    marks = list(policy.komy_records(actor, OptOut, "optout.list", phone__farmer_id=farmer_id).order_by("at"))
    opt_rows = [[m.source, _dt(m.at), _dt(m.cleared_at), m.cleared_route or "-"] for m in marks]
    opt_tasks = [(str(t.id), f"opt-out call due {_dt(t.due_at)} ({t.outcome or 'open'})") for t in
                 policy.komy_records(actor, CallTask, "calltask.list", farmer_id=farmer_id,
                                     reason=CallTask.REASON_OPT_OUT).order_by("-created_at")]
    clear_form = [form(back, "Clear opt-out mark", [
        field("action", "", "hidden", value="clear_opt_out"),
        field("route", "How the farmer asked", "select", membership.CLEAR_ROUTES),
        field("call_task", "Opt-out call task (for a call)", "select", [("", "-")] + opt_tasks),
    ])] if any(m.cleared_at is None for m in marks) else []
    return page(request, card["name"] or "Farmer", tables=[
                    table("Record", ["Field", "Value"], [[k, v] for k, v in card.items()]),
                    table("Opt-out marks", ["Source", "Marked", "Cleared", "Route"], opt_rows)],
                forms=clear_form + [
                    form(back, "Assign group", [field("action", "", "hidden", value="assign_group"),
                                                field("group", "Group", "select", groups_)]),
                    form(back, "Record leave on the farmer's request", [field("action", "", "hidden", value="leave")]),
                    form(back, "Mark left after 12 months' inactivity", [field("action", "", "hidden", value="mark_inactive")]),
                    form(back, "Record identity call (number change)", [
                        field("action", "", "hidden", value="identity_call"),
                        field("result", "Result", "select", [("confirmed", "confirmed"), ("not_confirmed", "not confirmed")]),
                        field("note", "Note")]),
                    form(back, "Start number change", [field("action", "", "hidden", value="number_change"),
                                                       field("new_number", "New number")]),
                    form(back, "Log data request", [
                        field("action", "", "hidden", value="rights"),
                        field("type", "Type", "select", [("access", "access"), ("correction", "correction"), ("deletion", "deletion")]),
                        field("channel", "Channel", "select", [("sms", "SMS"), ("call", "call"), ("helper", "helper")])]),
                    form(back, "Log support request", [
                        field("action", "", "hidden", value="support"),
                        field("channel", "Channel", "select", [("call", "call"), ("sms", "SMS")]),
                        field("category", "Category"), field("summary", "Summary")]),
                ])


def _assign_group(actor, farmer_id, group_id):
    from apps.farmers import groups as farmer_groups

    farmer_groups.assign(actor, farmer_id, Group.objects.get(id=group_id))


# --------------------------------------------------------------- switches


@komy_required
def switches_view(request):
    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: switches.set_switch(actor, request.POST["key"], request.POST["on"] == "on"),
                     "Switch changed.", "komy-switches")
    rows = [[s.key, "on" if s.on else "off", switches.LOCKED_OFF.get(s.key, "")] for s in Switch.objects.order_by("key")]
    keys = [(s.key, s.key) for s in Switch.objects.order_by("key")]
    return page(request, "Feature switches", tables=[table("Switches", ["Switch", "State", "Locked by"], rows)],
                forms=[form("/komy/switches/", "Set", [field("key", "Switch", "select", keys),
                                                       field("on", "State", "select", [("off", "off"), ("on", "on")])])])


@komy_required
def refusals(request):
    since = clock.now() - dt.timedelta(days=7)
    rows = [[_dt(a.at), a.actor_id, a.role, a.action, a.record_type, a.record_id]
            for a in AccessLog.objects.filter(outcome="refused", at__gte=since).order_by("-at")[:500]]
    return page(request, "Refused attempts (last 7 days)",
                tables=[table("Refused", ["Time", "Actor id", "Role", "Action", "Record type", "Record id"], rows)])


# ----------------------------------------------------------- orders, etc.


@komy_required
def orders(request):
    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: ordering.cancel_held(actor, request.POST["order"]), "Held order cancelled.",
                     "komy-orders")
    rows = [[link(f"/komy/orders/{o.id}/evening/", o.ref) if o.product.product_class == "chicks" else o.ref,
             o.product.name, o.group.name, o.supplier.organisation, o.state, o.locked_price,
             o.reference_price or "-", o.guardrail_outcome or ("flagged" if o.guardrail_flagged else ""),
             "below minimum" if o.below_minimum_flagged_at and not o.supplier_decision else (o.supplier_decision or "")]
            for o in policy.orders(actor).order_by("-created_at")]
    held = [(str(o.id), f"{o.product.name} / {o.supplier.organisation}") for o in GroupOrder.objects.filter(state="held")]
    from apps.sms.catalogue import ROLE_STATEMENT

    return page(request, "Orders", text=[ROLE_STATEMENT["en"]], tables=[table("Orders", ["Id", "Input", "Group", "Supplier", "State", "Locked",
                                                            "Reference", "Guardrail", "After go-ahead"], rows)],
                forms=[form("/komy/orders/", "Cancel held order", [field("order", "Held order", "select", held)])] if held else [])


@komy_required
def problems(request):
    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: delivery.record_komy_contact(actor, request.POST["problem"]),
                     "Supplier contact recorded.", "komy-problems")
    items = list(policy.problems(actor).order_by("-recorded_at"))
    rows = [[str(p.order_id)[:8], p.order.supplier.organisation,
             p.problem_type + (" (late, not counted)" if p.late else ""), p.quantity or "-", _dt(p.recorded_at),
             _dt(p.komy_contact_at)] for p in items]
    open_ = [(str(p.id), f"{p.problem_type} on {str(p.order_id)[:8]}") for p in items if p.komy_contact_at is None]
    return page(request, "Delivery problems", tables=[table("Problems", ["Order", "Supplier", "Type", "Quantity",
                                                                         "Recorded", "komy contact"], rows)],
                forms=[form("/komy/problems/", "Record one supplier contact", [field("problem", "Problem", "select", open_)])]
                if open_ else [])


@komy_required
def chick_evening(request, order_id):
    """A chick order's delivery evening: each line's mark, its source, call
    task and take-back, and komy's marks on the agrovet's word (Q-088 (3))."""
    from apps.orders import evening

    actor = request.actor
    back = f"/komy/orders/{order_id}/evening/"
    if request.method == "POST":
        return _post(request, lambda: evening.komy_mark(actor, request.POST["line"],
                                                        request.POST["mark"] == "collected"),
                     "Mark recorded on the agrovet's word.", back)
    order = policy.order(actor, order_id)
    report = getattr(order, "end_of_day_report", None)
    from apps.sms.catalogue import ROLE_STATEMENT

    text = [f"Chick order {order.ref}, delivery {order.delivery_date:%a %d %b %Y} at "
            f"{order.group.pickup_agrovet.organisation}. End-of-day report: "
            + (f"{_dt(report.submitted_at)}{' (late)' if report.late else ''}" if report else "none yet") + ".",
            ROLE_STATEMENT["en"]]
    rows, choices = [], []
    for r in evening.komy_lines(actor, order):
        rows.append([r["ref"], r["name"], r["quantity"], r["collection"] or "unmarked",
                     f"{r['mark_source']} {_dt(r['mark_at'])}" if r["mark_source"] else "-",
                     (r["task"] + (" (late)" if r["task_late"] else "")) if r["task"] else "-",
                     (_dt(r["take_back_at"]) + (" (late)" if r["take_back_late"] else "")) if r["take_back_at"] else "-",
                     r["state"] or "unmarked"])
        choices.append((r["id"], f"{r['ref']} {r['name']}"))
    forms = [form(back, "Mark on the agrovet's word", [
        field("line", "Line", "select", choices),
        field("mark", "Mark", "select", [("collected", "Collected"), ("not_collected", "Not collected")]),
    ])] if order.delivery_date else []
    return page(request, f"Delivery evening {order.ref}", text=text, tables=[table(
        "Lines", ["Line", "Farmer", "Chicks", "Mark", "Last mark", "Call task", "Take-back", "State"], rows)],
        forms=forms)


@komy_required
def call_tasks(request):
    from apps.farmers.models import CallTask

    from apps.orders import evening

    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: evening.record_call_outcome(
            actor, request.POST["task"], request.POST["outcome"], note=request.POST.get("note", "")),
            "Call outcome recorded.", "komy-call-tasks")
    tasks = list(policy.komy_records(actor, CallTask, "calltask.list", deidentified=False)
                 .select_related("line__order").order_by("due_at"))
    rows = [[t.reason, str(t.farmer_id or "-"), t.line.order.ref if t.line else "-", t.line.ref if t.line else "-",
             _dt(t.due_at), (t.outcome + (" (late)" if t.outcome_late else "")) if t.outcome else "no_outcome_yet",
             _dt(t.outcome_at)] for t in tasks]
    open_chick = [(str(t.id), f"{t.line.order.ref} line {t.line.ref}, due {_dt(t.due_at)}") for t in tasks
                  if t.reason == CallTask.REASON_UNCOLLECTED_CHICKS and not t.outcome and t.line]
    forms = [form("/komy/call-tasks/", "Record call outcome", [
        field("task", "Call task", "select", open_chick),
        field("outcome", "Outcome", "select", CallTask.CHICK_OUTCOMES),
        field("note", "Note (optional)"),
    ])] if open_chick else []
    return page(request, "Call tasks", tables=[table("Call tasks", ["Reason", "Farmer", "Order", "Line", "Due",
                                                                    "Outcome", "Outcome at"], rows)], forms=forms)


@komy_required
def rights_requests(request):
    from apps.privacy.models import DataSubjectRequest

    actor = request.actor
    qs = policy.komy_records(actor, DataSubjectRequest, "rights.list", deidentified=False).order_by("-received_at")
    rows = [[link(f"/komy/requests/{r.id}/", r.request_type), r.channel, _dt(r.received_at), _dt(r.verified_at),
             _dt(r.done_at), r.result] for r in qs]
    return page(request, "Data requests", tables=[table("Requests", ["Type", "Channel", "Received", "Verified", "Done",
                                                                     "Result"], rows)])


@komy_required
def rights_request_detail(request, request_id):
    actor = request.actor
    back = f"/komy/requests/{request_id}/"
    if request.method == "POST":
        action = request.POST.get("action")
        changes = {k: request.POST[k] for k in rights.PROFILE_FIELDS if request.POST.get(k)}
        actions = {
            "verify": lambda: rights.verify(actor, request_id, request.POST.get("code", "")),
            "resend": lambda: rights.resend_code(actor, request_id),
            "access": lambda: rights.answer_access(actor, request_id),
            "correct": lambda: rights.correct_profile(actor, request_id, changes),
            "note": lambda: rights.correct_transaction(actor, request_id, request.POST["line"], request.POST["note"]),
            "delete": lambda: rights.schedule_deletion(actor, request_id),
        }
        if action in actions:
            return _post(request, actions[action], "Done.", back)
    from apps.privacy.models import DataSubjectRequest

    r = policy.komy_records(actor, DataSubjectRequest, "rights.view").get(id=request_id)
    info = [["Type", r.request_type], ["Channel", r.channel], ["Received", _dt(r.received_at)],
            ["Due by", _dt(r.received_at + dt.timedelta(days=14))], ["Verified", _dt(r.verified_at)],
            ["Done", _dt(r.done_at)], ["Result", r.result]]
    hidden = lambda v: field("action", "", "hidden", value=v)  # noqa: E731
    return page(request, "Data request", tables=[table("Request", ["Field", "Value"], info)], forms=[
        form(back, "Verify code", [hidden("verify"), field("code", "Code the farmer read back")]),
        form(back, "Send a new code", [hidden("resend")]),
        form(back, "Send access summary by SMS", [hidden("access")]),
        form(back, "Correct profile in place", [hidden("correct")] + [field(f, f) for f in rights.PROFILE_FIELDS]),
        form(back, "Add dated correction note to an order line", [hidden("note"), field("line", "Order line id"),
                                                                  field("note", "Note")]),
        form(back, "Approve deletion", [hidden("delete")]),
    ])


@komy_required
def support_list(request):
    from apps.privacy.models import SupportRequest

    actor = request.actor
    if request.method == "POST":
        return _post(request, lambda: support.answer(actor, request.POST["request"]), "Marked answered.", "komy-support")
    qs = policy.komy_records(actor, SupportRequest, "support.list", deidentified=False).order_by("-received_at")
    rows = [[r.channel, r.category, _dt(r.received_at), _dt(support.alert_due(r.received_at)), _dt(r.answered_at), r.summary]
            for r in qs]
    open_ = [(str(r.id), f"{r.category} {_dt(r.received_at)}") for r in qs if r.answered_at is None]
    return page(request, "Support requests", tables=[table("Requests", ["Channel", "Category", "Received",
                                                                        "20 working hours at", "Answered", "Summary"], rows)],
                forms=[form("/komy/support/", "Mark answered", [field("request", "Request", "select", open_)])] if open_ else [])


@komy_required
def holidays(request):
    """komy keeps the Kenyan public holiday list from gazetted notices
    (Q-079 c); each change is event-logged and applies to running clocks."""
    actor = request.actor
    if request.method == "POST":
        def change():
            d = dt.date.fromisoformat(request.POST["date"])
            if request.POST.get("action") == "remove":
                Holiday.objects.filter(date=d).delete()
                audit.event(actor, "holiday.removed", record_type="core.holiday", record_id=d.isoformat())
            else:
                Holiday.objects.update_or_create(date=d, defaults={"name": request.POST.get("name", "")})
                audit.event(actor, "holiday.added", record_type="core.holiday", record_id=d.isoformat())
        return _post(request, change, "Holiday list updated.", "komy-holidays")
    rows = [[h.date.isoformat(), h.name] for h in Holiday.objects.order_by("date")]
    return page(request, "Kenyan public holidays", tables=[table("Holidays", ["Date", "Name"], rows)],
                forms=[form("/komy/holidays/", "Add holiday", [field("date", "Date", "date"), field("name", "Name")]),
                       form("/komy/holidays/", "Remove holiday", [field("action", "", "hidden", value="remove"),
                                                                  field("date", "Date", "date")])])


# ------------------------------------------------------------------ report


def _report_date(request):
    raw = request.GET.get("date")
    return dt.date.fromisoformat(raw) if raw else clock.today_eat()


@komy_required
def report(request):
    d = _report_date(request)
    r = pilot.report(d)
    rows = [["Farmers with at least one group order", r["farmers_with_group_order"]],
            ["Farmers who ordered by 31 May 2027", r["cohort_farmers"]],
            ["... of whom reordered the same input", r["cohort_reorders"]],
            ["Reorder share", f"{r['reorder_share']:.0%}" if r["reorder_share"] is not None else "-"],
            ["Total input value (KES)", f"{r['total_input_value']:,.2f}"],
            ["Guardrail flags", len(r["guardrail_flags"])],
            ["Orders that went ahead above the reference", r["orders_ahead_above_reference"]]]
    flags = [[f["order"][:8], f["outcome"]] for f in r["guardrail_flags"]]
    return page(request, f"Pilot report for {d:%d %b %Y}",
                tables=[table("Figures", ["Measure", "Value"], rows), table("Guardrail flags", ["Order", "How it ended"], flags)],
                forms=[form("/komy/report/", "Show date", [field("date", "Date", "date", value=d.isoformat())], method="get")],
                text=[link(f"/komy/report/export.csv?date={d.isoformat()}", "Export (no contact data)")])


@komy_required
def report_export(request):
    """Export of the report figures. It holds no contact data (04
    Integrations: exports for the pilot report)."""
    d = _report_date(request)
    r = pilot.report(d)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="pilot-report-{d.isoformat()}.csv"'
    writer = csv.writer(response)
    writer.writerow(["report_definition", "v1.0"])
    writer.writerow(["date", d.isoformat()])
    for key in ("farmers_with_group_order", "cohort_farmers", "cohort_reorders", "reorder_share", "total_input_value",
                "orders_ahead_above_reference"):
        writer.writerow([key, r[key]])
    for f in r["guardrail_flags"]:
        writer.writerow(["guardrail_flag", f["order"], f["outcome"]])
    audit.event(request.actor, "report.exported", date=d.isoformat())
    return response


# --------------------------------------------------------- outages, breach


@komy_required
def outages(request):
    rows = [[o.kind, _dt(o.opened_at), _dt(o.closed_at), o.reason] for o in OutageEntry.objects.order_by("-opened_at")[:200]]
    return page(request, "Outage log", tables=[table("Outages", ["Kind", "Opened", "Closed", "Reason"], rows)])


@komy_required
def breaches(request):
    actor = request.actor
    if request.method == "POST":
        def create():
            now = clock.now()
            breach_ops.record_report(actor, route=request.POST["route"], discovered_at=now, aware_at=now,
                                     summary=request.POST["summary"],
                                     reported_by_party_id=request.POST.get("party") or None)
        return _post(request, create, "Breach recorded.", "komy-breaches")
    rows = [[link(f"/komy/breaches/{b.id}/", _dt(b.discovered_at)), b.discovery_route, _dt(b.odpc_deadline),
             _dt(b.odpc_notified_at)] for b in BreachRecord.objects.order_by("-discovered_at")]
    party_opts = [("", "-")] + [(str(p.id), p.organisation) for p in Party.objects.order_by("organisation")]
    return page(request, "Breach register", tables=[table("Breaches", ["Discovered", "Route", "ODPC by", "ODPC notified"], rows)],
                forms=[form("/komy/breaches/", "Record a report", [
                    field("route", "Discovery route", "select", [("party_report", "party report"),
                                                                 ("refused_access_alert", "refused-access alert"), ("other", "other")]),
                    field("party", "Reported by", "select", party_opts), field("summary", "What happened")])])


@komy_required
def breach_detail(request, breach_id):
    actor = request.actor
    back = f"/komy/breaches/{breach_id}/"
    if request.method == "POST":
        actions = {
            "revoke": lambda: breach_ops.revoke_reporter_sessions(actor, breach_id),
            "farmers": lambda: breach_ops.produce_farmer_list(actor, breach_id),
            "odpc": lambda: breach_ops.prepare_odpc_notice(actor, breach_id),
            "tell": lambda: breach_ops.tell_farmers(actor, breach_id),
            "notified": lambda: breach_ops.record_odpc_notified(actor, breach_id),
        }
        action = request.POST.get("action")
        if action in actions:
            return _post(request, actions[action], "Done.", back)
    b = BreachRecord.objects.get(id=breach_id)
    info = [["Route", b.discovery_route], ["Discovered", _dt(b.discovered_at)], ["Aware", _dt(b.aware_at)],
            ["ODPC deadline (72 hours)", _dt(b.odpc_deadline)], ["Sessions revoked", _dt(b.sessions_revoked_at)],
            ["Farmer list produced", f"{_dt(b.farmers_list_produced_at)} ({len(b.farmers_told)} farmers)"],
            ["Farmers told", _dt(b.farmers_told_at)], ["ODPC notice prepared", _dt(b.odpc_notice_prepared_at)],
            ["ODPC notified", _dt(b.odpc_notified_at)]]
    hidden = lambda v: field("action", "", "hidden", value=v)  # noqa: E731
    return page(request, "Breach", tables=[table("Entry", ["Step", "Time"], info)],
                text=[b.odpc_notice_text] if b.odpc_notice_text else [],
                forms=[form(back, "Revoke the reporter's sessions", [hidden("revoke")]),
                       form(back, "Produce list of farmers likely harmed", [hidden("farmers")]),
                       form(back, "Prepare ODPC notification", [hidden("odpc")]),
                       form(back, "Send SMS to farmers likely harmed", [hidden("tell")]),
                       form(back, "Record ODPC notified", [hidden("notified")])])


# ------------------------------------------------------------ SMS tips


@komy_required
def tips(request):
    """komy's tips: the send order, every tip's state, a new tip, and the
    order form (SLICE-003 TASK-001)."""
    from apps.academy import services as academy
    from apps.sms.catalogue import TIP_STOP_LINE

    from apps.academy import run as tip_run
    from apps.academy.models import TipSettings

    actor = request.actor
    if request.method == "POST":
        if request.POST.get("action") == "weekday":
            return _post(request, lambda: tip_run.set_weekday(actor, request.POST.get("weekday", "")),
                         "Tip weekday saved.", "komy-tips")
        if request.POST.get("action") == "order":
            ids = [t.strip() for t in request.POST.get("order", "").split(",") if t.strip()]
            codes = {str(t.id)[:8].upper(): t.id for t in academy.tips_for_komy(actor)}
            return _post(request, lambda: academy.set_order(actor, [codes.get(i.upper(), i) for i in ids]),
                         "Send order saved.", "komy-tips")
        return _post(request, lambda: academy.create_tip(actor, title=request.POST.get("title", ""),
                                                         text_en=request.POST.get("text_en", ""),
                                                         text_sw=request.POST.get("text_sw", "")),
                     "Tip saved. Open it to approve it.", "komy-tips")
    all_tips = academy.tips_for_komy(actor)
    rows = [[t.position or "-", link(f"/komy/tips/{t.id}/", f"{str(t.id)[:8].upper()} {t.title}"),
             "approved" if t.approved else "not approved",
             "sendable" if academy.sendable(t) else "not sendable"] for t in all_tips]
    text = [f"Every tip ends with: \"{TIP_STOP_LINE['en']}\" and, in Swahili, \"{TIP_STOP_LINE['sw']}\". "
            "Each language stays within 3 SMS. The same tips go to every farmer, in this order."]
    days = [(str(i), name) for i, name in enumerate(
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])]
    weekday = TipSettings.current().weekday
    text.append("Tips go out on " + (days[weekday][1] if weekday is not None else "no day yet (set one below)")
                + ", from 10:00 to 18:00 East Africa Time: at most one a week and 4 a month per farmer. "
                + ("The tips switch is on." if switches.pillar_on("sms_tips") else
                   "The tips switch is off, so nothing is sent (Feature switches)."))
    forms = [
        form("/komy/tips/", "Save tip weekday", [
            field("action", "", "hidden", value="weekday"),
            field("weekday", "Tip weekday", "select", days),
        ]),
        form("/komy/tips/", "Save send order", [
            field("action", "", "hidden", value="order"),
            field("order", "Tip codes in send order, separated by commas (e.g. 1A2B3C4D, 5E6F7A8B)",
                  value=", ".join(str(t.id)[:8].upper() for t in all_tips if t.position)),
        ]),
        form("/komy/tips/", "Save new tip", [
            field("title", "Title (only you see it)"),
            field("text_en", "English text", "textarea", value=TIP_STOP_LINE["en"]),
            field("text_sw", "Swahili text", "textarea", value=TIP_STOP_LINE["sw"]),
        ]),
    ]
    return page(request, "SMS learning tips", text=text,
                tables=[table("Tips", ["Order", "Tip", "Approval", "Send"], rows)], forms=forms)


@komy_required
def tip_detail(request, tip_id):
    from apps.academy import services as academy
    from apps.academy.models import AcademyContent

    actor = request.actor
    back = f"/komy/tips/{tip_id}/"
    if request.method == "POST":
        if request.POST.get("action") == "approve":
            return _post(request, lambda: academy.approve_tip(actor, tip_id,
                                                              rule_confirmed=request.POST.get("rule") == "yes"),
                         "Tip approved.", back)
        return _post(request, lambda: academy.edit_tip(actor, tip_id, title=request.POST.get("title"),
                                                       text_en=request.POST.get("text_en"),
                                                       text_sw=request.POST.get("text_sw")),
                     "Tip saved.", back)
    policy.require_komy(actor, "tip.view")
    tip = AcademyContent.objects.get(id=tip_id)
    problems = academy.form_problems(tip.text_en, tip.text_sw)
    text = [f"Code {str(tip.id)[:8].upper()}. " + ("Approved " + _dt(tip.approved_at) + "." if tip.approved
                                                  else "Not approved."),
            "Form check: " + (" ".join(problems) if problems else "both texts pass."),
            "Content rule: " + academy.CONTENT_RULE]
    forms = [
        form(back, "Save changes", [
            field("action", "", "hidden", value="edit"),
            field("title", "Title", value=tip.title),
            field("text_en", "English text", "textarea", value=tip.text_en),
            field("text_sw", "Swahili text", "textarea", value=tip.text_sw),
        ]),
        form(back, "Approve tip", [
            field("action", "", "hidden", value="approve"),
            field("rule", "I applied the content rule: " + academy.CONTENT_RULE, "checkbox"),
        ]),
    ]
    return page(request, tip.title, text=text, forms=forms)
