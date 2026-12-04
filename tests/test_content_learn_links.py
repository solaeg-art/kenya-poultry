"""T-006: readers and signed-in roles find "Learn" (packet TASK-005).
Synthetic data only (CON-004): no content rows are needed here; the tests
use the existing fixtures and helpers by importing them, never editing
them (the protected test files are imported read-only).

AC1: the front page's section bar shows a "Learn" link to /learn/sw/
beside the four existing section links, and following it with no session
returns the Swahili reader root (200, no sign-in prompt). AC2: every
signed-in role's menu (komy after the second factor, helper, supplier,
pickup agrovet) shows the new tab opening /learn/sw/, in both menu
placements, with every existing entry's label, address and order
unchanged (asserted against the Base-sha entry lists written below).
Plus the narrow-screen display rule: present, and scoped to the one
link, with the Base-sha bar rules unchanged.
"""
import re

import pytest

from apps.content import wording
from tests.test_content_backoffice import komy_client
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

LEARN_HREF = "/learn/sw/"

# The section bar's links at Base-sha, in their order, plus the new one
# as the last entry (the four existing links keep their Base-sha order).
SECTION_LINKS = [
    ("#how", "How it works"),
    ("#services", "Services"),
    ("#farmers", "For farmers"),
    ("#data", "Your data"),
    (LEARN_HREF, "Learn"),
]

# The main-menu entries per role at Base-sha (label, address), in order;
# the new tab joins as the last entry of each role's list.
BASE_MENUS = {
    "komy": [("/komy/", "Back office"), ("/komy/farmers/", "Farmers"),
             ("/komy/orders/", "Orders"), ("/komy/requests/", "Requests"),
             ("/komy/report/", "Report")],
    "helper": [("/", "Home"), ("/farmers/", "Farmers"), ("/orders/", "Orders"),
               ("/problems/", "Problems"), ("/support/", "Support")],
    "supplier": [("/", "Home"), ("/orders/", "Orders"), ("/prices/", "Prices"),
                 ("/problems/", "Problems")],
    "pickup": [("/", "Home"), ("/orders/", "Deliveries")],
}
EXPECTED_MENUS = {role: entries + [(LEARN_HREF, "Learn")]
                  for role, entries in BASE_MENUS.items()}

# The Base-sha bar rules that must stay in the page's own style block.
BASE_BAR_RULES = [
    ".lp-top nav{display:none;gap:1.75rem}",
    "@media (min-width:860px){.lp-top nav{display:flex}}",
]
# The new rule: below 860px only the one Learn link shows.
NARROW_RULE = ("@media (max-width:859.98px){.lp-top nav{display:flex}"
               ".lp-top nav a:not(.lp-learn){display:none}}")
# The owner's S4 rule, updated by T-007 (F-019): at 420px and below the
# top bar tightens — smaller side padding and wrap gap, a tighter brand
# gap, and a slightly smaller Sign in button — so the bar fits from 320px
# up with the Learn link (spacing and sizes only; nothing hidden).
PHONE_BAR_RULE = ("@media (max-width:420px){.lp-top .wrap{gap:.35rem;"
                  "padding:0 .375rem}.lp-top .brand{gap:.25rem}"
                  ".lp-top .btn{padding:.45rem .55rem;font-size:.8rem}}")


def menu_entries(nav_html):
    """The (href, label) pairs of a nav block, in document order."""
    return re.findall(r'<a href="([^"]+)"(?: aria-current="page")?>'
                      r"<svg[^>]*>.*?</svg>([^<]+)</a>", nav_html, re.S)


def nav_blocks(page):
    """The two main-menu placements of a page carrying the menu."""
    tabs = re.search(r'<nav class="tabs"[^>]*>(.*?)</nav>', page, re.S)
    bar = re.search(r'<nav class="bnav"[^>]*>(.*?)</nav>', page, re.S)
    assert tabs and bar, "both menu placements render"
    return tabs.group(1), bar.group(1)


# ------------------------------------------------------------------- AC1


