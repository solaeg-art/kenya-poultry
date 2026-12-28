"""TASK-023 (I-002, the last build task of SLICE-009): the refusal machinery
is gone, the two limits models are dropped by a migration, a copy upgraded
from the old release holds no old-shape plan, and the kept parts still
work. Made-up data only (CON-004); no outbound connection.

AC1 (removal checks), AC3 (the upgrade run: the planner migrations walked
back to the state of the old release, made-up old-shape plans put in,
walked forward again) and AC6 (first-load weight) run in the build. AC7's
timed run (100 step 1 submits with the stand-in delayed 10 to 55 seconds,
about 15 minutes) runs only when asked:

    NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=... python -m pytest \\
        tests/test_planner_task023.py -k timed -s --create-db

Optional values for a short rehearsal of the same code:
NAKURU_PLANNER_TIMED_SUBMITS (default 100), NAKURU_PLANNER_TIMED_DELAY
(default "10-55").
"""
import hashlib
import importlib.util
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

import pytest
from django.apps import apps as global_apps
from django.db import connections
from django.db.migrations.executor import MigrationExecutor
from django.test import Client

from apps.core import policy
from apps.core import clock, jobs
from apps.core.models import JobRun
from apps.planner import fields, limits, plans, standin, step1, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import OutcomeCount, Plan, PlanTimeBucket
from tests.planner_plan_fixtures import BASE
from tests.planner_step1_evidence import BIG, CASE3_LAND

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
PLANNER = ROOT / "apps" / "planner"
LANGS = ("sw", "en")
TIMED = os.environ.get("NAKURU_PLANNER_TIMED_RUNS") == "1"

# The wording keys TASK-023 removed (nothing live reads them).
REMOVED_KEYS = (
    "layers_only", "field_budget_band", "choice_k200k_to_500k", "choice_over_500k",
    "plan_house_heading", "plan_sketch_heading", "plan_feed_water_heading",
    "plan_steps_heading", "plan_notes_heading", "plan_data_heading", "plan_vent_heading",
    "choice_method_lamp", "choice_method_deep_bedding", "brooding_line", "vent_line",
    "message_too_many_layers", "reason_land", "reason_budget", "land_line",
    "message_water_first", "water_storage_line", "message_no_power",
    "note_drainage_sloping", "note_drainage_wet_after_rain", "step_line",
    "step_prepare_house", "step_receive_birds", "step_daily_care", "step_collect_eggs",
    "standin_house", "standin_feed_water",
    "label_house_ranges", "label_house", "label_bird_density", "label_budget_birds",
    "label_feed_water", "label_water_storage", "label_sketch_sizes", "label_placement",
    "label_ventilation", "label_steps", "label_brooding", "label_warmth_method",
)
# The wording keys the kept tests and the live pages read: they stay.
KEPT_KEYS = (
    "plan_title", "message_busy", "warning", "help_note", "page_title", "link_open_button",
    "link_help_button", "plan_link_line", "expired_text", "not_available_text",
    "komy_title", "front_link", "county_note", "standin_space", "standin_money",
)


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    yield
    standin.reset()


