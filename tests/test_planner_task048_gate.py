"""TASK-048 (I-002 SLICE-012): the picture company's status record, its gate and
test seam, the first real sending time, the two alerts and the startup refusals.

AC1 gate states and the deadline rule (VER-217 (1) to (4), gate part); AC2 stand-in, no key,
the startup refusals and the sealed seam (VER-217 (5), (8), ADR-021 (9)); AC3 the first real
sending time written once and shown on komy's page (VER-217 (9)); AC4 the two alerts, once each.
Made-up records, a moved clock, the test seam and the stand-in only: no key, no outbound request.
"""
import copy
import datetime as dt
import json
import os
import socket

import pytest
from django.conf import settings as django_settings
from django.core import mail
from django.db import connections
from django.test import Client

from apps.core import clock
from apps.core.models import Alert
from apps.planner import jobs, picture_provider, picture_status, wording
from apps.planner.models import PictureCompany
from tests.test_content_backoffice import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

UTC = dt.timezone.utc
EAT = clock.EAT
MADE_UP_KEY = "made-up-not-a-real-key"
BASE_RECORD = {
    "company": "Made-Up Picture Co",
    "risk_017_acceptance": {"reference": "MADE-UP-ACCEPTANCE", "date": "2026-12-11"},
    "lawyer_view": {"reference": "MADE-UP-VIEW", "date": "2026-12-20"},
    "rule_months": 1,
    "keeping_terms": {"reference": "", "date": ""},
    "terms_accepted": {"reference": "", "date": ""},
    "exception_check": {"reference": "", "date": "", "finding": ""},
    "keeping_line_key": "",
    "launch_time": "",
    "first_sending_time": "",
}


def record(**changes):
    made = copy.deepcopy(BASE_RECORD)
    made.update(changes)
    return made


def three_steps(finding="adequate"):
    return {"keeping_terms": {"reference": "MADE-UP-I", "date": "2027-01-05"},
            "terms_accepted": {"reference": "MADE-UP-II", "date": "2027-01-06"},
            "exception_check": {"reference": "MADE-UP-III", "date": "2027-01-07", "finding": finding},
            "keeping_line_key": "picture.notice_keeping_approved"}


@pytest.fixture(autouse=True)
def clean(settings):
    settings.PLANNER_PICTURE_CREDENTIAL = ""
    _wipe()
    yield
    clock.reset()
    _wipe()


def _wipe():
    PictureCompany.objects.all().delete()
    with connections["planner"].cursor() as cursor:
        cursor.execute("DELETE FROM planner_picturelaunch")


@pytest.fixture
def seam():
    with picture_provider.use_test_provider():
        yield


@pytest.fixture
def key(settings):
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY


def launched(moment):
    """Hold a launch time in the platform database, as SLICE-015 will."""
    PictureCompany.objects.update_or_create(id=1, defaults={"launch_time": moment})


def at(moment):
    clock.set(moment)


LAUNCH = dt.datetime(2027, 1, 10, 9, 0, tzinfo=UTC)
DEADLINE = clock.eat(2027, 2, 10)


# ----------------------------------------------------------------- AC1


@pytest.mark.parametrize("start,months,expected", [
    (dt.datetime(2027, 1, 31, 8, 0, tzinfo=UTC), 1, clock.eat(2027, 2, 28)),   # 31 January: last day of February
    (dt.datetime(2028, 1, 31, 8, 0, tzinfo=UTC), 1, clock.eat(2028, 2, 29)),   # a leap year
    (dt.datetime(2027, 12, 15, 8, 0, tzinfo=UTC), 1, clock.eat(2028, 1, 15)),  # across the year
    (dt.datetime(2027, 1, 10, 9, 0, tzinfo=UTC), 1, clock.eat(2027, 2, 10)),
    (dt.datetime(2027, 1, 31, 22, 0, tzinfo=UTC), 1, clock.eat(2027, 3, 1)),   # 1 February in EAT: 1 March
    (dt.datetime(2027, 11, 30, 8, 0, tzinfo=UTC), 3, clock.eat(2028, 2, 29)),
])
def test_ac1_the_deadline_is_midnight_eat_on_the_same_day_of_the_next_month(start, months, expected):
    assert picture_status.deadline_after(start, months) == expected


