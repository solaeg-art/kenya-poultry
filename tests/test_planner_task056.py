"""TASK-056 (I-002 SLICE-013, FR-018, ADR-013, VER-030, VER-207): at most 60
new step 1 plans reach Claude in one East Africa Time day; the next new submit
gets the daily-limit message, with no request, plan or money entry; Confirm,
step 2, opening and pictures carry on; komy's page counts the turn-aways.

AC1 one process and a moved clock; AC2 two web processes and the worker on one
platform database; AC3 nothing written for a refused start; AC4 the message;
AC5 komy's page. Made-up data only (CON-004); the stand-in; no network, no key.
The count at each step of the fixtures is printed (run with -s).
"""
import datetime as dt
import subprocess
import sys
import threading
import time
from decimal import Decimal

import pytest
from django.db import connections, transaction
from django.test import Client

from apps.core import clock
from apps.planner import claude_money, limits, standin, wording
from apps.planner.models import (
    ClaudeCost, ClaudeEntry, ClaudeMonth, DailyLimitCount, OutcomeCount, PictureEntry,
    PictureMonth,
)
from tests.test_content_backoffice import komy_client
from tests.test_planner_concurrency import ROOT, Holders, _compose_command
from tests.test_planner_task036 import (
    VALUES, TwoWorkers, _plain, _wipe, busy, paused, plan_rows, shown, state, submit, token_from,
)
from tests.test_planner_task037 import confirm, is_step2, open_plan

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
# The fixture's days: the earlier plan's, then the full day, then the next.
EARLIER = (2027, 1, 11)
FULL = (2027, 1, 12)
WITHHELD_REPLY = "[space]\nThe house holds 999 birds.\n[money]\nFeed."


def _clean():
    _wipe()
    for model in (OutcomeCount, DailyLimitCount, PictureEntry, PictureMonth):
        model.objects.all().delete()


