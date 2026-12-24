"""TASK-052 (I-002 SLICE-012, ADR-020 (5), (6), VER-216 (7)): the Confirm request waits for its pictures at
most 110 seconds after the press, with the real picture loop and timed stand-ins (AC1; AC3 timing).

These tests take some minutes of real time: the Claude stand-in takes 45 seconds, the picture stand-in 35 or
150. Threads read committed rows, so the database is not wrapped in a test transaction. Made-up data only;
no network, no key.
"""
import threading
import time
from decimal import Decimal

import pytest

from apps.core import clock
from apps.planner import picture_loop, picture_standin, pictures, plans, standin, views, wording
from apps.planner.models import (
    ClaudeCost, ClaudeEntry, ClaudeEvent, ClaudeRate, Picture, PictureLoop, PictureMonth,
)
from tests.test_planner_task029 import _plain
from tests.test_planner_task037 import confirm, is_step2, row
from tests.test_planner_task051_loop import Standin, job, made, until
from tests.test_planner_task051_money import counted, rows, states, unconfirmed, world  # noqa: F401
from tests.test_planner_task052_page import imgs, post

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "audit", "planner"])


class Slow(Standin):
    """The picture stand-in, timed: each call waits on an event so a test can end it."""

    def __init__(self):
        super().__init__()
        self.end = threading.Event()

    def __call__(self, body):
        self.end.wait(self.seconds)
        seconds, self.seconds = self.seconds, 0
        try:
            return super().__call__(body)
        finally:
            self.seconds = seconds


@pytest.fixture
def pictures_standin(monkeypatch):
    calls = Slow()
    monkeypatch.setattr(picture_standin, "answer", calls)
    yield calls
    calls.end.set()
    end = time.monotonic() + 30
    picture_loop.stop()
    # a call thread outlives its plan (a delete during the wait): none may still write while the tables are flushed
    for thread in [t for t in threading.enumerate() if t.name == "picture-call"]:
        thread.join(max(0.0, end - time.monotonic()))


def live_loop():
    """The real clock (the heartbeat is watched), a made-up rate and a running loop."""
    clock.reset()
    ClaudeRate.objects.create(kes_per_usd=Decimal("100"), set_at=clock.now())
    token = unconfirmed()
    assert job() == 1
    until(lambda: PictureLoop.objects.get(id=1).beaten >= 1)
    return token


def timed_confirm(token):
    began = time.monotonic()
    page = confirm(token)
    return page, time.monotonic() - began


def text(key):
    return _plain(wording.text(key, "en"))


def money_of_confirm(token):
    """Confirm, and what it recorded: the Claude cost, its hold and the plan's set-aside."""
    holds = set(ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).values_list("ref", flat=True))
    costs = set(ClaudeCost.objects.values_list("ref", flat=True))
    page, seconds = timed_confirm(token)
    aside = ClaudeEntry.objects.get(ref=row(token).set_aside_ref)
    money = (
        [(c.usd, c.kes) for c in ClaudeCost.objects.exclude(ref__in=costs)],
        [(h.state, h.usd) for h in ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).exclude(ref__in=holds)],
        (aside.state, aside.usd),
        sorted(ClaudeEvent.objects.filter(entry_ref=aside.ref).values_list("kind", flat=True)),
    )
    return page, seconds, money


@pytest.mark.parametrize("claude_seconds", [45, 0])
def test_ac1_all_pictures_arrive_with_the_confirm_page(pictures_standin, monkeypatch, claude_seconds):
    pictures_standin.seconds = 35
    token = live_loop()
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", str(claude_seconds))
    standin.reset()
    standin.usage("0.03")
    page, seconds, waited = money_of_confirm(token)
    print(f"TASK-052 timing: Claude {claude_seconds} s, pictures 35 s: page after {seconds:.1f} s")
    assert is_step2(token) and len(imgs(page)) == 3 and 35 <= seconds <= 120
    assert text("picture.being_made") not in _plain(page)
    assert counted().get("page all") == 1 and "page miss" not in counted()
    # the money the wait path recorded is what a Confirm that does not wait records
    other = unconfirmed()
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", "0")
    monkeypatch.setattr(pictures, "loop_alive", lambda: False)
    _, seconds, unwaited = money_of_confirm(other)
    assert is_step2(other) and seconds < 20 and waited == unwaited
    costs, holds, aside, events = waited
    assert len(costs) == 1 and costs[0][0] == Decimal("0.03") and [h[0] for h in holds] == [ClaudeEntry.SETTLED]
    assert aside[0] == ClaudeEntry.RELEASED and ClaudeEvent.BY_SHOWN in events


