"""TASK-062 (I-002 SLICE-014, FR-013, FR-014, FR-018, ADR-012, ADR-013,
VER-024, VER-030, VER-207, VER-209): komy records wrong-plan and harm reports
as monthly counts; a harm report opens a harm pause in which no new plan, step
2 or picture starts while every link still opens.

AC1 the records and komy's page; AC2 the pause; AC3 a report landing between
the fast checks and the locked step, and two web processes with the worker on
one platform database; AC4 the fast-check order (printed as a table; run with
-s); AC5 the report actions; AC6 the two messages. Made-up data only
(CON-004); both stand-ins; no network, no key.
"""
import datetime as dt
import re
import subprocess
import sys
import threading
import time
import urllib.parse

import pytest
from django.db import connections, transaction
from django.test import Client

from apps.core import clock, policy
from apps.parties.models import Account
from apps.planner import (
    claude_money, harm, limits, picture_loop, picture_standin, picture_status, plans, standin, wording,
)
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeDay, ClaudeEntry, ClaudeMonth, DailyLimitCount, HarmPause,
    HarmTurnAwayCount, InvalidInputCount, OutcomeCount, Picture, PictureDay, PictureEntry,
    PictureHold, PictureLoop, PictureMonth, Plan, ReportCount,
)
from tests.test_content_backoffice import komy_client
from tests.test_content_reader_cookies import komy_signed_in_client
from tests.test_planner_concurrency import ROOT, Holders
from tests.test_planner_task036 import (
    VALUES, _plain, _wipe, busy, plan_rows, shown, state, submit,
)
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task051_money import CHEAP, confirmed, rows, states, tick, wipe
from tests.test_planner_task056 import OneWorker
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
JUNE = (2027, 6)
PAGE = "/komy/planner/"
REAL_ANSWER = picture_standin.answer


def _clean():
    wipe()
    for model in (OutcomeCount, DailyLimitCount, AddressTurnAwayCount, InvalidInputCount,
                  ReportCount, HarmPause, HarmTurnAwayCount, ClaudeDay):
        model.objects.all().delete()


