"""TASK-009 (T-020) AC1 and AC3: the "Farm planner" link and tab appear
only with the planner switch on, fit beside I-001's "Learn" entries, and
leave the shared pages as they were; with the switch off (its default, and
the value under production settings) nothing of the planner shows and
every planner address answers one not-available page.

Base-sha's line 136 of templates/web/landing.html and its menu entries are
carried below as literals, as tests/test_content_learn_links.py carries
its lists, so nothing here needs git history. The I-001 tests are
imported read-only for their helpers. Made-up data only (CON-004).
"""
import os
import re
import subprocess
import sys
import traceback
from pathlib import Path

import pytest
from django.core.handlers.wsgi import WSGIRequest
from django.test import Client

from apps.core import jobs, policy
from apps.core.models import JobRun
from apps.planner import standin, wording
from apps.planner.models import InvalidInputCount, OutcomeCount, Plan
from tests.planner_plan_fixtures import case_by_name
from tests.test_content_backoffice import komy_client
from tests.test_content_learn_links import EXPECTED_MENUS, SECTION_LINKS, menu_entries, nav_blocks
from tests.test_planner_cookieless import _offending, read_spy  # noqa: F401
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
VALUES = case_by_name("fr002_example")

FRONT_LINK = ("/planner/sw/", "Farm planner")
FRONT_LINK_HTML = '<a class="lp-planner" href="/planner/sw/">Farm planner</a>'
TABS = {"komy": ("/komy/planner/", "Planner"), "helper": ("/planner/sw/", "Planner"),
        "supplier": ("/planner/sw/", "Planner"), "pickup": ("/planner/sw/", "Planner")}

# Base-sha's line 136 of templates/web/landing.html, byte for byte, and the
# one insertion I-002 makes in it (Q-104): the tag that renders the link,
# immediately before the closing </nav>, no line break.
BASE_LINE_136 = ('<nav aria-label="Sections"><a href="#how">How it works</a><a href="#services">Services</a>'
                 '<a href="#farmers">For farmers</a><a href="#data">Your data</a>'
                 '<a class="lp-learn" href="/learn/sw/">Learn</a></nav>')
INSERTION = "{% planner_front_link %}"
CLOSE = "</nav>"


@pytest.fixture
def switch_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True


