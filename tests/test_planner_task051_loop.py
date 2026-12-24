"""TASK-051 (I-002 SLICE-012, ADR-020 (1), VER-216 (1), (2)): the real loop and
call threads: the timings, a killed loop, hung loops and late results (AC1
timing part, AC2, AC3).

The stand-in is timed (SRC-066 measured about 33 seconds a picture) or made to
hang by the test, so these tests take some minutes of real time. Threads read
committed rows, so the database is not wrapped in a test transaction. Made-up
data only; no network, no key.
"""
import threading
import time
from decimal import Decimal

import pytest

from apps.core import clock, jobs as core_jobs
from apps.core.models import Alert
from apps.planner import picture_loop, picture_standin
from apps.planner.models import Picture, PictureHold, PictureLease, PictureLoop, PictureMonth
from tests.test_planner_task051_money import (  # noqa: F401 - `world` is this module's fixture too
    check_budget, confirmed, counted, recorded, states, world,
)

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "audit", "planner"])

REAL_ANSWER = picture_standin.answer


class Standin:
    """The stand-in, timed or held, with the number of calls at once."""

    def __init__(self):
        self.seconds = 0
        self.gates = []          # one per held call, in call order
        self.hold_calls = False
        self.lock = threading.Lock()
        self.running = self.most = self.done = 0

    def __call__(self, body):
        with self.lock:
            self.running += 1
            self.most = max(self.most, self.running)
            gate = threading.Event()
            self.gates.append(gate)
        try:
            if self.hold_calls:
                gate.wait(120)
            time.sleep(self.seconds)
            return REAL_ANSWER(body)
        finally:
            with self.lock:
                self.running -= 1
                self.done += 1

    def release(self):
        for gate in self.gates:
            gate.set()


@pytest.fixture
def standin_calls(monkeypatch):
    made = Standin()
    monkeypatch.setattr(picture_standin, "answer", made)
    monkeypatch.setattr(picture_loop, "WAKE_SECONDS", 1.0)
    yield made
    made.release()
    end = time.monotonic() + 30
    while made.running and time.monotonic() < end:
        time.sleep(0.1)
    picture_loop.stop()


def until(condition, seconds=20):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "did not happen in time"
        time.sleep(0.1)


def made():
    return Picture.objects.filter(state=Picture.MADE).count()


def job():
    return picture_loop.ensure()["started"]


def generation():
    return PictureLoop.objects.get(id=1).generation


# ----------------------------------------------------------------- AC1


@pytest.mark.parametrize("plans, bound", [(1, 60), (2, 85)])
def test_ac1_stored_in_time_with_a_35_second_standin(standin_calls, plans, bound):
    standin_calls.seconds = 35
    for _ in range(plans):
        confirmed()
    began = time.monotonic()
    assert job() == 1
    until(lambda: standin_calls.running == 3)
    started = time.monotonic()
    ran = core_jobs.run_due(only={"sms_send"})
    assert ran == {"sms_send": True} and time.monotonic() - started < 5
    until(lambda: made() == 3 * plans, bound)
    assert time.monotonic() - began <= bound and standin_calls.most == 3
    until(lambda: not PictureLease.objects.exists())
    check_budget()


# ----------------------------------------------------------------- AC2


def test_ac2_a_killed_loop_is_restarted_and_its_picture_is_paid_once(standin_calls, monkeypatch):
    standin_calls.hold_calls = True
    confirmed()
    job()
    until(lambda: len(standin_calls.gates) == 3)
    first = picture_loop._thread
    real_tick = picture_loop.tick

    def killed(generation):
        raise SystemExit

    monkeypatch.setattr(picture_loop, "tick", killed)
    until(lambda: not first.is_alive())
    monkeypatch.setattr(picture_loop, "tick", real_tick)
    clock.advance(minutes=1)
    assert job() == 1 and generation() == 2
    clock.advance(minutes=4)
    until(lambda: Picture.objects.filter(state=Picture.FAILED).count() == 3)
    assert recorded() == 18 and not PictureLease.objects.exists()
    standin_calls.release()            # the late answers: neither stored nor paid
    until(lambda: standin_calls.done == 3)
    time.sleep(1)
    assert recorded() == 18 and made() == 0 and counted()["estimated"] == 3