def test_ac1_a_150_second_standin_is_not_waited_past_110_seconds(pictures_standin, monkeypatch):
    pictures_standin.seconds = 150
    token = live_loop()
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", "45")
    standin.reset()
    standin.usage("0.03")
    page, seconds = timed_confirm(token)
    print(f"TASK-052 timing: Claude 45 s, pictures 150 s: page after {seconds:.1f} s")
    assert is_step2(token) and 100 <= seconds <= 110 and not imgs(page)
    assert text("picture.being_made") in _plain(page) and text("picture.show_button") in _plain(page)
    assert counted().get("page miss") == 1 and "page all" not in counted()
    moved = row(token).last_visit
    began = time.monotonic()
    shown = post("show", token)
    assert time.monotonic() - began < 5 and text("picture.being_made") in _plain(shown)
    assert row(token).last_visit > moved
    assert counted().get("page miss") == 1


def test_ac1_the_wait_moves_the_last_visit_once_and_holds_no_lock(pictures_standin):
    pictures_standin.seconds = 8
    token = live_loop()
    seen = []

    def watch():                        # another connection takes the plan row's lock during the wait
        from django.db import connections, transaction

        from apps.core import policy
        from apps.planner.models import Plan
        try:
            time.sleep(4)
            with policy.system_scope("planner test: the row during the wait"):
                with transaction.atomic(using="planner"):
                    found = Plan.objects.select_for_update(nowait=True).get(token_hash=plans.token_hash(token))
                    seen.append((found.state, found.last_visit))
        finally:
            connections.close_all()

    watcher = threading.Thread(target=watch)
    watcher.start()
    page, seconds = timed_confirm(token)
    watcher.join()
    assert len(imgs(page)) == 3 and 8 <= seconds < 30
    assert seen == [("step2", row(token).last_visit)]


def test_ac1_a_plan_deleted_during_the_wait_answers_expired(pictures_standin):
    pictures_standin.seconds = 20
    token = live_loop()

    def delete():
        from django.db import connections
        try:
            time.sleep(4)
            plans.delete_now(plans.lookup(token))
        finally:
            connections.close_all()

    deleter = threading.Thread(target=delete)
    deleter.start()
    page, seconds = timed_confirm(token)
    deleter.join()
    assert "expired" in _plain(page).lower() and seconds < 20 and not Picture.objects.exists()


def test_ac3_a_failing_standin_never_delays_step_2(pictures_standin, monkeypatch):
    token = live_loop()
    monkeypatch.setattr(picture_standin, "answer", lambda body: (503, None, b"{}"))
    page, seconds = timed_confirm(token)
    assert is_step2(token) and seconds < 20 and not imgs(page)
    assert _plain(page).count(text("picture.could_not_make")) == 3
    assert text("picture.show_button") not in _plain(page) and states(token) == [("failed", "short")] * 3
    assert counted().get("page miss") == 1


def test_ac3_over_budget_lays_the_page_out_without_waiting(pictures_standin):
    token = live_loop()
    PictureMonth.objects.update(budget_kes=Decimal("0"))
    page, seconds = timed_confirm(token)
    assert seconds < 20 and states(token) == [("failed", "over budget")] * 3
    assert _plain(page).count(text("picture.could_not_make")) == 3 and pictures_standin.done == 0


def test_ac1_a_silent_standin_still_gives_step_2_within_the_wait(pictures_standin, monkeypatch):
    """The wait's end, with a shortened limit: the page comes with "being made"."""
    monkeypatch.setattr(views, "PICTURE_WAIT_SECONDS", 6)
    pictures_standin.seconds = 120
    token = live_loop()
    page, seconds = timed_confirm(token)
    assert 6 <= seconds < 15 and text("picture.being_made") in _plain(page)
    assert made() == 0 and len(rows(token)) == 3