def _plain(page_html):
    text = re.sub(r"<style.*?</style>", " ", page_html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", text))


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _count_plans():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


# ------------------------------------------------ AC1: the removal checks

@pytest.mark.parametrize("name", [
    "validator", "limitsgate", "driftcheck", "refusals", "engine"])
def test_ac1_the_retired_modules_are_gone(name):
    """The answer-limits validator, the limits gate, the drift check, the
    refusal composer and the old layers-only engine do not exist."""
    assert importlib.util.find_spec(f"apps.planner.{name}") is None
    assert not (PLANNER / f"{name}.py").exists()


@pytest.mark.parametrize("folder", ["answer_limits", "rules", "ranges"])
def test_ac1_the_answer_limits_copy_and_the_old_rule_tables_are_gone(folder):
    assert not (PLANNER / folder).exists()


def test_ac1_nothing_in_the_planner_still_names_a_retired_part():
    """No planner source file (the old migrations apart) mentions a retired
    module, model or table copy."""
    pattern = re.compile(
        r"limitsgate|driftcheck|answer_limits|LimitsCount|LimitsCheckStatus|"
        r"apps\.planner\.(validator|refusals|engine)|import (validator|refusals|engine)\b|"
        r"\bvalidator\.|\bengine\.rule_plan")
    for path in sorted(PLANNER.rglob("*.py")):
        if "migrations" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not pattern.search(line), (path.name, number, line)


def test_ac1_the_two_limits_models_are_gone_and_the_kept_models_stay():
    for name in ("LimitsCount", "LimitsCheckStatus"):
        with pytest.raises(LookupError):
            global_apps.get_model("planner", name)
    for name in ("Arrangement", "InvalidInputCount", "OutcomeCount",
                 "TableErrorCount", "PlanTimeBucket"):
        assert global_apps.get_model("planner", name)
    tables = set(connections["default"].introspection.table_names())
    assert "planner_limitscount" not in tables
    assert "planner_limitscheckstatus" not in tables
    for kept in ("planner_outcomecount", "planner_invalidinputcount",
                 "planner_tableerrorcount", "planner_plantimebucket", "planner_arrangement"):
        assert kept in tables, kept


def test_ac1_the_sweep_runs_no_limits_check_and_its_run_record_names_none(settings):
    """The daily sweep deletes and clears only; its run record holds the
    two numbers it always had, with the switch on and off."""
    for public in (True, False):
        settings.PLANNER_PUBLIC = public
        clock.advance(hours=2)
        assert jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}
        run = JobRun.objects.filter(job="planner_sweep").latest("started_at")
        assert run.ok and set(run.counts) == {"deleted", "cleared"}, run.counts
    source = (PLANNER / "jobs.py").read_text(encoding="utf-8")
    assert "limits_check" not in source and "limitsgate" not in source


def test_ac1_the_start_up_runs_no_limits_check():
    from apps.planner import apps as planner_apps

    assert not hasattr(planner_apps, "startup_decision")
    assert not hasattr(planner_apps, "NO_CHECK_COMMANDS")
    assert "limits" not in Path(planner_apps.__file__).read_text(encoding="utf-8").lower().replace(
        "limits list check", "")


def test_ac1_the_kept_privacy_parts_are_still_there():
    """The four-call limit, the plain checks of a submit, the named-back
    refusal lines and the log controls stay."""
    for name in ("try_acquire", "release", "in_use", "totals"):
        assert callable(getattr(limits, name))
    assert callable(validate.read)
    assert wording.refusal_text("fr009_heading", "en")
    assert wording.refusal_text("fr009_budget_band", "sw")
    assert fields.BUDGET_BAND == "budget_band"
    answers, failing = validate.read({"budget_band": "k200k_to_500k"}, 20, 5000)
    assert "budget_band" in failing
    from apps.planner import logs

    assert callable(logs.install)


def test_ac1_the_retired_wording_keys_are_gone_and_every_live_key_stays():
    for key in REMOVED_KEYS:
        assert key not in wording.ENTRIES, key
    for key in KEPT_KEYS:
        assert wording.text(key, "en").strip() and wording.text(key, "sw").strip(), key
    # every FR-009 line the new form can show is still there
    for key in ("fr009_heading", "fr009_number", "fr009_unreadable", "fr009_types",
                "fr009_count", "fr009_choice", "fr009_budget_band", "fr009_form_unreadable"):
        for lang in LANGS:
            assert wording.refusal_text(key, lang).strip(), (key, lang)


def test_ac1_the_planner_wording_is_not_read_for_any_removed_key():
    """No planner source or template reads a removed key by its name."""
    for path in list(PLANNER.rglob("*.py")) + list((ROOT / "templates" / "planner").rglob("*.html")):
        if "migrations" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for key in REMOVED_KEYS:
            assert f'"{key}"' not in text and f"'{key}'" not in text, (path.name, key)


# ------------------------------------------------- AC3: the upgrade run

OLD_RELEASE = "0006_limits_check_and_counts"   # the last planner migration at 1756d3c
FINAL = "0020_daily_limit_count"


def _executor(alias):
    return MigrationExecutor(connections[alias])


def _migrate(alias, target):
    executor = _executor(alias)
    executor.migrate([("planner", target)])
    return _executor(alias)