@pytest.fixture
def switch_off(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = False


@pytest.fixture(autouse=True)
def clean_standin():
    standin.reset()
    yield
    standin.reset()


def role_clients(world):
    """Each role signed in; komy after the second factor."""
    return {
        "komy": komy_client(Client(), world.komy),
        "helper": signed_in_client(Client(), world.helper, "helper"),
        "supplier": signed_in_client(Client(), world.supplier1, "supplier"),
        "pickup": signed_in_client(Client(), world.agrovet1, "pickup"),
    }


def section_bar(page):
    bar = re.search(r'<nav aria-label="Sections">(.*?)</nav>', page, re.S)
    assert bar, "the section bar renders"
    return bar.group(1), re.findall(r'<a(?: class="[^"]*")? href="([^"]+)"[^>]*>([^<]+)</a>', bar.group(1))


# ---------------------------------------------------------------- AC1

def test_ac1_front_page_bar_lists_the_existing_entries_then_farm_planner(switch_on, client):
    page = client.get("/").content.decode()
    inner, entries = section_bar(page)
    assert entries == SECTION_LINKS + [FRONT_LINK]
    assert inner.endswith(FRONT_LINK_HTML)
    assert page.count('class="lp-learn"') == 1
    assert 'lp-learn" href="/planner/sw/"' not in page


def test_ac1_following_the_front_page_link_with_no_session_answers_200(switch_on, client):
    response = client.get(FRONT_LINK[0])
    assert response.status_code == 200
    assert wording.text("page_title", "sw") in response.content.decode()


def test_ac1_every_role_menu_lists_its_entries_then_learn_then_the_planner_tab(switch_on, world):
    for role, role_client in role_clients(world).items():
        page = role_client.get("/komy/" if role == "komy" else "/").content.decode()
        for placement in nav_blocks(page):
            assert menu_entries(placement) == EXPECTED_MENUS[role] + [TABS[role]], role
        assert 'class="lp-learn"' not in page


def test_ac1_following_each_tab_reaches_its_page_with_status_200(switch_on, world, client):
    assert client.get("/planner/sw/").status_code == 200  # no session
    for role, role_client in role_clients(world).items():
        assert role_client.get(TABS[role][0]).status_code == 200, role
    # komy's tab needs komy: no session goes to sign in
    assert Client().get("/komy/planner/").status_code == 302


def test_ac1_the_tab_is_marked_current_on_its_own_page(switch_on, world):
    page = komy_client(Client(), world.komy).get("/komy/planner/").content.decode()
    assert '<a href="/komy/planner/" aria-current="page">' in page


def test_ac1_line_136_is_base_sha_line_136_with_one_insertion_before_the_closing_nav():
    lines = (ROOT / "templates/web/landing.html").read_text(encoding="utf-8").split("\n")
    [line] = [candidate for candidate in lines if candidate.startswith('<nav aria-label="Sections">')]
    assert "\n" not in line and "\r" not in line
    assert line.count(INSERTION) == 1
    assert line.endswith(INSERTION + CLOSE)
    assert line.replace(INSERTION, "") == BASE_LINE_136


def test_ac1_the_front_link_has_its_own_display_rule_and_i001_rules_stay():
    text = (ROOT / "templates/web/landing.html").read_text(encoding="utf-8")
    assert "@media (max-width:859.98px){.lp-top nav a.lp-planner{display:inline}}" in text
    assert ("@media (max-width:859.98px){.lp-top nav{display:flex}"
            ".lp-top nav a:not(.lp-learn){display:none}}") in text
    assert "lp-planner" not in "".join(
        line for line in text.split("\n") if "lp-learn" in line and "@media" in line)


def test_ac1_the_planner_wording_has_both_languages_for_the_new_entries():
    for key in ("front_link", "tab_label", "komy_title"):
        assert wording.text(key, "en") and wording.text(key, "sw")
    assert wording.text("front_link", "en") == "Farm planner"


# ---------------------------------------------------------------- AC3

def test_ac3_with_the_switch_off_the_front_page_and_every_menu_show_no_planner(switch_off, world, client):
    page = client.get("/").content.decode()
    inner, entries = section_bar(page)
    assert entries == SECTION_LINKS
    assert "Farm planner" not in page and "lp-planner\" href" not in page and "/planner/" not in page
    for role, role_client in role_clients(world).items():
        body = role_client.get("/komy/" if role == "komy" else "/").content.decode()
        for placement in nav_blocks(body):
            assert menu_entries(placement) == EXPECTED_MENUS[role], role
            assert "/planner/" not in placement
    # the front page is the switched-on page with the link and the marker taken out
    switched_off = client.get("/").content.decode()
    from django.test import override_settings

    with override_settings(PLANNER_PUBLIC=True):
        switched_on = Client().get("/").content.decode()
    def fixed(html):  # the form's CSRF value differs on every render
        return re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]+', r"\1X", html)

    marker = '<span class="pl-marker" hidden style="display:none"></span>'
    assert fixed(switched_on.replace(FRONT_LINK_HTML, "").replace(marker, "")) == fixed(switched_off)


def _spy_request_reads(monkeypatch):
    """Records a read of the request's body, its form data or its cookies
    from the planner's own code (the shared middleware runs before the
    view and is not counted)."""
    reads = []

    def watch(name, original):
        def getter(self):
            if any("apps/planner" in frame.filename for frame in traceback.extract_stack()):
                reads.append(name)
            return original(self)
        return getter

    real_cookies = WSGIRequest.COOKIES.func
    monkeypatch.setattr(WSGIRequest, "COOKIES", property(watch("COOKIES", real_cookies)))
    monkeypatch.setattr(WSGIRequest, "body", property(watch("body", WSGIRequest.body.fget)))
    real_load = WSGIRequest._load_post_and_files

    def load(self):
        if any("apps/planner" in frame.filename for frame in traceback.extract_stack()):
            reads.append("POST")
        return real_load(self)

    monkeypatch.setattr(WSGIRequest, "_load_post_and_files", load)
    return reads


