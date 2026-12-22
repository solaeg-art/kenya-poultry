"""TASK-049 AC6 (VER-210 picture part, VER-216 (3) rate part, VER-206 restore
part): a picture money-settings change, the 3-holds rule, the rate warning and
the picture pot after a platform database restore.

Made-up values only (CON-004): budget KES 300, per-plan limit KES 30.
"""
import datetime as dt
import io
from decimal import Decimal

import pytest
from django.apps import apps as django_apps
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.core import clock
from apps.core.models import Alert
from apps.planner import claude_money, picture_money, standin
from apps.planner.models import ClaudeEntry, ClaudeMonth, ClaudeRate, PictureEntry, PictureMonth, PicturePass, Plan
from tests.test_content_backoffice import komy_client
from tests.test_planner_task036 import _wipe, busy, shown, submit
from tests.test_planner_task037 import row
from tests.test_planner_task039 import main_text
from tests.test_planner_task040 import make_plan

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

NOW = clock.eat(2027, 6, 14, 12, 0)
JUN = dt.date(2027, 6, 1)
SEVEN = dt.timedelta(days=7)


@pytest.fixture(autouse=True)
def world_of_pots(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    settings.PLANNER_PICTURE_LIMIT_KES = "30"
    standin.reset()
    standin.usage("0.03")
    _wipe()
    clock.set(NOW)
    yield
    standin.reset()
    _wipe()


def start():
    token, html = submit()
    assert shown(html)
    return token


# ------------------------------------------------------- a settings change

@pytest.mark.parametrize("name,value", [
    ("PLANNER_PICTURE_HOLD_KES", "7"),
    ("PLANNER_PICTURE_LIMIT_KES", "40"), ("PLANNER_PICTURE_MODEL", "made-up-alias"),
    ("PLANNER_PICTURE_MODEL_VERSION", "made-up-version"), ("PLANNER_PICTURE_COMPLEXITY", "low"),
])
def test_ac6_a_settings_change_goes_through_the_resizing_step_and_keeps_open_amounts(settings, name, value):
    token = start()
    before = picture_money.fingerprint()
    setattr(settings, name, value)
    assert picture_money.fingerprint() != before
    _, html = submit()
    assert busy(html)                                        # not yet re-sized: nothing starts
    assert "picture money settings" in Alert.objects.get(kind="planner_settings_changed").message
    assert claude_money.resize() == (claude_money.RESIZED, 0)
    assert picture_money.settings_match()
    assert PictureEntry.objects.get(ref=row(token).set_aside_ref).kes == 30
    second = start()
    assert PictureEntry.objects.get(ref=row(second).set_aside_ref).kes == picture_money.limit_kes()
    assert claude_money.resize() == (claude_money.UNCHANGED, 0)


def test_ac6_the_holds_dollar_figure_is_no_part_of_the_fingerprint(settings):
    start()
    before = picture_money.fingerprint()
    settings.PLANNER_PICTURE_HOLD_USD = "0.045"
    assert picture_money.fingerprint() == before
    start()                                                  # no re-sizing step is needed
    assert claude_money.resize() == (claude_money.UNCHANGED, 0)


def test_each_pots_settings_alert_is_its_own(settings):
    start()
    alerts = Alert.objects.filter(kind="planner_settings_changed")
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"
    assert busy(submit()[1])
    assert [a.dedupe_key for a in alerts] == ["planner-settings-changed"]
    settings.PLANNER_PICTURE_COMPLEXITY = "low"              # the same day: not masked
    assert busy(submit()[1])
    assert busy(submit()[1])
    assert sorted(a.dedupe_key for a in alerts.all()) == [
        "planner-picture-settings-changed", "planner-settings-changed"]
    assert "picture money settings" in alerts.get(dedupe_key="planner-picture-settings-changed").message


@pytest.mark.parametrize("new,verdict", [("500", claude_money.RESIZED), ("300", claude_money.UNCHANGED)])
def test_the_month_keeps_its_budget_until_the_resizing_step(settings, world, new, verdict):
    start()
    assert PictureMonth.objects.get(month=JUN).budget_kes == 300
    settings.PLANNER_PICTURE_BUDGET_KES = new
    PictureMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(250))   # 250 + 30 + 30 > 300
    assert picture_money.free_room(clock.now()) == 20 and not picture_money.has_room(clock.now())
    assert claude_money.fast_verdict() == claude_money.PAUSED
    assert claude_money.admit() == (claude_money.PAUSED, None)
    assert "Picture budget this month: KES 300." in main_text(world)
    assert PictureMonth.objects.get(month=JUN).budget_kes == 300
    assert claude_money.resize() == (verdict, 0)
    assert PictureMonth.objects.get(month=JUN).budget_kes == int(new)
    assert f"Picture budget this month: KES {new}." in main_text(world)
    assert claude_money.fast_verdict() == (claude_money.OK if new == "500" else claude_money.PAUSED)