@pytest.fixture(autouse=True)
def planner_world(settings, monkeypatch):
    for name in ("NAKURU_PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY", "NAKURU_PLANNER_STANDIN_MODE",
                 "NAKURU_PLANNER_FRONT_DOOR"):
        monkeypatch.delenv(name, raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100000"
    clock.set(clock.eat(*JUNE, 1, 9, 0))
    picture_loop.stop()
    standin.reset()
    standin.usage("0.03")
    picture_standin.reset()
    picture_standin.configure(usage=CHEAP)
    _clean()
    yield
    picture_loop.stop()
    standin.reset()
    picture_standin.reset()
    _clean()


def pause_shown(html, lang="en"):
    return wording.text("message_pause", lang) in _plain(html)


def confirm_paused(html, lang="en"):
    return wording.text("message_pause_confirm", lang) in _plain(html)


def money():
    """Every row and amount of both pots."""
    return tuple(list(model.objects.order_by("pk").values()) for model in
                 (ClaudeEntry, PictureEntry, PictureHold, PictureMonth, ClaudeDay, PictureDay))


def kept(before, *tokens):
    """TASK-063 (komy, K3): `before` with only the pressed plans' release time
    cleared on their two set-asides."""
    refs = {row(token).set_aside_ref for token in tokens}
    cleared = tuple([{**entry, "release_at": None} if entry["ref"] in refs else entry for entry in group]
                    for group in before[:2])
    return cleared + before[2:]


def days():
    return list(DailyLimitCount.objects.order_by("day").values())


def harm_turned():
    return sum(HarmTurnAwayCount.objects.values_list("turned_away", flat=True))


def requests():
    return standin.count(), len(picture_standin.requests())


def komy_page(komy):
    return komy_client(Client(), komy).get(PAGE).content.decode()


# ------------------------------------------------------------------ AC1

def test_ac1_two_wrong_plan_reports_and_a_harm_report_in_june(komy):
    token, _ = submit()
    for day, kind in ((5, "wrong_plan"), (12, "wrong_plan"), (20, "harm")):
        clock.set(clock.eat(*JUNE, day, 14, 0))
        client = komy_client(Client(), komy)      # his sign-in lasts 12 hours
        assert client.post(PAGE, {"report": kind}).status_code == 302
    page = client.get(PAGE).content.decode()
    assert "  2027-06: 2 wrong-plan reports, 1 harm report" in page
    assert "Harm pause: open since 2027-06-20 14:00" in page
    assert list(ReportCount.objects.values()) == [{"month": dt.date(2027, 6, 1), "wrong_plan": 2, "harm": 1}]
    assert list(HarmPause.objects.values()) == [
        {"id": 1, "state": "open", "opened_at": clock.eat(*JUNE, 20, 14, 0)}]
    # nothing about any plan or farmer: the columns are all there is
    columns = {m: sorted(f.name for f in m._meta.fields) for m in (ReportCount, HarmPause, HarmTurnAwayCount)}
    assert columns == {ReportCount: ["harm", "month", "wrong_plan"], HarmPause: ["id", "opened_at", "state"],
                       HarmTurnAwayCount: ["day", "turned_away"]}
    plan = row(token)
    main = re.search(r"<main>(.*?)</main>", page, re.S).group(1)
    for marker in (str(plan.id), plan.token_hash, token, str(plan.set_aside_ref), VALUES["county"],
                   "form_token", "/planner/"):
        assert marker not in main, marker


def test_ac1_an_empty_page_says_so_and_a_further_harm_report_keeps_the_start(komy):
    page = komy_page(komy)
    for line in ("No wrong-plan or harm report has been recorded.", "No harm pause is open.",
                 "No new plan has been turned away by the harm pause."):
        assert line in page
    assert page.count("None.") == 2
    harm.record(harm.HARM)
    started = HarmPause.objects.get().opened_at
    clock.set(clock.eat(2027, 7, 1, 8, 0))
    harm.record(harm.HARM)
    assert HarmPause.objects.get().opened_at == started and harm.paused()
    assert sorted(ReportCount.objects.values_list("month", "wrong_plan", "harm")) == [
        (dt.date(2027, 6, 1), 0, 1), (dt.date(2027, 7, 1), 0, 1)]


def test_ac1_a_wrong_plan_report_only_counts():
    harm.record(harm.WRONG_PLAN)
    assert not harm.paused() and shown(submit()[1])


def test_ac2_a_resuming_pause_still_counts_as_paused():
    harm.record(harm.HARM)
    HarmPause.objects.update(state=HarmPause.RESUMING)
    assert harm.paused() and pause_shown(submit()[1])


def test_the_report_takes_the_month_lock_with_no_month_row_yet():
    assert not ClaudeMonth.objects.exists()
    harm.record(harm.HARM)
    assert list(ClaudeMonth.objects.values_list("month", flat=True)) == [dt.date(2027, 6, 1)]


# ------------------------------------------------------------------ AC2

class Delayed:
    """The picture stand-in, held until released; counts the requests."""

    def __init__(self):
        self.gate = threading.Event()
        self.calls = 0
        self.lock = threading.Lock()

    def __call__(self, body):
        with self.lock:
            self.calls += 1
        self.gate.wait(60)
        return REAL_ANSWER(body)


def _until(condition, seconds=30):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "did not happen in time"
        time.sleep(0.05)


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_the_pause_stops_every_start_and_leaves_every_link_open(monkeypatch):
    delayed = Delayed()
    monkeypatch.setattr(picture_standin, "answer", delayed)
    clock.set(clock.eat(*JUNE, 20, 14, 0))
    earlier, _ = submit()                       # an earlier plan in step 1
    other, _ = submit(lang="sw")
    running = confirmed()                       # step 2: its pictures will be running
    PictureLoop.objects.get_or_create(id=1, defaults={"heartbeat_at": clock.now()})
    try:
        tick()
        _until(lambda: delayed.calls == 3)
        waiting = confirmed()                   # step 2: its pictures are wanted
        assert states(running) == [(Picture.RUNNING, "")] * 3 and states(waiting) == [(Picture.WANTED, "")] * 3
        harm.record(harm.HARM)
        asked = (standin.count(), delayed.calls)

        before, counted, plans_before = money(), days(), plan_rows()
        _, html = submit()
        assert pause_shown(html) and not shown(html) and not busy(html)
        assert (money(), days(), plan_rows()) == (before, counted, plans_before)
        for lang in LANGS:
            page = Client().get(f"/planner/{lang}/").content.decode()
            assert pause_shown(page, lang) and 'type="submit"' not in page
        for token, lang in ((earlier, "en"), (other, "sw")):
            visited = row(token).last_visit
            clock.advance(minutes=1)
            html = confirm(token, lang)
            assert confirm_paused(html, lang) and not busy(html, lang)
            assert wording.text("message_late", lang) not in _plain(html)
            assert row(token).state == Plan.STATE_PRELIMINARY and row(token).last_visit > visited
        assert (money(), days()) == (kept(before, earlier, other), counted)

        visited = row(earlier).last_visit
        clock.advance(minutes=1)
        assert Client().get(f"/planner/en/p/{earlier}/").status_code == 200
        assert row(earlier).last_visit == visited, "the link page records nothing"
        assert shown(open_plan(earlier)) and row(earlier).last_visit > visited

        tick()                                  # the wanted pictures are refused
        assert states(waiting) == [(Picture.FAILED, "paused")] * 3
        assert not PictureHold.objects.filter(
            pk__in=[p.attempt_ref for p in rows(waiting) if p.attempt_ref]).exists()
        assert PictureHold.objects.count() == 3

        delayed.gate.set()                      # the running ones finish, stored and settled
        _until(lambda: states(running) == [(Picture.MADE, "")] * 3)
        assert not PictureHold.objects.filter(state=PictureHold.OPEN).exists()
        assert all(h.cost_kes is not None for h in PictureHold.objects.all())

        # a visit queues nothing again; a step 2 plan still shows step 2
        for html in (open_plan(waiting), confirm(waiting)):
            assert wording.text("step2.title", "en") in _plain(html) and not confirm_paused(html)
        tick()
        assert states(waiting) == [(Picture.FAILED, "paused")] * 3

        clock.set(clock.eat(2027, 7, 1, 9, 0))
        assert harm.paused() and pause_shown(submit()[1]) and confirm_paused(confirm(earlier))
        assert (standin.count(), delayed.calls) == asked, "0 requests after the report"
        print(f"requests (Claude stand-in, picture stand-in) at the report {asked}, on 1 July "
              f"{(standin.count(), delayed.calls)}")
    finally:
        delayed.gate.set()


def test_ac2_help_changes_nothing_during_the_pause():
    token, _ = submit()
    harm.record(harm.HARM)
    before = row(token).last_visit
    clock.advance(minutes=1)
    response = Client().post("/planner/en/help/", {"form_token": token})
    assert shown(response.content.decode()) and row(token).last_visit == before


# ------------------------------------------------------------------ AC3

def _report_before(monkeypatch, module, name):
    """A harm report lands just before this locked step."""
    real = getattr(module, name)

    def step(*args, **kwargs):
        harm.record(harm.HARM)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, step)