def _old_shape_inputs(index):
    """A made-up plan of the old answer shape: layers only, a budget band,
    the old twelve fixed fields (made up, no real person or place)."""
    return {"length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
            "budget_band": "k200k_to_500k", "layers": str(300 + index),
            "water_source": "borehole", "power": "solar", "flock_start": "ready_to_lay",
            "warmth": "warm", "ground": "flat_dry", "experience": "first_time"}


def test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan():
    """The planner and platform migrations are walked back to the state of
    the old release (1756d3c), made-up old-shape plans and made-up limits
    rows are put in, and the migrations walk forward to the final head: no
    plan row is left, each old link answers the 200 expired page, the new
    form makes a new plan, the two limits tables are gone, and the planner
    database holds only the plan table and the migration record."""
    # walk both databases back to the old release's state
    _migrate("planner", OLD_RELEASE)
    executor = _migrate("default", OLD_RELEASE)
    platform_tables = set(connections["default"].introspection.table_names())
    assert {"planner_limitscount", "planner_limitscheckstatus"} <= platform_tables
    assert "planner_tableerrorcount" not in platform_tables
    old_state = executor.loader.project_state([("planner", OLD_RELEASE)]).apps
    OldPlan = old_state.get_model("planner", "Plan")
    OldLimitsCount = old_state.get_model("planner", "LimitsCount")
    tokens = [secrets.token_hex(32) for _ in range(5)]
    for index, token in enumerate(tokens):
        OldPlan.objects.using("planner").create(
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            state="preliminary", inputs=_old_shape_inputs(index),
            outputs={"birds": 133, "house_length": "5", "limit": "land"},
            result="made-up old plan text", tables_used=[{"table": "house", "version": "1"}])
    OldLimitsCount.objects.using("default").create(
        day="2026-12-01", limits_check_failed=2, disagree=1)
    assert OldPlan.objects.using("planner").count() == 5
    # before the upgrade the old links are live plans
    for token in tokens:
        assert plans.lookup(token) is not None

    # the upgrade: both databases forward to the final head
    _migrate("planner", FINAL)
    _migrate("default", FINAL)

    assert _count_plans() == 0
    for lang in LANGS:
        for token in tokens:
            response = Client().get(f"/planner/{lang}/p/{token}/")
            assert response.status_code == 200
            page = _plain(response.content.decode())
            assert wording.text("expired_text", "en") in page
            assert wording.text("expired_text", "sw") in page
            assert "<form" not in response.content.decode().lower()
    from apps.planner.models import ClaudeRate
    ClaudeRate.objects.create(kes_per_usd=100)
    new_token = _token("en")
    response = Client().post("/planner/en/submit/", {**BASE, "form_token": new_token})
    assert response.status_code == 200
    assert wording.text("plan_title", "en") in _plain(response.content.decode())
    assert _count_plans() == 1
    connection = connections["planner"]
    with connection.cursor() as cursor:
        assert set(connection.introspection.table_names(cursor)) == {
            Plan._meta.db_table, "django_migrations", "planner_picturelaunch", "planner_picture"}
    assert "planner_limitscount" not in set(connections["default"].introspection.table_names())
    assert "planner_limitscheckstatus" not in set(connections["default"].introspection.table_names())
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


# --------------------------------------------- AC6: first-load page weight

def _largest_mix():
    """Every bird type at the most the bird table allows, on land and a
    budget no plan is cut by: the largest step 1 result."""
    low, high = step1.bird_range(TableSet())
    top = str(high)
    return {**BASE, **BIG, "type_layers": "on", "layers": top, "flock_start_layers": "day_old_chicks",
            "type_broilers": "on", "broilers": top, "type_kienyeji": "on", "kienyeji": top,
            "flock_start_kienyeji": "day_old_chicks"}


def _far_too_small():
    """Land far too small for any flock asked: step 1's case 3."""
    return {**BASE, **CASE3_LAND}