def test_passes_are_measured_against_the_months_stored_budget(settings):
    token = start()
    settings.PLANNER_PICTURE_BUDGET_KES = "5000"
    assert picture_money.record_cost(row(token).set_aside_ref, Decimal(310)) == 10
    call_command("record_picture_restore_correction", "2027-06-14", "0.05", stdout=io.StringIO())
    assert sorted(p.kes for p in PicturePass.objects.all()) == [5, 10]


def test_a_new_months_row_takes_the_budget_then_in_force(settings):
    start()
    settings.PLANNER_PICTURE_BUDGET_KES = "500"
    clock.set(clock.eat(2027, 7, 1, 9, 0))
    start()
    assert PictureMonth.objects.get(month=dt.date(2027, 7, 1)).budget_kes == 500
    assert PictureMonth.objects.get(month=JUN).budget_kes == 300


def test_the_correction_names_the_upper_bound_it_enforces():
    with pytest.raises(CommandError, match="above 0 and below 100,000,000 dollars"):
        call_command("record_picture_restore_correction", "2027-06-14", "100000000")


def test_ac6_3_holds_over_the_limit_are_refused_and_3_that_fit_are_accepted(settings):
    start()
    settings.PLANNER_PICTURE_HOLD_KES = "10.000001"
    recorded = picture_money.PictureSettings.objects.get().fingerprint
    assert claude_money.resize() == (claude_money.REFUSED, 0)
    with pytest.raises(CommandError, match="3 picture holds"):
        call_command("resize_claude_money", stdout=io.StringIO())
    with pytest.raises(ImproperlyConfigured):
        django_apps.get_app_config("planner").ready()         # the web process does not start
    assert picture_money.PictureSettings.objects.get().fingerprint == recorded
    settings.PLANNER_PICTURE_HOLD_KES = "10"
    django_apps.get_app_config("planner").ready()
    assert claude_money.resize()[0] == claude_money.RESIZED


def test_ac6_the_settings_in_force_hold_komys_k9_values(settings):
    for name in ("PLANNER_PICTURE_BUDGET_KES", "PLANNER_PICTURE_LIMIT_KES"):
        delattr(settings, name)
    assert (picture_money.budget_kes(), picture_money.limit_kes(), picture_money.hold_kes()) == (10000, 20, 6)
    assert picture_money.hold_usd() == Decimal("0.040")
    assert (picture_money.model_alias(), picture_money.model_version(), picture_money.complexity()) == (
        "gpt-image-2.6-flare", "gpt-image-2.6-flare", "medium")
    assert picture_money.holds_fit()


# ------------------------------------------------------- the rate warning

def test_ac6_a_rate_that_leaves_the_hold_below_cost_warns_saves_and_alerts_once(world):
    komy = komy_client(Client(), world.komy)
    text = main_text(world, komy)
    assert "above 150, the picture hold of KES 6 is below its dollar figure" in text
    assert "Picture hold warning" not in text

    def save(rate):
        assert komy.post("/komy/planner/", {"rate": rate}).status_code == 302
        assert claude_money.current_rate() == Decimal(rate)

    alerts = Alert.objects.filter(kind=picture_money.ALERT_RATE)
    save("150")
    assert alerts.count() == 0
    save("200")
    assert alerts.count() == 1
    assert alerts.get().message.startswith("Picture hold below cost at this rate")
    assert "Picture hold warning: at the rate now" in main_text(world, komy)
    save("130")
    save("200")
    assert alerts.count() == 1                               # once for each rate
    save("160")
    assert alerts.count() == 2


# ------------------------------------------------------------- the restore

def make_entry(ref, release_at):
    PictureEntry.objects.create(ref=ref, kind=PictureEntry.SET_ASIDE, kes=30, release_at=release_at,
                                created_at=NOW - dt.timedelta(days=3))


def within_limits():
    open_kes = sum((e.kes for e in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))
    found = PictureMonth.objects.filter(month=JUN).first()
    assert open_kes + (found.recorded_kes if found else 0) <= 300
    claude = sum((e.usd for e in ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN)), Decimal(0)) * 100
    month = ClaudeMonth.objects.filter(month=JUN).first()
    assert claude + (month.recorded_kes if month else 0) <= 100