def _planner_rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def test_ac3_every_planner_address_answers_the_same_page_and_nothing_is_read_counted_or_requested(
        settings, monkeypatch, world, read_spy):  # noqa: F811
    token = "ab" * 32
    settings.PLANNER_PUBLIC = True
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    first = Client().get("/planner/en/").content.decode()
    form_token = re.search(r'name="form_token" value="([0-9a-f]{64})"', first).group(1)
    Client().post("/planner/en/submit/", {**VALUES, "form_token": form_token})
    assert _planner_rows() == 1
    standin.reset()
    counts_before = (list(OutcomeCount.objects.values()), list(InvalidInputCount.objects.values()))
    rows_before = _planner_rows()
    settings.PLANNER_PUBLIC = False
    reads = _spy_request_reads(monkeypatch)
    paths = ["/planner/", "/planner/en/", "/planner/sw/", "/planner/en/submit/", "/planner/sw/submit/",
             f"/planner/en/p/{form_token}/", f"/planner/sw/p/{token}/", "/planner/en/open/", "/planner/sw/open/",
             "/planner/en/help/", "/planner/sw/help/", "/planner/zz/x/y", "/planner/en/p/"]
    pages = set()
    clients = [Client(), signed_in_client(Client(), world.helper, "helper")]
    for visitor in clients:
        for method in ("get", "post"):
            for path in paths:
                data = {**VALUES, "form_token": form_token} if method == "post" else {}
                response = getattr(visitor, method)(path, data) if data else getattr(visitor, method)(path)
                assert response.status_code == 200, (method, path)
                pages.add(response.content)
    assert len(pages) == 1
    assert wording.text("not_available_text", "en").encode() in next(iter(pages))
    assert (list(OutcomeCount.objects.values()), list(InvalidInputCount.objects.values())) == counts_before
    assert _planner_rows() == rows_before
    assert standin.requests() == [] and standin.count() == 0
    assert reads == []
    assert _offending(read_spy) == []


def test_ac3_slash_planner_without_a_trailing_slash_is_recorded_for_the_evidence(switch_off):
    response = Client().get("/planner")
    print("EVIDENCE /planner ->", response.status_code, response.headers.get("Location", ""))
    follow = Client().get(response.headers["Location"]) if response.status_code in (301, 302) else response
    assert follow.status_code == 200
    assert wording.text("not_available_text", "en") in follow.content.decode()


def test_ac3_komys_planner_page_stays_available_with_the_switch_off(switch_off, world):
    response = komy_client(Client(), world.komy).get("/komy/planner/")
    assert response.status_code == 200
    assert wording.text("komy_title", "en") in response.content.decode()


def test_ac3_the_hourly_job_runs_and_writes_its_run_row_with_the_switch_off(switch_off):
    assert jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}
    run = JobRun.objects.get(job="planner_sweep")
    assert run.ok and run.finished_at is not None


def test_ac3_the_default_is_off_with_no_setting_and_no_environment_value(settings, monkeypatch):
    from apps.planner import views

    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    if hasattr(settings, "PLANNER_PUBLIC"):
        del settings.PLANNER_PUBLIC
    assert views.public_on() is False
    assert "Farm planner" not in Client().get("/").content.decode()


PRODUCTION = (
    "import django; django.setup(); from django.conf import settings as s; "
    "from apps.planner import views; from django.test import Client; "
    "r = Client().get('/planner/en/', secure=True, HTTP_HOST='test.example.org'); "
    "print(s.ENVIRONMENT, views.public_on(), r.status_code, "
    "'not available' in r.content.decode().lower())"
)


def test_ac3_under_production_settings_the_switch_is_off_and_a_planner_address_is_not_available():
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("NAKURU_PLANNER") and key != "PLANNER_PUBLIC"}
    env.update({
        "DJANGO_SETTINGS_MODULE": "config.settings.production", "NAKURU_PROCESS": "web",
        "NAKURU_ENV_FILE": "/nonexistent", "NAKURU_SECRET_KEY": "made-up-test-key",
        "NAKURU_ALLOWED_HOSTS": "test.example.org", "NAKURU_SMS_ADAPTER": "apps.sms.madeup.Adapter",
        "NAKURU_LEDGER_ADAPTER": "apps.ledger.madeup.Adapter",
        "NAKURU_SMS_WEBHOOK_ALLOWED_IPS": "203.0.113.9"})
    proc = subprocess.run([sys.executable, "-c", PRODUCTION], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert proc.stdout.strip().splitlines()[-1] == "production False 200 True"