@pytest.fixture(autouse=True)
def planner_world(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    _clean()
    yield
    standin.reset()
    _clean()


def day_message(html, lang="en"):
    return wording.text("message_day_limit", lang) in _plain(html)


def day(parts=FULL):
    return dt.date(*parts)


def asked(parts=FULL):
    """The day's count of new starts, the number held to 60."""
    row = DailyLimitCount.objects.filter(day=day(parts)).first()
    return 0 if row is None else row.starts


def turned(parts=FULL):
    row = DailyLimitCount.objects.filter(day=day(parts)).first()
    return 0 if row is None else row.turned_away


def set_count(number, date=None):
    DailyLimitCount.objects.update_or_create(day=date or clock.today_eat(), defaults={"starts": number})


def money():
    """Every row and amount of both pots."""
    return tuple(list(model.objects.order_by("pk").values()) for model in
                 (ClaudeEntry, ClaudeCost, ClaudeMonth, PictureEntry, PictureMonth))


def fill_claude_pot():
    state(claude_money.cap_kes(), month=clock.today_eat().replace(day=1))


def pass_fast_check(monkeypatch):
    """The fast check sees room, so the locked step is the one to refuse."""
    monkeypatch.setattr(claude_money, "fast_verdict", lambda: claude_money.OK)


def step(label):
    print(f"count at {label}: started {asked()}, turned away {turned()}")


# ------------------------------------------------------------------ AC1, AC5

def test_ac1_sixty_starts_then_the_61st_gets_the_message_and_the_count_starts_again(
        settings, monkeypatch, komy):
    clock.set(clock.eat(*EARLIER, 9, 0))
    earlier, html = submit()
    assert shown(html) and asked(EARLIER) == 1

    clock.set(clock.eat(*FULL, 8, 0))
    step("the start of the day")
    assert asked() == 0

    # turned away before any request: none of these moves the count
    _, html = submit(values={**VALUES, "length": ""})
    assert not shown(html) and asked() == 0
    step("an invalid answer")
    with Holders(limits.MAX_CALLS):
        _, html = submit()
    assert busy(html) and asked() == 0
    step("the four-call busy message")
    with monkeypatch.context() as patch:
        settings.PLANNER_CLAUDE_CAP_KES = "1"
        pass_fast_check(patch)
        _, html = submit()
        settings.PLANNER_CLAUDE_CAP_KES = None
    assert paused(html) and asked() == 0
    step("the money pause at the locked step")
    assert standin.count() == 1                       # the earlier plan's only

    # sixty starts that reach the stand-in: shown, erring, silent and withheld
    modes = ["good"] * 40 + ["error"] * 8 + ["silent"] * 6 + ["withheld"] * 6
    for number, mode in enumerate(modes, start=1):
        if mode == "withheld":
            standin.script(WITHHELD_REPLY)
        else:
            standin.behave(mode)
        settings.PLANNER_BUDGET_SECONDS = 0.2 if mode == "silent" else 90
        token, html = submit(Client(REMOTE_ADDR=f"192.0.2.{number}"))
        assert shown(html) if mode == "good" else busy(html), (number, mode)
        assert asked() == number
        step(f"start {number} ({mode})")
        if number == 1:
            _, again = submit(token=token)            # a second tap, same token
            assert shown(again) and asked() == 1
            step("a second tap with the same token")
    standin.behave("good")
    assert asked() == 60 and standin.count() == 61
    assert (OutcomeCount.objects.get(day=day()).withheld,
            OutcomeCount.objects.get(day=day()).not_made) == (6, 14)

    clock.set(clock.eat(*FULL, 15, 0))
    before, rows = money(), plan_rows()
    outcomes = list(OutcomeCount.objects.order_by("day").values())
    _, html = submit()
    assert day_message(html) and not shown(html) and not paused(html) and not busy(html)
    assert standin.count() == 61, "no request for the 61st"
    assert plan_rows() == rows and money() == before
    assert list(OutcomeCount.objects.order_by("day").values()) == outcomes, "counted as nothing else"
    assert (asked(), turned()) == (60, 1)
    step("the 61st submit")

    # a second tap of an earlier day's plan is shown, not turned away
    _, html = submit(token=earlier)
    assert shown(html) and (asked(), turned()) == (60, 1)

    # an earlier plan carries on
    confirmed = confirm(earlier)
    assert is_step2(earlier)
    opened = open_plan(earlier)
    pictures = Client().post("/planner/en/show/", {"form_token": earlier}).content.decode()
    for html in (confirmed, opened, pictures):
        assert not day_message(html) and not paused(html) and not busy(html)
    assert "<h1>" in opened and "<h1>" in pictures
    assert (asked(), turned()) == (60, 1)
    # "Asked for" counts the Confirm too, as before; the day's limit does not
    assert OutcomeCount.objects.get(day=day()).requested == 61
    step("after Confirm, step 2, open and show pictures")

    # AC5: komy's page equals the fixture and counts the turn-away as nothing else
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    assert "Turned away by the daily limit across Kenya" in page
    assert "  2027-01: 1\n" in page and "  2027-01-12: 1" in page
    assert "<td>2027-01-12</td><td>61</td><td>6</td><td>14</td><td>1</td>" in page.replace("\n", "")

    clock.set(clock.eat(2027, 1, 13, 0, 0))
    new_day = (2027, 1, 13)
    assert asked(new_day) == 0
    _, html = submit()
    assert shown(html) and asked(new_day) == 1 and asked() == 60 and turned(new_day) == 0
    print(f"count at 00:00 EAT the next day, after one submit: started {asked(new_day)}")


def test_the_count_changes_at_midnight_east_africa_time_not_utc():
    clock.set(clock.eat(*FULL, 23, 59, 59))
    set_count(60)
    assert day_message(submit()[1])
    clock.set(clock.eat(2027, 1, 13, 0, 0))           # 21:00 UTC on the 12th
    assert shown(submit()[1])


def test_with_the_switch_off_nothing_is_counted(settings):
    set_count(60)
    settings.PLANNER_PUBLIC = False
    Client().post("/planner/en/submit/", {**VALUES, "form_token": "0" * 64})
    assert (asked((2027, 1, 11)), turned((2027, 1, 11))) == (60, 0)


# ------------------------------------------------------------------ AC3

@pytest.mark.parametrize("path", ["fast", "locked"])
@pytest.mark.parametrize("full", ["neither", "claude", "pictures"])
def test_ac3_a_start_refused_for_the_sixty_writes_nothing_in_either_pot(monkeypatch, settings, path, full):
    assert shown(submit()[1])                         # so both pots hold rows
    set_count(60)
    if full == "claude":
        fill_claude_pot()
    elif full == "pictures":
        settings.PLANNER_PICTURE_BUDGET_KES = "1"
        PictureMonth.objects.all().delete()
    if path == "locked":
        monkeypatch.setattr(limits, "day_full", _full_only_inside(monkeypatch))
    before, rows = money(), plan_rows()
    _, html = submit()
    assert day_message(html) and standin.count() == 1
    assert money() == before and plan_rows() == rows
    assert asked((2027, 1, 11)) == 60 and turned((2027, 1, 11)) == 1
    assert limits.in_use() == 0


def _full_only_inside(monkeypatch):
    """The limit read sees room on the submit's first look only, so the locked
    step's own read is the one that refuses (both pots are checked there)."""
    pass_fast_check(monkeypatch)
    real, calls = limits.day_full, []

    def day_full(date=None):
        calls.append(date)
        return False if len(calls) == 1 else real(date)

    return day_full


@pytest.mark.parametrize("pot", ["claude", "pictures"])
def test_ac3_a_start_refused_for_money_at_the_locked_step_does_not_raise_the_count(
        monkeypatch, settings, pot):
    set_count(59)
    if pot == "claude":
        fill_claude_pot()
    else:
        settings.PLANNER_PICTURE_BUDGET_KES = "1"
    pass_fast_check(monkeypatch)
    _, html = submit()
    assert paused(html) and standin.count() == 0
    assert (asked((2027, 1, 11)), turned((2027, 1, 11))) == (59, 0)
    assert not ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).exists()


