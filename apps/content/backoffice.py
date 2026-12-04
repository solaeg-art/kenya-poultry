"""komy's content back office (packet TASK-002): the list, the create and
edit form with the plain-language list of light marks, and the preview per
language. Packet TASK-003 adds the approval page with the rules, limits,
supplier names, page weight and both rendered pages, the approve action
and the withdraw action. komy reaches these pages by a saved bookmark
under /komy/content/ (Q-077); no link is added to komy's back-office home
or any other existing page, and links between these pages only.

komy-only through the existing sign-in and second factor: the existing
komy_required decorator sends a visitor with no session to sign in, refuses
other roles with an access-log row through the policy module, and sends
komy to the authenticator step before the second factor. The service
functions apply policy.require_komy again inside every change.
"""
from django.contrib import messages
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.utils.safestring import mark_safe

from apps.content import approval
from apps.content import render as render_marks
from apps.content import services
from apps.content.models import WrittenItem
from apps.core import clock
from apps.web import backoffice as bo
from apps.web.decorators import komy_required

LANGUAGES = ("en", "sw")

# The plain-language list of the light marks, with one example each, shown
# on the create and edit pages in English (owner decision 2026-12-03).
MARKS_HELP = (
    "How to write: each line of normal text becomes one paragraph. "
    'A line starting with "# " is a heading, for example: # Weekly report. '
    'A line starting with "## " is a smaller heading, for example: ## Week 2. '
    'A line starting with "- " is a bullet list item, for example: - 200 chicks arrived. '
    "A link is written [label](address), for example: [Our site](https://example.org/). "
    "Only http and https addresses become links; everything else stays plain text, "
    "so nothing you write can add a script, picture or form to the page."
)


def _dt(value):
    return value.astimezone(clock.EAT).strftime("%Y-%m-%d %H:%M") if value else "-"


def _fields(item=None, data=None):
    """The form's fields, filled from the saved item or, after a refused
    save, from what komy typed. The placement is shown back only when it
    is one of the two choices; anything else typed there falls back to the
    saved item's placement, or the default for a new item, so the form
    never shows a placement komy could not have chosen."""

    def value(name, default=""):
        if data is not None:
            return data.get(name, default)
        return getattr(item, name, default) if item is not None else default

    placement = value("placement", WrittenItem.PLACEMENT_BLOG)
    if placement not in (WrittenItem.PLACEMENT_BLOG, WrittenItem.PLACEMENT_ACADEMY):
        placement = getattr(item, "placement", WrittenItem.PLACEMENT_BLOG) if item is not None \
            else WrittenItem.PLACEMENT_BLOG
    return [
        bo.field("placement", "Where it appears", "select", WrittenItem.PLACEMENTS, placement),
        bo.field("title_en", "Title (English)", value=value("title_en")),
        bo.field("title_sw", "Title (Swahili)", value=value("title_sw")),
        bo.field("text_en", "Text (English)", "textarea", value=value("text_en")),
        bo.field("text_sw", "Text (Swahili)", "textarea", value=value("text_sw")),
    ]


def _form_page(request, title, action, item=None, data=None):
    """The create/edit form. It renders from this module's own template
    (review F-8): the shared komy page's select cannot mark a stored
    choice selected, and that shared template is outside this task's
    scope. Same fields, labels and messages; the select marks the current
    placement selected. The edit page links to the item's approval page
    (owner's answer to open question 5); the link is one of this back
    office's own pages, built here because the template renders the text
    list as given."""
    text = [MARKS_HELP]
    if item is not None:
        text.append(mark_safe(f'<a href="/komy/content/{item.id}/approve/">Approve this item</a>'))
    return render(request, "content/item_form.html", {
        "title": title,
        "text": text,
        "form": bo.form(action, "Save draft", _fields(item, data)),
    })


def _save(request, actor, item):
    """Create or edit from the form's POST, then show the list; a refused
    save re-shows the form with what komy typed and the reason."""
    data = request.POST
    values = dict(placement=data.get("placement", ""), title_en=data.get("title_en", ""),
                  title_sw=data.get("title_sw", ""), text_en=data.get("text_en", ""),
                  text_sw=data.get("text_sw", ""))
    try:
        if item is None:
            services.create_item(actor, **values)
        else:
            services.edit_item(actor, item.id, **values)
    except services.ItemRefused as exc:
        messages.error(request, str(exc))
        action = "/komy/content/new/" if item is None else f"/komy/content/{item.id}/"
        return _form_page(request, "New item" if item is None else "Edit item", action, item, data)
    messages.success(request, "Draft saved.")
    return redirect("content-backoffice-list")


