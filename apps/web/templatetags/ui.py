"""Presentation helpers for the party pages and the back office: plain
labels and badge tones for states, friendly field labels, and progress
percentages. Presentation only: no data access."""
from decimal import Decimal, InvalidOperation

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

STATES = {
    # state: (label, tone)
    "draft": ("Draft", "muted"),
    "held": ("Held: price above reference", "bad"),
    "open": ("Open for joining", "info"),
    "going_ahead": ("Going ahead", "ok"),
    "did_not_go_ahead": ("Did not go ahead", "warn"),
    "cancelled": ("Cancelled", "muted"),
    "delivered": ("Delivered", "ok"),
    "joined": ("Joined", "info"),
    "left": ("Left", "muted"),
    "dropped_out": ("Dropped out", "warn"),
    "registered": ("Registered", "ok"),
    "pending": ("Waiting for SMS reply", "warn"),
    "pending_acceptance": ("Waiting for SMS reply", "warn"),
    "collected": ("Collected", "ok"),
    "not_collected": ("Not collected", "warn"),
    "taken_back": ("Taken back", "ok"),
    "no_outcome_yet": ("No outcome yet", "warn"),
    "reached": ("Reached", "ok"),
    "not_reached": ("Not reached", "warn"),
    "collected_later": ("Collected later", "ok"),
    "collected_no_call_needed": ("Collected, no call needed", "ok"),
    "not_collected_take_back_unconfirmed": ("Not collected, take-back unconfirmed", "bad"),
    "late": ("Late", "warn"),
    "wrong_item": ("Wrong item", "bad"),
}

FIELDS = {
    "name": "Name", "phone": "Phone", "group": "Group", "language": "Language", "status": "Status",
    "county": "County", "location": "Location", "segment": "Segment", "flock_size": "Birds per cycle",
}

LANGUAGES = {"en": "English", "sw": "Kiswahili"}


@register.filter
def state_label(value):
    value = "" if value is None else str(value)
    return STATES.get(value, (value.replace("_", " ").capitalize(), "muted"))[0]


@register.filter
def state_tone(value):
    return STATES.get("" if value is None else str(value), ("", "muted"))[1]


PROBLEMS = {"late": "late delivery", "short": "short quantity", "wrong_item": "wrong item",
            "dead_chicks": "dead chicks", "sick_chicks": "sick chicks"}


@register.filter
def problem_label(value):
    return PROBLEMS.get(value, value)


@register.filter
def field_label(key):
    return FIELDS.get(key, str(key).replace("_", " ").capitalize())


@register.filter
def language_name(code):
    return LANGUAGES.get(code, code)


@register.filter
def pct(part, whole):
    """Whole-number percentage of part in whole, capped at 100."""
    try:
        part, whole = Decimal(str(part or 0)), Decimal(str(whole or 0))
    except InvalidOperation:
        return 0
    if whole <= 0:
        return 0
    return int(min(Decimal(100), part * 100 / whole))


@register.filter
def initials(name):
    words = [w for w in str(name or "").split() if w[:1].isalpha()]
    return "".join(w[0] for w in words[-2:]).upper() or "?"


@register.filter
def kes(value):
    try:
        return f"{Decimal(str(value)):,.2f}"
    except (InvalidOperation, TypeError, ValueError):
        return value


@register.simple_tag(takes_context=True)
def current(context, href):
    """aria-current for the navigation item of the page being shown."""
    request = context.get("request")
    path = getattr(request, "path", "")
    root = href in ("/", "/komy/")
    hit = path == href if root else path.startswith(href)
    return mark_safe(' aria-current="page"') if hit else ""


_ICONS = {
    "home": '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "people": '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5"/><circle cx="17.5" cy="9" r="2.5"/><path d="M16 14.6c2.9.2 5 2.2 5 5.4"/>',
    "cart": '<path d="M3 4h2l2.2 11h11L21 7H6.2"/><circle cx="9" cy="19.5" r="1.4"/><circle cx="17" cy="19.5" r="1.4"/>',
    "alert": '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4.5M12 17.4v.1"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.5a2.5 2.5 0 1 1 3.4 2.3c-.7.3-1 .8-1 1.5v.4M12 17v.1"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8" r="1.3"/>',
    "truck": '<path d="M2 6h12v10H2zM14 10h4l3 3v3h-7z"/><circle cx="6" cy="18" r="1.8"/><circle cx="17" cy="18" r="1.8"/>',
    "grid": '<rect x="3" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5"/>',
    "doc": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "chev": '<path d="M9 5l7 7-7 7"/>',
    "switch": '<rect x="2.5" y="7" width="19" height="10" rx="5"/><circle cx="16.5" cy="12" r="3"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "bird": '<path d="M5 14c0-4 3-7 7-7 2 0 3-2 5-2l2 2-2 1c1 4-2 9-8 9H5z"/><path d="M9 18l-1 3M13 18l1 3"/>',
}


@register.simple_tag
def icon(name):
    return mark_safe(
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{_ICONS.get(name, "")}</svg>'
    )