def test_ac1_not_yet_allowed_without_the_lawyers_view_and_the_check_fails(seam, key):
    made = record(lawyer_view={"reference": "", "date": ""})
    assert picture_status.gate(made) == picture_status.NOT_YET
    assert picture_status.inventory_state(made) == ("not allowed (not yet allowed)", True)
    no_acceptance = record(risk_017_acceptance={"reference": "", "date": ""})
    assert picture_status.gate(no_acceptance) == picture_status.NOT_YET


def test_ac1_allowed_with_both_references_until_one_month_after_launch(seam, key):
    made = record()
    launched(dt.datetime(2027, 1, 31, 8, 0, tzinfo=UTC))
    at(clock.eat(2027, 2, 27, 23, 59, 59))
    assert picture_status.gate(made) == picture_status.ALLOWED
    assert picture_status.inventory_state(made) == ("allowed by accepted risk until 2027-02-28", False)
    at(clock.eat(2027, 2, 28))  # at the deadline
    assert picture_status.gate(made) == picture_status.STOPPED
    assert picture_status.inventory_state(made) == ("not allowed (stopped)", True)
    at(clock.eat(2027, 3, 15))  # after it
    assert picture_status.gate(made) == picture_status.STOPPED


def test_ac1_before_launch_the_gate_is_allowed_with_the_interim_line(seam, key):
    made = record()
    assert picture_status.start_time(made) is None
    assert picture_status.gate(made) == picture_status.ALLOWED
    assert picture_status.inventory_state(made) == ("allowed by accepted risk until 1 month after launch", False)


def test_ac1_the_three_steps_with_adequate_keep_it_allowed_after_the_deadline(seam, key):
    made = record(**three_steps("adequate"))
    launched(LAUNCH)
    at(clock.eat(2027, 3, 20))
    assert picture_status.gate(made) == picture_status.ALLOWED
    assert picture_status.inventory_state(made) == ("allowed by exception", False)


@pytest.mark.parametrize("finding", ["not adequate", "", "inadequate"])
def test_ac1_not_adequate_or_none_stays_stopped(seam, key, finding):
    made = record(**three_steps(finding))
    launched(LAUNCH)
    at(clock.eat(2027, 3, 20))
    assert picture_status.gate(made) == picture_status.STOPPED
    assert picture_status.inventory_state(made)[1] is True


@pytest.mark.parametrize("missing", ["keeping_terms", "terms_accepted", "exception_check"])
def test_ac1_all_three_steps_are_needed(seam, key, missing):
    steps = three_steps()
    steps[missing] = {**steps[missing], "reference": ""}
    launched(LAUNCH)
    at(clock.eat(2027, 3, 20))
    assert picture_status.gate(record(**steps)) == picture_status.STOPPED


def test_ac1_the_start_is_the_earliest_value_held_in_any_place(seam, key, tmp_path, monkeypatch):
    early = dt.datetime(2027, 1, 5, 9, 0, tzinfo=UTC)
    launched(dt.datetime(2027, 1, 20, 9, 0, tzinfo=UTC))
    with connections["planner"].cursor() as cursor:
        cursor.execute("INSERT INTO planner_picturelaunch (id, launch_time) VALUES (1, %s)", [early])
    made = record(launch_time="2027-01-12T09:00:00Z")
    assert picture_status.start_time(made) == early
    assert picture_status.launch_time(made) == early
    # losing the planner copy cannot move the start later than the others
    with connections["planner"].cursor() as cursor:
        cursor.execute("DELETE FROM planner_picturelaunch")
    assert picture_status.start_time(made) == dt.datetime(2027, 1, 12, 9, 0, tzinfo=UTC)
    # a first real sending time earlier than the launch is an earlier start (Q-157)
    made = record(launch_time="2027-01-12T09:00:00Z", first_sending_time="2027-01-02T09:00:00Z")
    assert picture_status.start_time(made) == dt.datetime(2027, 1, 2, 9, 0, tzinfo=UTC)