@pytest.mark.parametrize("lang", LANGS)
def test_ac6_the_form_and_step1_results_load_in_at_most_100_kb(lang, capsys):
    """VER-010: the form, the largest mix result and a far-too-small result,
    in each language, are at most 100 KB (the page is the whole first load:
    no image, script, style file or outside resource)."""
    client = Client()
    sizes = {}
    form = client.get(f"/planner/{lang}/").content
    sizes["form"] = len(form)
    for name, answers in (("largest mix", _largest_mix()), ("far too small", _far_too_small())):
        page = client.post(f"/planner/{lang}/submit/",
                           {**answers, "form_token": _token(lang)}).content
        text = page.decode()
        assert wording.text("plan_title", lang) in _plain(text), (lang, name)
        lowered = text.lower()
        for marker in ("<img", "<script", "<link", "src=", "http://", "https://"):
            assert marker not in lowered, (lang, name, marker)
        sizes[name] = len(page)
    for name, size in sizes.items():
        assert size <= 100 * 1024, (lang, name, size)
    with capsys.disabled():
        print("\nAC6 " + lang + ": " + ", ".join(
            f"{name} {size / 1024:.1f} KB" for name, size in sizes.items()))


# --------------------------------------------- AC7: the timed step 1 run

def _plan_kinds(count):
    """The made-up answer sets of the timed run: half fit whole, half are
    cut (a cut plan runs the second money count: the asked birds' count for
    the budget range's month). The cut ones alternate between land too
    small for the flock and money too small for it."""
    fits = {**BASE}
    land_cut = {**BASE, "length": "20", "width": "10"}
    money_cut = {**BASE, "budget": "200000"}
    cycle = [fits, land_cut, fits, money_cut]
    return [cycle[i % len(cycle)] for i in range(count)]


@pytest.mark.skipif(not TIMED, reason="a long timed run: set NAKURU_PLANNER_TIMED_RUNS=1")
@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_timed_ac7_100_step1_submits_with_the_standin_delayed_like_the_service(monkeypatch):
    count = int(os.environ.get("NAKURU_PLANNER_TIMED_SUBMITS", "100"))
    delay = os.environ.get("NAKURU_PLANNER_TIMED_DELAY", "10-55")
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", delay)
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_SEED", "20261212")
    OutcomeCount.objects.all().delete()
    PlanTimeBucket.objects.all().delete()
    kinds = _plan_kinds(count)
    queue = list(range(count))
    lock = threading.Lock()
    results = []   # (kind, seconds, shown)

    def worker():
        try:
            while True:
                with lock:
                    if not queue:
                        return
                    index = queue.pop()
                answers = kinds[index]
                token = _token("en")
                started = time.monotonic()
                html = Client().post("/planner/en/submit/",
                                     {**answers, "form_token": token}).content.decode()
                took = time.monotonic() - started
                shown = wording.text("plan_title", "en") in _plain(html)
                with plans_lock:
                    results.append((index, took, shown, token))
        finally:
            connections.close_all()

    plans_lock = lock
    threads = [threading.Thread(target=worker) for _ in range(limits.MAX_CALLS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=count * 70)
    assert len(results) == count and all(shown for _, _, shown, _ in results)
    # which of the 100 were cut plans (planned fewer birds than asked)
    by_kind = {"cut": [], "not cut": []}
    for index, took, shown, token in results:
        with policy.system_scope("planner test: reading a plan row"):
            plan = Plan.objects.get(token_hash=hashlib.sha256(token.encode()).hexdigest())
        cut = plan.outputs["asked"] != plan.outputs["birds"]
        by_kind["cut" if cut else "not cut"].append(took)
    delays = standin.delays()
    report = {
        "submits": count, "delay_setting": delay,
        "delays_min_max": [round(min(delays), 1), round(max(delays), 1)],
    }
    for kind, times in by_kind.items():
        ordered = sorted(times)
        within = sum(1 for t in times if t <= 60)
        report[kind] = {
            "count": len(times),
            "within_60s": within,
            "share_within_60s": round(within / len(times), 4) if times else None,
            "slowest_s": round(max(times), 1) if times else None,
            "p95_s": round(ordered[max(0, -(-95 * len(ordered) // 100) - 1)], 1) if times else None,
        }
    every = sorted(t for times in by_kind.values() for t in times)
    within_all = sum(1 for t in every if t <= 60)
    report["all"] = {"within_60s": within_all, "share_within_60s": round(within_all / count, 4),
                     "slowest_s": round(max(every), 1)}
    print("\nAC7 " + json.dumps(report))
    assert sum(PlanTimeBucket.objects.values_list("count", flat=True)) == count
    assert by_kind["cut"] and by_kind["not cut"]