@komy_required
def item_list(request):
    """The written-items list (packet TASK-010). The same data, decorator
    and policy check as at the base (ADR-001); it renders from this
    module's own template so the list can show as cards on phone widths
    and as the base's table from 800 px up, the width from which the
    eight-column table fits wholly on screen (at 768 px it reached
    x 774, T-008 Run 3). The table's rows are built exactly as at the
    base, so the wide layout keeps the same headings, columns, order,
    texts and addresses."""
    actor = request.actor
    items = services.items_for_komy(actor)
    rows = [[bo.link(f"/komy/content/{i.id}/", i.title_en), i.get_placement_display(),
             approval.item_state(i),
             _dt(i.created_at), _dt(i.updated_at),
             bo.link(f"/komy/content/{i.id}/approve/", "Approve"),
             bo.link(f"/komy/content/{i.id}/preview/en/", "English"),
             bo.link(f"/komy/content/{i.id}/preview/sw/", "Swahili")] for i in items]
    cards = [{"title": i.title_en, "edit": f"/komy/content/{i.id}/",
              "placement": i.get_placement_display(), "state": approval.item_state(i),
              "created": _dt(i.created_at), "changed": _dt(i.updated_at),
              "approve": f"/komy/content/{i.id}/approve/",
              "preview_en": f"/komy/content/{i.id}/preview/en/",
              "preview_sw": f"/komy/content/{i.id}/preview/sw/"} for i in items]
    return render(request, "content/item_list.html", {
        "title": "Content",
        "new": bo.link("/komy/content/new/", "Write a new item"),
        "table": bo.table("Written items", ["Item", "Placement", "State", "Created", "Changed",
                                            "Approval", "Preview (English)", "Preview (Swahili)"], rows),
        "items": cards,
    })


@komy_required
def item_new(request):
    actor = request.actor
    if request.method == "POST":
        return _save(request, actor, None)
    return _form_page(request, "New item", "/komy/content/new/")


@komy_required
def item_edit(request, item_id):
    actor = request.actor
    try:
        item = services.item_for_komy(actor, item_id)
    except WrittenItem.DoesNotExist:
        raise Http404
    if request.method == "POST":
        return _save(request, actor, item)
    return _form_page(request, "Edit item", f"/komy/content/{item_id}/", item)


@komy_required
def item_preview(request, item_id, lang):
    """What readers will see in one language. The renderer has already
    escaped everything; its output is marked safe only here."""
    if lang not in LANGUAGES:
        raise Http404
    actor = request.actor
    try:
        item = services.item_for_komy(actor, item_id)
    except WrittenItem.DoesNotExist:
        raise Http404
    return render(request, "content/preview.html", {
        "title": item.title(lang),
        "lang": lang,
        "placement": item.get_placement_display(),
        "rendered": render_marks.render_text(item.text(lang)),
    })


# ------------------------------------------------- packet TASK-003: approve


@komy_required
def item_approval(request, item_id):
    """The approval page (GET): the content rule word for word, the two
    limits, the current supplier names, the page weight per language and
    the rendered page in both languages, with the four confirmations and
    the carried fingerprint. The approve action (POST) approves exactly
    the version shown; a refused approval re-shows the page with the
    reason and writes nothing."""
    actor = request.actor
    if request.method == "POST":
        try:
            approval.approve(
                actor, item_id,
                rule_confirmed=request.POST.get("rule_applied") == "yes",
                no_building_measurements=request.POST.get("no_building") == "yes",
                no_group_buying_supplier=request.POST.get("no_supplier") == "yes",
                people_agreed=request.POST.get("people_agreed") == "yes",
                fingerprint=request.POST.get("fingerprint", ""),
            )
        except approval.ApprovalRefused as exc:
            messages.error(request, str(exc))
        except WrittenItem.DoesNotExist:
            raise Http404
        else:
            messages.success(request, "Item approved. It is public on every copy at once.")
            return redirect("content-backoffice-approval", item_id=item_id)
    try:
        page = approval.approval_page(actor, item_id)
    except WrittenItem.DoesNotExist:
        raise Http404
    return render(request, "content/approval.html", page)


@komy_required
def item_withdraw(request, item_id):
    """The withdraw action (POST only; a GET is refused with 405). komy
    takes a published item off the public pages on the next request; the
    item row is kept for the record."""
    actor = request.actor
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    try:
        approval.withdraw(actor, item_id)
    except approval.ApprovalRefused as exc:
        messages.error(request, str(exc))
    except WrittenItem.DoesNotExist:
        raise Http404
    else:
        messages.success(request, "Item withdrawn. It is off the public pages on the next request.")
    return redirect("content-backoffice-approval", item_id=item_id)