# ----------------------------------------------------------------- AC2


def test_ac2_with_test_settings_and_no_key_the_gate_gives_stand_in_only(key, settings):
    assert django_settings.ENVIRONMENT == "test"
    assert picture_provider.is_real() and not picture_provider.is_production()
    assert picture_provider.connector() == picture_provider.STAND_IN
    # whatever the record says, and even with a made-up key set
    for made in (record(), record(**three_steps()), record(lawyer_view={"reference": "", "date": ""})):
        assert picture_status.gate(made) == picture_status.STAND_IN
    assert picture_status.inventory_state(record()) == ("not sending (stand-in only)", False)


def test_ac2_no_test_setting_holds_a_picture_key():
    assert django_settings.PLANNER_PICTURE_CREDENTIAL == ""
    assert "NAKURU_PLANNER_PICTURE_CREDENTIAL" not in os.environ


def test_ac2_in_production_through_the_seam_with_no_key_the_gate_gives_no_key(seam):
    made = record()
    assert picture_status.gate(made) == picture_status.NO_KEY
    # nothing leaves Kenya, so the check does not fail for it
    assert picture_status.inventory_state(made) == ("not sending (no key)", False)
    assert picture_provider.connector() == picture_provider.STAND_IN  # every picture still the stand-in
    # no key is asked for before anything else, even before the references
    assert picture_status.gate(record(lawyer_view={"reference": "", "date": ""})) == picture_status.NO_KEY


@pytest.mark.parametrize("months", [4, 12, 0, -1, "1", None, True, 1.5])
def test_ac2_a_rule_that_could_pass_three_months_is_refused_at_startup(months):
    problems = picture_status.startup_problems(record(rule_months=months))
    assert any("later than 3 months" in p for p in problems), months


@pytest.mark.parametrize("months", [1, 2, 3])
def test_ac2_the_rules_up_to_three_months_start(months):
    assert picture_status.startup_problems(record(rule_months=months)) == []


def test_ac2_the_shipped_record_starts_and_is_a_valid_rule():
    assert picture_status.startup_problems() == []
    assert json.loads(picture_status.RECORD_FILE.read_text())["rule_months"] == 1
    assert len(picture_status.fingerprint()) == 64
    assert picture_status.fingerprint_groups().replace(" ", "") == picture_status.fingerprint()


def test_ac2_production_refuses_the_stand_in_switch_on_with_the_real_provider():
    problems = picture_status.startup_problems(record(), environment="production", standin_on=True)
    assert problems == ["the picture stand-in switch is on in production"]
    assert picture_status.startup_problems(record(), environment="production", standin_on=False) == []


def test_ac2_production_refuses_a_provider_other_than_the_real_one(seam):
    problems = picture_status.startup_problems(record(), environment="production", standin_on=False)
    assert problems == ["the picture provider in production is not the real one"]


def test_ac2_the_stand_in_switch_needs_no_value_anywhere(settings):
    settings.PLANNER_PICTURE_STANDIN = None
    settings.ENVIRONMENT = "production"
    assert picture_status.standin_switch_on() is False  # production: off unless set
    settings.PLANNER_PICTURE_STANDIN = "on"
    assert picture_status.standin_switch_on() is True
    settings.ENVIRONMENT = "test"
    settings.PLANNER_PICTURE_STANDIN = None
    assert picture_status.standin_switch_on() is True  # off production: on