def test_ac1_front_page_section_bar_shows_the_learn_link(client):
    page = client.get("/").content.decode()
    bar = re.search(r'<nav aria-label="Sections">(.*?)</nav>', page, re.S)
    assert bar, "the section bar renders"
    entries = re.findall(r'<a(?: class="[^"]*")? href="([^"]+)"[^>]*>([^<]+)</a>',
                         bar.group(1))
    assert entries == SECTION_LINKS
    assert f'<a class="lp-learn" href="{LEARN_HREF}">Learn</a>' in bar.group(1)


def test_ac1_following_the_learn_link_with_no_session_reaches_the_swahili_root(client):
    response = client.get(LEARN_HREF)
    assert response.status_code == 200
    body = response.content.decode()
    assert wording.CATALOGUE["heading"]["sw"] in body
    assert 'href="/learn/sw/privacy/"' in body
    assert "/signin/" not in body  # no sign-in redirect or prompt


# ------------------------------------------------------------------- AC2


def test_ac2_every_role_menu_shows_the_learn_tab_last_with_base_entries_unchanged(world, client):
    cases = [
        ("komy", lambda: komy_client(client, world.komy).get("/komy/").content.decode()),
        ("helper", lambda: signed_in_client(client, world.helper, "helper")
            .get("/").content.decode()),
        ("supplier", lambda: signed_in_client(client, world.supplier1, "supplier")
            .get("/").content.decode()),
        ("pickup", lambda: signed_in_client(client, world.agrovet1, "pickup")
            .get("/").content.decode()),
    ]
    for role, page_of in cases:
        page = page_of()
        tabs, bar = nav_blocks(page)
        expected = EXPECTED_MENUS[role]
        assert menu_entries(tabs) == expected, role
        assert menu_entries(bar) == expected, role
        assert f'<a href="{LEARN_HREF}"' in page and ">Learn</a>" in page, role


def test_ac2_the_learn_tab_opens_the_swahili_reader_root_for_every_role(world, client):
    cases = [
        ("komy", lambda: komy_client(client, world.komy)),
        ("helper", lambda: signed_in_client(client, world.helper, "helper")),
        ("supplier", lambda: signed_in_client(client, world.supplier1, "supplier")),
        ("pickup", lambda: signed_in_client(client, world.agrovet1, "pickup")),
    ]
    for role, client_of in cases:
        response = client_of().get(LEARN_HREF)
        assert response.status_code == 200, role
        body = response.content.decode()
        assert wording.CATALOGUE["heading"]["sw"] in body, role
        assert "/signin/" not in body, role


# ------------------------------------------------- narrow-screen rule


def test_the_narrow_screen_rule_is_present_and_scoped_to_the_one_link(client):
    page = client.get("/").content.decode()
    for rule in BASE_BAR_RULES + [NARROW_RULE]:
        assert rule in page, rule
    # Exactly one link carries the class: the Learn link.
    assert page.count('class="lp-learn"') == 1
    assert '<a class="lp-learn" href="/learn/sw/">Learn</a>' in page
    # The four existing section links do not carry it.
    for href, _label in SECTION_LINKS[:-1]:
        assert f'<a class="lp-learn" href="{href}"' not in page, href


def test_the_phone_bar_rule_is_present_and_scoped_to_the_top_bar(client):
    """The owner's S4 rule (AC7 fix, updated by T-007): one narrow-screen
    rule tightens the top bar's spacing and slightly shrinks the Sign in
    button at 420px and below; nothing else changes."""
    page = client.get("/").content.decode()
    assert PHONE_BAR_RULE in page
    # The Base-sha gap stays for every other width.
    assert ".lp-top .wrap{display:flex;align-items:center;gap:2rem;height:64px}" in page
    # The rule touches only the top bar: no selector outside .lp-top and
    # no other declaration appears inside its media query.
    inner = PHONE_BAR_RULE[PHONE_BAR_RULE.index("{") + 1:-1]
    assert inner == (".lp-top .wrap{gap:.35rem;padding:0 .375rem}"
                     ".lp-top .brand{gap:.25rem}"
                     ".lp-top .btn{padding:.45rem .55rem;font-size:.8rem}")