def test_ac2_hung_loops_are_replaced_then_reported(standin_calls, monkeypatch):
    standin_calls.hold_calls = True    # calls that do not return
    confirmed()
    wake = threading.Event()
    hung = set()
    real_stop_holds = picture_loop.stop_holds
    hang = {"generations": set()}

    def stop_holds():                  # a hang outside the call, after the heartbeat
        mine = picture_loop.PictureLoop.objects.get(id=1).generation
        if mine in hang["generations"]:
            hung.add(mine)
            wake.wait(120)
        real_stop_holds()

    monkeypatch.setattr(picture_loop, "stop_holds", stop_holds)
    job()
    until(lambda: len(standin_calls.gates) == 3)
    first = picture_loop._thread
    hang["generations"] = {1}
    until(lambda: 1 in hung)
    clock.advance(minutes=1)
    assert job() == 0, "not yet 2 minutes"
    clock.advance(minutes=1)
    assert job() == 1 and generation() == 2
    until(lambda: PictureLoop.objects.get(id=1).beaten == 2)
    clock.advance(minutes=3)           # 5 minutes after the attempts started
    until(lambda: Picture.objects.filter(state=Picture.FAILED).count() == 3)
    assert recorded() == 18 and not PictureLease.objects.exists()
    standin_calls.release()            # late results of the hung loop's calls
    until(lambda: standin_calls.done == 3)
    time.sleep(1)
    assert recorded() == 18 and made() == 0 and PictureHold.objects.count() == 3

    second = picture_loop._thread
    hang["generations"] = {2}
    until(lambda: 2 in hung)
    real_tick = picture_loop.tick
    stuck = threading.Event()

    def tick(mine):                    # the replacement hangs before its first beat
        if mine >= 3:
            stuck.wait(120)
            return False
        return real_tick(mine)

    monkeypatch.setattr(picture_loop, "tick", tick)
    clock.advance(minutes=2)
    assert job() == 1 and generation() == 3
    clock.advance(minutes=2)
    assert job() == 0, "one replacement until it has beaten"
    assert not Alert.objects.filter(kind="picture_loop_stalled").exists()
    clock.advance(minutes=6)
    job()
    clock.advance(minutes=1)
    job()
    assert Alert.objects.filter(kind="picture_loop_stalled").count() == 1
    wake.set()                         # the hung loops wake and exit
    stuck.set()
    until(lambda: not first.is_alive() and not second.is_alive())


# ----------------------------------------------------------------- AC3


def test_ac3_a_140_second_call_keeps_the_heartbeat_and_starts_no_replacement(standin_calls):
    standin_calls.seconds = 140
    confirmed()
    clock.reset()                      # real time: the heartbeat is watched
    job()
    until(lambda: standin_calls.running == 3)
    oldest, checked = 0.0, time.monotonic()
    while standin_calls.done < 3:
        oldest = max(oldest, (clock.now() - PictureLoop.objects.get(id=1).heartbeat_at).total_seconds())
        if time.monotonic() - checked >= 60:
            assert job() == 0
            checked = time.monotonic()
        time.sleep(1)
    until(lambda: made() == 3)
    assert oldest < 5 and generation() == 1
    # under the real clock the month is today's
    assert sum(m.recorded_kes for m in PictureMonth.objects.all()) == Decimal("10.62")


def test_ac3_a_call_that_returns_before_it_is_stopped_is_stored_by_any_generation(standin_calls, monkeypatch):
    standin_calls.hold_calls = True
    confirmed()
    wake = threading.Event()
    real_stop_holds = picture_loop.stop_holds
    hang, hung = [], threading.Event()

    def stop_holds():
        if hang and picture_loop.PictureLoop.objects.get(id=1).generation == 1:
            hung.set()
            wake.wait(120)
        real_stop_holds()

    monkeypatch.setattr(picture_loop, "stop_holds", stop_holds)
    job()
    until(lambda: len(standin_calls.gates) == 3)
    hang.append(True)
    assert hung.wait(10)
    clock.advance(minutes=2)
    assert job() == 1 and generation() == 2
    until(lambda: PictureLoop.objects.get(id=1).beaten == 2)
    standin_calls.release()
    until(lambda: made() == 3)
    time.sleep(2)                      # the new generation takes none of them again
    assert len(standin_calls.gates) == 3 and recorded() == Decimal("10.62")
    assert PictureHold.objects.count() == 3
    wake.set()