def test_ac2_startup_check_raises_for_a_refused_state(settings, monkeypatch):
    from django.core.exceptions import ImproperlyConfigured

    settings.ENVIRONMENT = "production"
    settings.PLANNER_PICTURE_STANDIN = "on"
    with pytest.raises(ImproperlyConfigured):
        picture_status.startup_check()
    settings.PLANNER_PICTURE_STANDIN = None
    picture_status.startup_check()  # real provider, stand-in off: starts


def test_ac2_a_keeping_terms_reference_without_an_approved_keeping_line_is_refused():
    steps = three_steps()
    for line in ("", "picture.no_such_line"):
        steps["keeping_line_key"] = line
        problems = picture_status.startup_problems(record(**steps))
        assert problems == ["the picture record holds a keeping-terms reference but no approved keeping line"]
    assert picture_status.startup_problems(record(**three_steps())) == []


def test_ac2_a_time_in_another_form_is_refused():
    for bad in ("2027-01-10 09:00", "2027-01-10T09:00:00+03:00", "2027-01-10T09:00:00.5Z", "soon"):
        assert picture_status.startup_problems(record(launch_time=bad)), bad


def test_ac2_the_seam_cannot_be_selected_from_outside_the_test_runner(monkeypatch, settings):
    # no environment variable, setting, database value or URL changes the provider
    for name in ("NAKURU_PICTURE_PROVIDER", "NAKURU_PLANNER_PICTURE_PROVIDER", "PICTURE_PROVIDER",
                 "NAKURU_PLANNER_PICTURE_TEST", "NAKURU_ENVIRONMENT"):
        monkeypatch.setenv(name, "test")
    settings.PICTURE_PROVIDER = "test"
    settings.PLANNER_PICTURE_PROVIDER = "test"
    PictureCompany.objects.create(id=1, launch_time=LAUNCH)
    Client().get("/planner/en/?provider=test&picture_provider=test")
    assert picture_provider.is_real() and not picture_provider.is_production()
    # the test runner's own marker is what allows the replacement: without it, refused
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    with pytest.raises(picture_provider.SeamRefused):
        with picture_provider.use_test_provider():
            pass
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "made-up")
    # production settings never allow it, even inside the runner
    settings.ENVIRONMENT = "production"
    with pytest.raises(picture_provider.SeamRefused):
        with picture_provider.use_test_provider():
            pass
    assert picture_provider.is_real()


def test_ac2_the_seam_restores_the_real_provider_after_its_block(seam):
    assert not picture_provider.is_real() and picture_provider.is_production()
    # (the fixture closes the block; the next test starts with the real one)


def test_ac2_the_real_provider_is_back_after_the_seam():
    assert picture_provider.is_real()