def command(name, *args):
    out = io.StringIO()
    call_command(name, *args, stdout=out)
    within_limits()
    print(f"{name} said: {out.getvalue().strip()}\n  after it: {amounts()}")
    return out.getvalue()


def amounts():
    """Both pots' June figures in KES, for the rehearsal record."""
    picture = PictureMonth.objects.filter(month=JUN).first()
    claude = ClaudeMonth.objects.filter(month=JUN).first()
    open_picture = sum((e.kes for e in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))
    open_claude = sum((e.usd for e in ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN)), Decimal(0)) * 100
    return (f"picture recorded {(picture.recorded_kes if picture else Decimal(0)):.2f}, open {open_picture:.2f}, "
            f"budget 300; Claude recorded {(claude.recorded_kes if claude else Decimal(0)):.2f}, "
            f"open {open_claude:.2f}, cap 100")


def of(plan):
    return PictureEntry.objects.filter(ref=plan.set_aside_ref).first()


def test_ac6_the_restore_steps_put_the_picture_pot_right(monkeypatch):
    kept_after = make_plan(first_start=NOW - dt.timedelta(days=2), kept=NOW - dt.timedelta(hours=1))
    make_entry(kept_after.set_aside_ref, NOW + dt.timedelta(days=5))   # restored before the Confirm
    past = make_plan(first_start=NOW - dt.timedelta(days=9))
    make_entry(past.set_aside_ref, NOW - dt.timedelta(days=2))
    missing = make_plan(first_start=NOW - dt.timedelta(days=1))
    step2 = make_plan(state=Plan.STATE_STEP2, first_start=NOW - dt.timedelta(days=1))
    shown_after = make_plan(state=Plan.STATE_STEP2, first_start=NOW - dt.timedelta(days=3))
    make_entry(shown_after.set_aside_ref, NOW + dt.timedelta(days=4))   # restored before its Confirm
    none = make_plan(first_start=NOW - dt.timedelta(days=1))
    _mark(none)
    running = make_plan(state=Plan.STATE_WRITING, ref=None, started=NOW - dt.timedelta(minutes=2))

    print(f"restored state, before the steps: {amounts()}")
    command("reconcile_claude_pot")
    out = command("reconcile_picture_pot")
    assert out.strip() == ("Picture set-asides re-created: 1. Set-asides kept again: 2. "
                           "Set-asides released: 1. Running attempts cleared: 0.")
    assert (of(kept_after).state, of(kept_after).release_at) == (PictureEntry.OPEN, None)
    assert of(past).state == PictureEntry.RELEASED
    assert (of(missing).state, of(missing).release_at, of(missing).kes) == (
        PictureEntry.OPEN, missing.first_start_at + SEVEN, 30)
    assert of(step2) is None and of(none) is None
    assert (of(shown_after).state, of(shown_after).release_at) == (PictureEntry.OPEN, None)
    assert command("reconcile_picture_pot").strip() == (
        "Picture set-asides re-created: 0. Set-asides kept again: 0. Set-asides released: 0. "
        "Running attempts cleared: 0.")
    assert running is not None
    out = command("record_picture_restore_correction", "2027-06-14", "0.35")
    assert "Recorded KES 35 for 2027-06-14" in out and "now KES 35." in out
    assert not PicturePass.objects.exists()


def _mark(plan):
    from apps.planner import plans

    plans.mark_no_pictures(plan)


def test_the_picture_correction_adds_each_run_records_a_pass_and_needs_a_rate():
    command("record_picture_restore_correction", "2027-06-13", "1.5")
    command("record_picture_restore_correction", "2027-06-13", "1.5")
    assert PictureMonth.objects.get(month=JUN).recorded_kes == 300
    call_command("record_picture_restore_correction", "2027-06-14", "0.01", stdout=io.StringIO())
    assert PicturePass.objects.get().kes == 1
    for bad in (("2027-06-15", "1"), ("2027-06-14", "0"), ("2027-06-14", "x"), ("nonsense", "1")):
        with pytest.raises(CommandError):
            call_command("record_picture_restore_correction", *bad)
    ClaudeRate.objects.all().delete()
    with pytest.raises(CommandError, match="No exchange rate"):
        call_command("record_picture_restore_correction", "2027-06-14", "1")
    assert PictureMonth.objects.get(month=JUN).recorded_kes == 301
