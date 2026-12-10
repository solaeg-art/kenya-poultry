"""T-032: farmer-facing words say "the platform" (Swahili "jukwaa"), not
"komy"; the one controller line stays; the changed consent wording is a new
notice version and past acceptances stay on the unchanged v1.0. Synthetic
data only."""
import importlib
import pathlib
import re

import pytest
from django.apps import apps as django_apps

from apps.core import policy
from apps.farmers.models import NoticeAcceptance, NoticeVersion
from apps.sms import catalogue, segments
from apps.sms import standin as sms
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Farmer, helper, supplier and agrovet pages. Back-office (komy_*.html) pages
# are staff-only and stay out of this list.
PAGES = ["landing", "signin", "home", "support", "problem_list", "order_detail", "register"]

# The one responsible-person line, kept until komy gives the real name.
CONTROLLER_LANDING = "komy keeps the records."
CONTROLLER_SMS = ("komy keeps your records.", "komy anahifadhi rekodi zako.")


def visible_text(name):
    html = (ROOT / "templates" / "web" / f"{name}.html").read_text()
    html = re.sub(r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}", " ", html, flags=re.S)
    html = re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)  # tags carry hrefs and class names, not words


def test_pages_say_the_platform_and_keep_only_the_controller_line():
    for name in PAGES:
        text = visible_text(name).replace(CONTROLLER_LANDING, "")
        assert not re.search(r"\bkomy\b", text, re.I), name
    assert CONTROLLER_LANDING in visible_text("landing")
    for name in ("landing", "signin"):
        assert "pickup agrovets and the platform team" in visible_text(name)
    assert "Support from the platform" in visible_text("landing")


def test_messages_in_code_say_the_platform():
    assert "Support request sent to the platform." in (ROOT / "apps/web/views.py").read_text()
    assert "ask the platform to record this mark" in (ROOT / "apps/orders/evening.py").read_text()


def test_sms_catalogue_says_the_platform_in_both_languages():
    values = {**catalogue.SAMPLE}
    bodies = [catalogue.ROLE_LINE[lang] for lang in ("en", "sw")]
    bodies += [catalogue.ROLE_STATEMENT[lang] for lang in ("en", "sw")]
    for template_id, t in catalogue.TEMPLATES.items():
        for lang in ("en", "sw"):
            body = catalogue.render(template_id, lang, values)
            bodies.append(body)
            assert segments.count(body) <= 3, (template_id, lang)
    for body in bodies:
        for allowed in CONTROLLER_SMS:
            body = body.replace(allowed, "")
        assert not re.search(r"\bkomy\b", body, re.I), body
    assert "jukwaa" in catalogue.ROLE_LINE["sw"].lower() and "platform" in catalogue.ROLE_LINE["en"]
    for lang, line in zip(("en", "sw"), CONTROLLER_SMS):
        assert line in catalogue.TEMPLATES["reg.notice"][lang]


def test_new_notice_version_is_current_and_v1_is_untouched():
    new = NoticeVersion.objects.get(current=True)
    old = NoticeVersion.objects.get(version="v1.0")
    assert new.version == "v2.0" and not old.current
    assert "the platform" in new.request_route and "komy" not in new.request_route
    assert "komy" in old.request_route and "the platform" not in old.request_route
    assert new.recipients == old.recipients
    assert any("komy, who keeps the records as controller" in r for r in new.recipients)
    assert new.lawful_basis == old.lawful_basis and new.mentions_tips == old.mentions_tips


def test_registration_sms_shows_the_new_label(world):
    farmer = factories.register_farmer(world, language="en", complete=False)
    sw_farmer = factories.register_farmer(world, language="sw", complete=False)
    factories.deliver_outbox()
    en = [m.body for m in sms.messages_to(farmer.test_phone) if "Welcome" in m.body][0]
    sw = [m.body for m in sms.messages_to(sw_farmer.test_phone) if "Karibu" in m.body][0]
    assert en.endswith("Notice v2.0.") and sw.endswith("Taarifa v2.0.")
    assert "call or SMS the platform on" in en and "kwa jukwaa" in sw


def test_past_acceptances_stay_on_the_unchanged_v1_text(world):
    migration = importlib.import_module("apps.farmers.migrations.0006_notice_platform_wording")
    v1 = NoticeVersion.objects.get(version="v1.0")
    snapshot = (v1.request_route, list(v1.recipients), v1.lawful_basis, v1.published_at)
    # Rewind to the state before the migration: v1.0 current, v2.0 not yet published.
    v2 = NoticeVersion.objects.get(version="v2.0")
    v2.current, v2.version = False, "v2.0-rewound"
    v2.save()
    v1.current = True
    v1.save()
    farmer = factories.register_farmer(world, language="en", complete=False)
    factories.accept(farmer, farmer.test_phone)
    with policy.system_scope("test"):
        before = list(NoticeAcceptance.objects.filter(farmer_id=farmer.id).values("id", "notice_version_id", "accepted_at"))
    assert before and before[0]["notice_version_id"] == v1.id
    migration.publish(django_apps, None)
    with policy.system_scope("test"):
        after = list(NoticeAcceptance.objects.filter(farmer_id=farmer.id).values("id", "notice_version_id", "accepted_at"))
    assert after == before
    v1.refresh_from_db()
    assert (v1.request_route, list(v1.recipients), v1.lawful_basis, v1.published_at) == snapshot
    assert "komy" in v1.request_route and not v1.current
    assert NoticeVersion.objects.get(current=True).version == "v2.0"
