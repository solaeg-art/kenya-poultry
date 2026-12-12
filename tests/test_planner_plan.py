"""TASK-006 (T-017), brought to step 1 by TASK-019 (T-038): the plan page's
weight, the GET-on-submit rule (finding 3), the migration completeness
check (finding 1) and, new in TASK-019, the migration that deletes the
plans of the old answer shape. Synthetic data only (CON-004). The
fixtures are in tests/planner_plan_fixtures.py.

The old layers-only page's numbers (the house, the sketch, the feed and
water, the steps, the labels of unchecked tables) are retired behaviour:
step 1's own numbers and lines are tested in tests/test_planner_step1.py,
and the loader, version and fingerprint cases of the tables step 1 reads
are in tests/test_planner_fit_tables.py. TASK-023 removed the old engine,
tables and rules.
"""
import re
from html import unescape

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import wording
from apps.planner.models import Plan
from tests.planner_plan_fixtures import BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("sw", "en")


@pytest.fixture(autouse=True)
def clean_standin():
    from apps.planner import standin

    standin.reset()
    yield
    standin.reset()


@pytest.fixture(autouse=True)
def clean_plans():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    """These tests run with the planner switch on (Q-103 A)."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    yield


def _fresh_token(lang="sw"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    found = re.search(r'name="form_token" value="([0-9a-f]{64})"', page)
    assert found, page
    return found.group(1)


def _plain(page_html):
    text = re.sub(r"<style.*?</style>", " ", page_html, flags=re.S)
    text = unescape(re.sub(r"<[^>]*>", " ", text))
    return re.sub(r"\s+", " ", text)


# --------------------------------------------- the plan page's own weight

@pytest.mark.parametrize("lang", LANGS)
def test_the_plan_page_stays_light_and_loads_nothing_outside(client, lang):
    """NFR-001: each plan page is at or under 100 KB, loads no outside
    resource and carries the same-origin referrer policy, as the form
    pages do."""
    page = client.post(
        f"/planner/{lang}/submit/", {**BASE, "form_token": _fresh_token(lang)}).content.decode()
    assert wording.text("plan_title", lang) in _plain(page)
    assert len(page.encode("utf-8")) <= 100 * 1024, lang
    lowered = page.lower()
    for marker in ("<img", "<script", "<link", "src=", "http://", "https://"):
        assert marker not in lowered, (lang, marker)
    assert '<meta name="referrer" content="same-origin">' in page, lang


# ---------------------------------------- finding 3: a GET counts nothing

def test_a_get_on_the_submit_address_counts_nothing(client):
    from apps.core import clock
    from apps.planner.models import InvalidInputCount
    from apps.planner import standin

    def count():
        row = InvalidInputCount.objects.filter(day=clock.today_eat()).first()
        return row.count if row else 0

    for method in ("get", "put"):
        before = count()
        response = getattr(client, method)("/planner/sw/submit/")
        assert response.status_code == 200, method
        assert wording.text("message_post_only", "sw") in _plain(response.content.decode())
        with policy.system_scope("planner test: counting plan rows"):
            assert Plan.objects.count() == 0, method
        assert standin.count() == 0, method
        assert count() == before, method


# ------------------------ finding 1: the migrations match the model

def test_plan_migrations_build_exactly_the_plan_models_columns():
    """The plan model sits in the planner module's private registry, so
    makemigrations never sees it (T-016 review pass 2, finding 1). This
    check fails when the hand-written migrations and the model disagree
    about any column: name, type, null, default or unique."""
    from django.db import connections
    from django.db.migrations.loader import MigrationLoader

    loader = MigrationLoader(connections["planner"])
    state_model = loader.project_state().apps.get_model("planner", "plan")
    state_fields = {field.name: field for field in state_model._meta.fields}
    model_fields = {field.name: field for field in Plan._meta.fields}
    assert set(state_fields) == set(model_fields), (
        sorted(state_fields), sorted(model_fields))
    for name, real in model_fields.items():
        built = state_fields[name]
        assert type(built) is type(real), (name, type(built), type(real))
        assert built.null == real.null, name
        assert built.unique == real.unique, name
        assert built.default == real.default, (name, built.default, real.default)


# ------------------------- TASK-019: plans of the old answer shape go

def test_the_migration_deletes_every_plan_of_the_old_answer_shape():
    """ADR-018: plans in the old shape are deleted in, or before, the first
    migration that changes the answer shape. The migration's step removes
    every row it finds (an old-shape row has the twelve old answers) and a
    new-shape plan made afterwards stays."""
    import importlib

    from django.db import connections
    from django.db.migrations.loader import MigrationLoader

    migration = importlib.import_module("apps.planner.migrations.0007_delete_old_shape_plans")
    old = {"length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
           "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
           "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
           "ground": "flat_dry", "experience": "first_time"}
    from apps.planner import plans

    for index in range(3):
        plans.claim(f"{index:064x}", old)
    with policy.system_scope("planner test: counting plan rows"):
        assert Plan.objects.count() == 3

    class _Schema:
        connection = connections["planner"]

    state_apps = MigrationLoader(connections["planner"]).project_state().apps
    migration.delete_old_shape_plans(state_apps, _Schema)
    with policy.system_scope("planner test: counting plan rows"):
        assert Plan.objects.count() == 0