def test_ac2_the_gate_makes_no_outbound_request(seam, key, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("an outbound connection was tried")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    for made in (record(), record(**three_steps())):
        picture_status.gate(made)
        picture_status.admit(made)
    picture_status.run_alerts(record())


# ----------------------------------------------------------------- AC3


def _held():
    platform = PictureCompany.objects.filter(id=1).first()
    with connections["planner"].cursor() as cursor:
        cursor.execute("SELECT first_sending_time FROM planner_picturelaunch WHERE id = 1")
        row = cursor.fetchone()
    return (platform.first_sending_time if platform else None), (row[0] if row else None)


def test_ac3_the_first_admission_under_allowed_writes_its_time_once_into_both_databases(seam, key):
    made = record()
    first = clock.eat(2027, 1, 11, 9, 0, 0).replace(microsecond=0)
    at(first.replace(microsecond=123456))
    assert picture_status.admit(made) == picture_status.ALLOWED
    assert _held() == (first, first)  # whole seconds
    at(first + dt.timedelta(days=3))
    assert picture_status.admit(made) == picture_status.ALLOWED  # a later request changes nothing
    assert _held() == (first, first)
    # the start can never be later than the first real sending
    assert picture_status.first_sending_time(made) == first
    assert picture_status.start_time(made) == first


def test_ac3_a_lost_copy_is_refilled_with_the_earliest_value_never_a_later_one(seam, key):
    made = record()
    first = clock.eat(2027, 1, 11, 9, 0, 0)
    at(first)
    picture_status.admit(made)
    with connections["planner"].cursor() as cursor:
        cursor.execute("DELETE FROM planner_picturelaunch")
    at(first + dt.timedelta(days=9))
    picture_status.admit(made)
    assert _held() == (first, first)


@pytest.mark.parametrize("make", [
    lambda: record(lawyer_view={"reference": "", "date": ""}),  # not yet allowed
])
def test_ac3_nothing_is_written_under_any_other_state(seam, key, make):
    assert picture_status.admit(make()) == picture_status.NOT_YET
    assert _held() == (None, None)


def test_ac3_nothing_is_written_with_no_key_or_off_production(seam):
    assert picture_status.admit(record()) == picture_status.NO_KEY
    assert _held() == (None, None)


def test_ac3_nothing_is_written_when_stopped(seam, key):
    launched(LAUNCH)
    at(clock.eat(2027, 3, 1))
    assert picture_status.admit(record()) == picture_status.STOPPED
    assert _held() == (None, None)


def test_ac3_off_production_nothing_is_written(key):
    assert picture_status.admit(record()) == picture_status.STAND_IN
    assert _held() == (None, None)


def test_ac3_komys_page_shows_the_launch_time_the_first_sending_and_the_fingerprint(world, seam, key, monkeypatch):
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: record())
    page = komy_client(Client(), world.komy)
    body = page.get("/komy/planner/").content.decode()
    assert picture_status.fingerprint_groups() in body
    assert "Launch time held: not set." in body and "First real sending time held: not set." in body
    launched(dt.datetime(2027, 1, 10, 9, 0, 7, tzinfo=UTC))
    at(clock.eat(2027, 1, 11, 9, 0, 0))
    picture_status.admit()
    body = page.get("/komy/planner/").content.decode()
    assert "Launch time held: 2027-01-10T09:00:07Z." in body
    assert "First real sending time held: 2027-01-11T06:00:00Z." in body
    assert "gate says allowed" in body


def test_ac3_off_production_komys_page_says_stand_in(world):
    body = komy_client(Client(), world.komy).get("/komy/planner/").content.decode()
    assert "gate says stand-in" in body and picture_status.fingerprint_groups() in body


# ----------------------------------------------------------------- AC4


def _kinds():
    # only the two kinds this task raises: later picture tasks add alerts of their own
    return list(Alert.objects.filter(kind__in=[picture_status.ALERT_NEAR, picture_status.ALERT_STOPPED])
                .order_by("id").values_list("kind", flat=True))


def test_ac4_the_alert_fires_once_seven_days_before_the_deadline(seam, key):
    made = record()
    launched(LAUNCH)  # deadline 2027-02-10 00:00 EAT
    at(DEADLINE - dt.timedelta(days=7, seconds=1))
    assert picture_status.run_alerts(made) == []
    at(DEADLINE - dt.timedelta(days=7))
    assert picture_status.run_alerts(made) == [picture_status.ALERT_NEAR]
    at(DEADLINE - dt.timedelta(days=3))
    assert picture_status.run_alerts(made) == []  # once
    assert _kinds() == [picture_status.ALERT_NEAR]
    assert len(mail.outbox) == 1


def test_ac4_the_alert_fires_once_when_the_stop_begins(seam, key):
    made = record()
    launched(LAUNCH)
    at(DEADLINE)
    assert picture_status.run_alerts(made) == [picture_status.ALERT_STOPPED]
    at(DEADLINE + dt.timedelta(days=2))
    assert picture_status.run_alerts(made) == []
    assert _kinds() == [picture_status.ALERT_STOPPED]  # the 7-day one is not sent after the deadline


