"""How the shared pages ask the planner whether its switch is on (TASK-009).

The front page and the signed-in menu are shared templates, and their
view and the settings base file cannot change, so they call these two
tags. Each tag asks the planner's one reader of the switch
(`apps.planner.views.public_on`) and renders a small partial from
templates/planner/, or nothing at all when the switch is off. Nothing
here reads `request.user` or the session; the menu tab only reads the
request path, as the platform's own `current` tag does, to mark itself.
"""
from django import template

from apps.planner import views, wording
from apps.web.templatetags import ui

register = template.Library()

FRONT_ADDRESS = "/planner/sw/"


@register.inclusion_tag("planner/_front_link.html")
def planner_front_link():
    """The front page's "Farm planner" link (switch on only)."""
    return {"on": views.public_on(), "href": FRONT_ADDRESS,
            "label": wording.text("front_link", "en")}


@register.inclusion_tag("planner/_tab.html", takes_context=True)
def planner_tab(context, href):
    """One role's menu tab (switch on only); the shared pages are English."""
    return {"on": views.public_on(), "href": href,
            "label": wording.text("tab_label", "en"),
            "current": ui.current(context, href)}


@register.inclusion_tag("planner/_marker.html")
def planner_marker():
    """The hidden marker the two limited fit blocks of the shared styles
    select through (ADR-015 v005); rendered only with the switch on."""
    return {"on": views.public_on()}