def test_ac3_the_locked_step_itself_refuses_at_sixty_and_raises_the_count_only_when_it_lets_through():
    set_count(59)
    assert claude_money.admit()[0] == claude_money.OK and asked((2027, 1, 11)) == 60
    before = money()
    assert claude_money.admit() == (claude_money.DAY_FULL, None)
    assert money() == before and asked((2027, 1, 11)) == 60


def test_ac3_the_count_is_raised_in_the_locked_steps_own_transaction_on_the_platform_database(monkeypatch):
    """A failure right after the raise takes the raise back with the hold and
    the set-aside: they are one transaction."""
    table = DailyLimitCount._meta.db_table
    assert table in connections["default"].introspection.table_names()
    assert table not in connections["planner"].introspection.table_names()
    set_count(7)
    real = limits.count_start

    def raise_after(date):
        real(date)
        raise RuntimeError("made-up failure after the raise")

    monkeypatch.setattr(limits, "count_start", raise_after)
    with pytest.raises(RuntimeError):
        claude_money.admit()
    assert asked((2027, 1, 11)) == 7
    assert not ClaudeEntry.objects.exists() and not PictureEntry.objects.exists()


# ------------------------------------------------------------------ AC4

@pytest.mark.parametrize("lang", LANGS)
def test_ac4_the_same_message_from_both_places_holds_nothing_typed(monkeypatch, lang):
    typed = {**VALUES, "budget": "987654", "length": "43.21"}
    entry = wording.ENTRIES["message_day_limit"]
    assert set(entry) == {"en", "sw"} and "{" not in entry["en"] + entry["sw"]
    assert wording.DATA["approval"]["status"] == "unapproved"
    clock.set(clock.eat(*FULL, 15, 0))
    set_count(60)
    _, fast = submit(lang=lang, values=typed)
    set_count(59)
    with monkeypatch.context() as patch:
        # another start takes the last place between the two checks
        real = claude_money.fast_verdict

        def someone_else_starts():
            set_count(60)
            return real()

        patch.setattr(claude_money, "fast_verdict", someone_else_starts)
        _, locked = submit(lang=lang, values=typed)
    for html in (fast, locked):
        assert day_message(html, lang) and f'<html lang="{lang}"' in html
        assert "987654" not in html and "987,654" not in html and "43.21" not in html
        assert f'href="/planner/{lang}/"' in html
    assert fast == locked
    assert (asked(), turned()) == (60, 2) and standin.count() == 0 and plan_rows() == 0


# ------------------------------------------------------------------ AC5