def test_ac4_both_alerts_one_each_through_the_hourly_sweep(seam, key, monkeypatch):
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: record())
    launched(LAUNCH)
    for moment in (DEADLINE - dt.timedelta(days=6), DEADLINE - dt.timedelta(days=5), DEADLINE,
                   DEADLINE + dt.timedelta(hours=1)):
        at(moment)
        jobs.sweep()
    assert sorted(_kinds()) == [picture_status.ALERT_NEAR, picture_status.ALERT_STOPPED]


def test_ac4_the_alerts_hold_no_farmer_data_and_none_is_sent_in_other_states(seam, key):
    launched(LAUNCH)
    at(DEADLINE)
    picture_status.run_alerts(record())
    message = Alert.objects.get(kind=picture_status.ALERT_STOPPED).message
    assert "2027-02-10" in message
    assert not any(ch.isdigit() for ch in message.replace("2027-02-10", ""))  # no count, id or number
    Alert.objects.all().delete()
    # the three steps recorded: nothing to warn about; no key or not yet allowed: nothing either
    assert picture_status.run_alerts(record(**three_steps())) == []
    assert picture_status.run_alerts(record(lawyer_view={"reference": "", "date": ""})) == []


def test_ac4_no_alert_off_production_or_with_no_key():
    launched(LAUNCH)
    at(DEADLINE)
    assert picture_status.run_alerts(record()) == []
    jobs.sweep()
    assert _kinds() == []
    with picture_provider.use_test_provider():
        assert picture_status.run_alerts(record()) == []  # no key


def test_a_failing_alert_check_never_stops_the_sweep(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("made-up failure")

    monkeypatch.setattr(picture_status, "run_alerts", broken)
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}


# ------------------------------------------------------------- wording


EXPECTED_PART_NAMES = {
    "feeders": ("feeders", "vyombo vya chakula"),
    "drinkers": ("drinkers", "vyombo vya maji"),
    "layers": ("layer hens", "kuku wa mayai"),
    "broilers": ("broiler chickens", "kuku wa nyama"),
    "kienyeji": ("kienyeji chickens", "kuku wa kienyeji"),
    "house_layers": ("layer house", "banda la kuku wa mayai"),
    "house_broilers": ("broiler house", "banda la kuku wa nyama"),
    "house_kienyeji": ("kienyeji house", "banda la kuku wa kienyeji"),
    "feed_store": ("feed store", "stoo ya chakula"),
    "water_point": ("water point", "kituo cha maji"),
    "manure_shed": ("manure shed", "banda la samadi"),
    "clean_entry": ("clean entry with footbath", "mlango safi wenye dawa ya miguu"),
    "roof": ("iron-sheet roof", "paa la mabati"),
    "mesh": ("mesh wall", "ukuta wa wavu"),
    "dwarf": ("block dwarf wall", "ukuta mfupi wa matofali"),
}


def test_the_fifteen_part_names_equal_the_labels_task_047_sent_byte_for_byte():
    """S15: the labels of evidence/I002-TASK-047/fixtures.md, "Part names"."""
    names = {key[len("picture.part."):]: entry for key, entry in wording.ENTRIES.items()
             if key.startswith("picture.part.")}
    assert sorted(names) == sorted(EXPECTED_PART_NAMES)
    for part, (en, sw) in EXPECTED_PART_NAMES.items():
        assert names[part]["en"].encode() == en.encode() and names[part]["sw"].encode() == sw.encode(), part


def test_every_new_picture_line_has_both_languages_and_the_fixed_lines_are_exact():
    keys = ["picture.notice_keeping_unknown", "picture.notice_keeping_approved", "picture.illustration_only",
            "picture.could_not_make", "picture.being_made", "picture.show_button"]
    for key in keys:
        for lang in ("en", "sw"):
            assert wording.ENTRIES[key][lang].strip(), (key, lang)
    assert wording.text("picture.could_not_make", "en") == "The pictures could not be made now; use the measured drawing."
    assert "We do not yet know how long it keeps what it receives" in wording.text(
        "picture.notice_keeping_unknown", "en")
    assert "picture.band_not_your_size" in wording.ENTRIES