def test_ac3_a_report_between_the_fast_checks_and_step_1s_locked_step(monkeypatch):
    submit()
    _report_before(monkeypatch, claude_money, "admit")
    before, counted, plans_before, asked = money(), days(), plan_rows(), requests()
    _, locked = submit()
    assert pause_shown(locked)
    assert (money(), days(), plan_rows(), requests()) == (before, counted, plans_before, asked)
    assert harm_turned() == 1
    _, fast = submit()
    assert fast == locked and harm_turned() == 2, "the same message"
    assert limits.in_use() == 0


def test_ac3_a_report_between_the_fast_checks_and_a_confirms_locked_step(monkeypatch):
    token, _ = submit()
    _report_before(monkeypatch, claude_money, "confirm_admit")
    before, counted, asked, visited = money(), days(), requests(), row(token).last_visit
    clock.advance(minutes=1)
    locked = confirm(token)
    assert confirm_paused(locked)
    assert (money(), days(), requests()) == (kept(before, token), counted, asked)
    assert row(token).state == Plan.STATE_PRELIMINARY and row(token).last_visit > visited
    assert confirm(token) == locked, "the same message"
    assert harm_turned() == 0, "only submits are counted"
    assert limits.in_use() == 0


def test_ac3_a_report_between_a_wanted_picture_and_its_admission(monkeypatch):
    held = []
    monkeypatch.setattr(picture_loop, "_dispatch", held.append)
    token = confirmed()
    _report_before(monkeypatch, picture_status, "gate")
    before, asked = money(), requests()
    tick()
    assert states(token) == [(Picture.FAILED, "paused")] * 3 and not held
    assert (money(), requests()) == (before, asked)


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac3_two_web_processes_and_the_worker_a_report_in_one_stops_the_other(komy):
    clock.reset()                               # the servers read the real clock
    month = clock.today_eat().replace(day=1)
    state(0, month=month)
    waiting = confirmed()                       # its pictures are wanted: no loop yet
    earlier, _ = submit()
    assert states(waiting) == [(Picture.WANTED, "")] * 3

    signed = komy_client(Client(), komy)
    cookies = "; ".join(f"{name}={morsel.value}" for name, morsel in signed.cookies.items())
    first, second = OneWorker(), OneWorker()
    results = {}

    def ask(server, method, path, body=None, headers=None):
        connection = server.http.HTTPConnection("127.0.0.1", server.port, timeout=130)
        try:
            connection.request(method, path, body=body,
                               headers={"Host": "localhost", "Connection": "close", **(headers or {})})
            response = connection.getresponse()
            return response.status, response.read().decode(), response.headers.get_all("Set-Cookie") or []
        finally:
            connection.close()

    def report():
        _, page, set_cookies = ask(first, "GET", PAGE, headers={"Cookie": cookies})
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
        jar = dict(part.split("=", 1) for part in cookies.split("; "))
        jar.update(dict(line.split(";", 1)[0].split("=", 1) for line in set_cookies))
        results["report"] = ask(
            first, "POST", PAGE, urllib.parse.urlencode({"report": "harm", "csrfmiddlewaretoken": token}),
            {"Content-Type": "application/x-www-form-urlencoded",
             "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items())})[0]

    def waiting_locks():
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
            return cursor.fetchone()[0]

    worker = None
    try:
        with first, second:
            before, counted, plans_before = money(), days(), plan_rows()
            # hold the month row: the report waits for it in one process, then a
            # submit that passed the fast checks in the other waits behind it
            reporter = threading.Thread(target=report)
            submitter = threading.Thread(target=lambda: results.update(locked=second.submit()))
            with transaction.atomic(using="default"):
                ClaudeMonth.objects.select_for_update().get(month=month)
                reporter.start()
                _until(lambda: waiting_locks() == 1)
                submitter.start()
                _until(lambda: waiting_locks() == 2)
                assert not HarmPause.objects.exists()
            reporter.join(60)
            submitter.join(60)
            assert results["report"] == 302 and harm.paused()
            assert pause_shown(results["locked"]) and not shown(results["locked"])
            assert (money(), days(), plan_rows()) == (before, counted, plans_before)
            # at once in both processes, the same page from the fast check
            assert first.submit() == results["locked"] and second.submit() == results["locked"]
            body = urllib.parse.urlencode({"form_token": earlier})
            status, html = second.request("POST", "/planner/en/confirm/", body)
            assert status == 200 and confirm_paused(html)

            worker = subprocess.Popen(
                [sys.executable, "manage.py", "worker", "--sleep", "1"], cwd=ROOT, env=first.env,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            _until(lambda: states(waiting) == [(Picture.FAILED, "paused")] * 3, 60)
        assert "Traceback" not in first.errors and "Traceback" not in second.errors
    finally:
        if worker is not None:
            worker.terminate()
            worker.wait(timeout=20)
            errors = worker.stderr.read().decode(errors="replace")
            worker.stderr.close()
            assert "Traceback" not in errors
    assert (money(), days(), plan_rows()) == (kept(before, earlier), counted, plans_before)
    assert not PictureHold.objects.exists() and harm_turned() == 3
    print("two processes and the worker: report in one, 0 starts and 0 entries in the other")


# ------------------------------------------------------------------ AC4

ROWS = [
    # state, paused, day count, address at 5, form, message, turned away (harm, day, address), invalid
    ("pause, day 60, address 5", True, 60, True, "good", "message_pause", (1, 0, 0), 0),
    ("no pause, day 60", False, 60, False, "good", "message_day_limit", (0, 1, 0), 0),
    ("no pause, day 60, address 5", False, 60, True, "good", "message_day_limit", (0, 1, 0), 0),
    ("no pause, address 5", False, 0, True, "good", "message_day_limit", (0, 0, 1), 0),
    ("day 60, invalid form", False, 60, False, "invalid", "fr009", (0, 0, 0), 1),
    ("pause, invalid form", True, 0, False, "invalid", "fr009", (0, 0, 0), 1),
    ("pause, four calls running", True, 0, False, "slots", "message_pause", (1, 0, 0), 0),
    ("pause, money pot full", True, 0, False, "full", "message_pause", (1, 0, 0), 0),
]


@pytest.mark.parametrize("name,paused,count,five,form,message,turned,invalid", ROWS,
                         ids=[r[0] for r in ROWS])
def test_ac4_the_order_of_the_fast_checks(name, paused, count, five, form, message, turned, invalid):
    visitor = Client(REMOTE_ADDR="192.0.2.77")
    if five:
        for _ in range(5):
            assert shown(submit(visitor)[1])
    DailyLimitCount.objects.update_or_create(day=clock.today_eat(), defaults={"starts": count})
    if paused:
        harm.record(harm.HARM)
    if form == "full":
        state(claude_money.cap_kes(), month=clock.today_eat().replace(day=1))
    values = {**VALUES, "length": ""} if form == "invalid" else VALUES
    before, plans_before, asked = money(), plan_rows(), requests()
    if form == "slots":
        with Holders(limits.MAX_CALLS):
            _, html = submit(visitor, values=values)
    else:
        _, html = submit(visitor, values=values)
    if message == "fr009":
        assert wording.refusal_text("fr009_heading", "en") in _plain(html)
        assert not pause_shown(html)
    else:
        assert wording.text(message, "en") in _plain(html)
    day = DailyLimitCount.objects.get(day=clock.today_eat())
    got = (harm_turned(), day.turned_away, sum(AddressTurnAwayCount.objects.values_list("turned_away", flat=True)))
    got_invalid = sum(InvalidInputCount.objects.values_list("count", flat=True))
    assert got == turned and got_invalid == invalid and day.starts == count
    assert (money(), plan_rows(), requests()) == (before, plans_before, asked)
    assert not sum(OutcomeCount.objects.values_list("turned_away", flat=True))
    print(f"| {name} | {message} | harm {got[0]}, day {got[1]}, address {got[2]}, invalid {got_invalid} |")


def test_ac4_a_second_tap_during_a_pause_shows_its_plan_and_komys_page_counts_the_turn_aways(komy):
    token, _ = submit()
    harm.record(harm.HARM)
    _, again = submit(token=token)
    assert shown(again) and harm_turned() == 0 and requests() == (1, 0)
    submit()
    submit()
    page = komy_page(komy)
    assert ("Turned away by the harm pause (East Africa Time).\nEach month:\n  2027-06: 2\n"
            "Each day:\n  2027-06-01: 2") in page


# ------------------------------------------------------------------ AC5

@pytest.mark.parametrize("kind", ["wrong_plan", "harm"])
def test_ac5_the_report_actions_need_komy_the_second_factor_and_the_form_token(world, kind):
    signed = komy_client(Client(), world.komy)
    strict = Client(enforce_csrf_checks=True)
    strict.cookies = signed.cookies
    page = strict.get(PAGE).content.decode()
    assert f'<input type="hidden" name="report" value="{kind}">' in page
    for body in ({"report": kind}, {"report": kind, "csrfmiddlewaretoken": "wrong"}):
        assert strict.post(PAGE, body).status_code == 403
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        response = signed_in_client(Client(), party, role).post(PAGE, {"report": kind})
        assert response.status_code in (302, 403), role
    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.post(PAGE, {"report": kind})
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"
    assert Client().post(PAGE, {"report": kind}).status_code == 302
    assert not ReportCount.objects.exists() and not HarmPause.objects.exists()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    assert strict.post(PAGE, {"report": kind, "csrfmiddlewaretoken": token}).status_code == 302
    counts = ReportCount.objects.get()
    assert (counts.wrong_plan, counts.harm) == ((1, 0) if kind == "wrong_plan" else (0, 1))
    assert HarmPause.objects.exists() == (kind == "harm")


@pytest.mark.parametrize("raw", ["", "other"])
def test_ac5_an_unknown_report_records_nothing(komy, raw):
    assert komy_client(Client(), komy).post(PAGE, {"report": raw, "rate": "999"}).status_code == 302
    assert not ReportCount.objects.exists() and not HarmPause.objects.exists()
    assert claude_money.current_rate() != 999


def test_ac5_the_form_protection_exemption_stays_on_the_public_planner_posts_only():
    from apps.planner import backoffice

    assert not getattr(backoffice.counts, "csrf_exempt", False)


# ------------------------------------------------------------------ AC6

@pytest.mark.parametrize("lang", LANGS)
def test_ac6_both_messages_come_from_the_wording_entries_in_the_pages_language(lang):
    token, _ = submit(lang=lang)
    harm.record(harm.HARM)
    marked = {**VALUES, "budget": "876543"}
    submitted = submit(lang=lang, values=marked)[1]
    pressed = confirm(token, lang)
    other = "sw" if lang == "en" else "en"
    for html, key in ((submitted, "message_pause"), (pressed, "message_pause_confirm")):
        entry = wording.ENTRIES[key]
        assert entry[lang] in _plain(html) and entry[other] not in _plain(html)
        assert f'<html lang="{lang}">' in html
        assert "876543" not in html and "876,543" not in html and VALUES["county"] not in html
    for key in ("message_pause", "message_pause_confirm"):
        for text in wording.ENTRIES[key].values():
            assert text.strip() and not any(c.isdigit() for c in text)