def test_ac5_komys_page_shows_the_turn_aways_per_day_and_month(komy):
    set_count(60, dt.date(2026, 12, 30))
    for moment, times in (((2026, 12, 30), 2), (EARLIER, 0), (FULL, 3)):
        clock.set(clock.eat(*moment, 9, 0))
        for _ in range(times):
            set_count(60)
            assert day_message(submit()[1])
    client = komy_client(Client(), komy)
    page = client.get("/komy/planner/").content.decode()
    assert ("Turned away by the daily limit across Kenya (East Africa Time).\n"
            "Each month:\n  2027-01: 3\n  2026-12: 2\n"
            "Each day:\n  2027-01-12: 3\n  2026-12-30: 2") in page
    assert "/planner/" not in page.split("Turned away by the daily limit", 1)[1].split("</p>")[0]
    DailyLimitCount.objects.all().delete()
    page = client.get("/komy/planner/").content.decode()
    assert "No new plan has been turned away by the daily limit across Kenya." in page


# ------------------------------------------------------------------ AC2

class OneWorker(TwoWorkers):
    """One web process: the compose web command with a single worker, so two
    of these are two web processes against one platform database."""

    def __enter__(self):
        import http.client

        self.http = http.client
        command = _compose_command(self.port)
        command[command.index("--workers") + 1] = "1"
        self.process = subprocess.Popen(
            command, cwd=ROOT, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if self.request("GET", "/planner/en/")[0] == 200:
                    return self
            except OSError:
                pass
            time.sleep(0.5)
        self.__exit__()
        raise AssertionError(f"the server did not start: {self.errors[-1500:]}")


def _waiting_for_a_lock():
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
        return cursor.fetchone()[0]


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_two_web_processes_and_the_worker_start_exactly_one_at_59_and_the_count_outlives_restarts():
    clock.reset()                        # the servers read the real clock
    today = clock.today_eat()
    month = today.replace(day=1)
    state(0, month=month)
    set_count(59, today)

    def count():
        return DailyLimitCount.objects.get(day=today).starts

    first, second = OneWorker(), OneWorker()
    worker = subprocess.Popen(
        [sys.executable, "manage.py", "worker", "--sleep", "1"], cwd=ROOT, env=first.env,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    results = {}

    def go(name, server):
        results[name] = server.submit()

    try:
        with first, second:
            threads = [threading.Thread(target=go, args=item)
                       for item in (("first", first), ("second", second))]
            # hold the month row: both submits pass the fast check at 59 and
            # meet at the locked step, one in each web process
            with transaction.atomic(using="default"):
                ClaudeMonth.objects.select_for_update().get(month=month)
                for thread in threads:
                    thread.start()
                deadline = time.monotonic() + 30
                while _waiting_for_a_lock() < 2 and time.monotonic() < deadline:
                    time.sleep(0.1)
                assert _waiting_for_a_lock() == 2 and count() == 59
            for thread in threads:
                thread.join(60)
            plain = {name: _plain(html) for name, html in results.items()}
            started = [name for name, text in plain.items() if wording.text("plan_title", "en") in text]
            refused = [name for name, html in results.items() if day_message(html)]
            assert len(started) == 1 and len(refused) == 1 and started != refused, plain
            assert count() == 60 and plan_rows() == 1
            assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).count() == 1
            locked_page = results[refused[0]]
            fast_page = first.submit()
            assert day_message(fast_page) and fast_page == locked_page
            assert day_message(second.submit())
            print(f"two processes: 59, then two at once: 1 started, 1 refused, count {count()}")
        assert "Traceback" not in first.errors and "Traceback" not in second.errors

        with OneWorker() as again_first, OneWorker() as again_second:
            assert day_message(again_first.submit()) and day_message(again_second.submit())
        assert "Traceback" not in again_first.errors and "Traceback" not in again_second.errors
        assert worker.poll() is None, "the worker ran throughout"
    finally:
        worker.terminate()
        worker.wait(timeout=20)
        errors = worker.stderr.read().decode(errors="replace")
        worker.stderr.close()
    assert "Traceback" not in errors
    assert count() == 60 and plan_rows() == 1
    assert DailyLimitCount.objects.get(day=today).turned_away == 5
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).count() == 1
    print(f"after both web processes restarted: count {count()}, turned away 5")