def test_ac2_a_provider_forced_into_the_slot_is_ignored_without_the_runner_marker(monkeypatch, settings):
    forged = picture_provider.TestProvider()
    picture_provider._current["provider"] = forged
    try:
        assert picture_provider.current() is forged  # inside the runner the marker holds
        monkeypatch.delenv("PYTEST_CURRENT_TEST")
        assert picture_provider.current() is picture_provider.REAL
        assert not picture_provider.is_production()
        monkeypatch.setenv("PYTEST_CURRENT_TEST", "made-up")
        settings.ENVIRONMENT = "production"
        assert picture_provider.current() is picture_provider.REAL
    finally:
        picture_provider._current["provider"] = picture_provider.REAL


# ------------------------------------------------ the gate at a new step 1 (AC1)


def test_ac1_every_new_step_1_asks_the_gate_once_and_a_repeat_does_not(monkeypatch, settings):
    import re

    from apps.planner import claude_money, standin
    from tests.planner_plan_fixtures import BASE

    seen = []
    real = picture_status.gate
    monkeypatch.setattr(picture_status, "gate", lambda *a, **k: seen.append(real(*a, **k)) or seen[-1])
    admitted = []
    real_admit = claude_money.admit
    monkeypatch.setattr(claude_money, "admit", lambda *a, **k: admitted.append(real_admit(*a, **k)) or admitted[-1])
    settings.PLANNER_PUBLIC = True
    standin.reset()
    page = Client().get("/planner/en/").content.decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    for _ in range(2):  # the second post is a repeat of the same token
        assert Client().post("/planner/en/submit/", {**BASE, "form_token": token}).status_code == 200
    assert seen == [picture_status.STAND_IN]
    assert admitted[0][1].picture_gate == picture_status.STAND_IN
    # with the gate "not yet allowed" the answer travels with the admission, for the pot (TASK-049)
    seen.clear(); admitted.clear()
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: record(lawyer_view={"reference": "", "date": ""}))
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY
    with picture_provider.use_test_provider():
        page = Client().get("/planner/en/").content.decode()
        token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
        Client().post("/planner/en/submit/", {**BASE, "form_token": token})
    assert seen == [picture_status.NOT_YET] and admitted[0][1].picture_gate == picture_status.NOT_YET


@pytest.mark.parametrize("state,marked", [
    ("no key", True), ("not yet allowed", True), ("stopped", True),
    ("allowed", False), ("stand-in", False),
])
def test_ac1_a_new_step_1_is_marked_no_pictures_under_no_key_not_yet_allowed_and_stopped(
        state, marked, monkeypatch, settings):
    """AC1: marked "no pictures" for good; nothing is set aside for pictures (no picture pot exists
    before TASK-049: the money ledger holds only the Claude hold and set-aside of the plan)."""
    import re

    from apps.core import policy
    from apps.planner import claude_money, plans, standin
    from apps.planner.models import ClaudeEntry, Plan
    from tests.planner_plan_fixtures import BASE

    settings.PLANNER_PUBLIC = True
    standin.reset()
    monkeypatch.setattr(picture_status, "gate", lambda *a, **k: state)
    page = Client().get("/planner/en/").content.decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    before = ClaudeEntry.objects.count()
    assert Client().post("/planner/en/submit/", {**BASE, "form_token": token}).status_code == 200
    with policy.system_scope("planner test: reading the row"):
        row = Plan.objects.get(token_hash=plans.token_hash(token))
        assert row.no_pictures is marked
        # nothing for pictures: the same entries as any plan, a Claude hold and one Claude set-aside
        assert ClaudeEntry.objects.count() == before + 2
        assert ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE).count() == 1
        # never cleared: a later open, a Confirm and a repeat leave the mark as it was
        Client().post("/planner/en/confirm/", {"form_token": token})
        Client().post("/planner/en/submit/", {**BASE, "form_token": token})
        assert Plan.objects.get(pk=row.pk).no_pictures is marked
    standin.reset()
