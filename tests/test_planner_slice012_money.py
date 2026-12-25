"""I-002 TASK-053 (SLICE-012, NFR-007, VER-037): the picture slice's money limit proven end to end: the pot,
the step 2 admissions, the picture loop, the planner's pages and the hourly tidy-up together, over a month
change, with the made-up amounts asserted at every step.

The loop's wake is run by the test and each call is made in the test's own thread, so every amount is exact
(the helpers and the `world` fixture of tests/test_planner_task051_money.py, which also check after every
money step that recorded plus open passes the month's budget only by a recorded pass). Made-up values only
(CON-004): the rate of KES 100 for one US dollar (tests/conftest.py), an output price of USD 10 for 1M tokens
so that 1,000 made-up output tokens cost exactly KES 1, the stand-ins. No network, no key. The harm pause is
excluded (SLICE-014).
"""
import datetime as dt
from decimal import Decimal

import pytest

from apps.core import clock
from apps.planner import jobs, picture_loop, picture_money, picture_standin, standin, wording
from apps.planner.models import Picture, PictureDay, PictureEntry, PictureHold, PictureMonth, PicturePass
from tests.test_planner_task029 import _plain
from tests.test_planner_task036 import paused, shown, submit
from tests.test_planner_task037 import confirm, is_step2, row
from tests.test_planner_task051_money import (  # noqa: F401 - `world` and `queue` are this module's fixtures too
    alerts, answers, failed_with, queue, recorded, rest, states, tick, work, world,
)
from tests.test_planner_task052_page import imgs, post

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

MADE = [("made", "")] * 3
OVER = [("failed", "over budget")] * 3
HOUR = dt.timedelta(hours=1)


@pytest.fixture(autouse=True)
def money(world, settings):
    """A lowered made-up budget, per-plan limit and picture hold."""
    settings.PLANNER_PICTURE_BUDGET_KES = "150"
    settings.PLANNER_PICTURE_LIMIT_KES = "30"
    settings.PLANNER_PICTURE_HOLD_KES = "10"
    settings.PLANNER_PICTURE_PRICE_IMAGE_OUT_USD = "10"
    costs(8)


def costs(kes):
    """Every later picture answer costs this many made-up KES."""
    picture_standin.configure(usage={"input_tokens": 0, "output_tokens": int(kes * 1000)})


def at(month, day, hour=10, minute=0, second=0):
    clock.set(clock.eat(2027, month, day, hour, minute, second))


def start():
    token, html = submit()
    assert shown(html)
    return token


def refused_start():
    _, html = submit()
    assert paused(html) and not shown(html)


def confirm_now(token):
    page = confirm(token)
    assert is_step2(token)
    return page


def sent():
    return len(picture_standin.requests())


def amounts():
    """(recorded, open, free) of the clock's month."""
    now = clock.now()
    month = now.astimezone(clock.EAT).date().replace(day=1)
    return (recorded(month), picture_money.open_kes(now), picture_money.free_room(now))


def passes(month):
    return [p.kes for p in PicturePass.objects.filter(month=dt.date(2027, month, 1)).order_by("at")]


def lines(page, key):
    return _plain(page).count(_plain(wording.text(key, "en")))


class Table:
    """The amounts at every step, printed for the evidence record (run with -s)."""

    def __init__(self):
        self.rows = []

    def step(self, what, recorded_kes, open_kes, free_kes):
        got = amounts()
        print(f"AMOUNTS {clock.now().astimezone(clock.EAT):%m-%d %H:%M} | {what} | recorded {got[0]:.2f}"
              f" | open {got[1]:.2f} | free {got[2]:.2f} | requests {sent()}")
        assert got == (recorded_kes, open_kes, free_kes), what


def sweep_releases(tokens, release_at):
    """The hourly tidy-up releases none of these a second before their release time and all of them within
    the hour after it, whatever visits fell in their 7 days."""
    refs = [row(token).set_aside_ref for token in tokens]
    clock.set(release_at - dt.timedelta(seconds=1))
    jobs.sweep()
    assert PictureEntry.objects.filter(ref__in=refs, state=PictureEntry.OPEN).count() == len(refs)
    clock.set(release_at + HOUR - dt.timedelta(minutes=1))
    jobs.sweep()
    closed = [PictureEntry.objects.get(ref=ref) for ref in refs]
    assert all(e.state == PictureEntry.RELEASED and e.closed_at - release_at <= HOUR for e in closed)


def test_ac1_the_nfr_007_scenario_across_two_month_changes(queue, monkeypatch):
    table = Table()

    # ---- January: a start that fails releases at once; then plans start until new ones pause
    at(1, 12)
    standin.behave("error")
    _, html = submit()
    assert not shown(html)
    standin.reset()
    standin.usage("0.03")
    table.step("a start that failed", 0, 0, 150)
    a, b, c, d, e = [start() for _ in range(5)]
    table.step("A to E start", 0, 150, 0)
    refused_start()

    # ---- A confirms early while new plans are paused; one picture fails and is retried at a visit
    at(1, 13)
    answers(monkeypatch, lambda real: real, failed_with(503))
    confirm_now(a)
    work(queue)
    assert states(a) == [("made", ""), ("failed", "short"), ("made", "")] and rest(a) == 14
    table.step("A confirms, picture 2 fails", 16, 134, 0)
    post("open", a)
    work(queue)
    assert states(a) == MADE and rest(a) is None
    table.step("A opens, picture 2 made, rest released", 24, 120, 6)
    refused_start()
    at(1, 14)
    post("open", b)
    at(1, 17)
    post("open", b)

    # ---- C's three pictures are running when the free room runs out: each costs KES 4 above its hold
    at(1, 17, 11)
    costs(14)
    confirm_now(c)
    tick()
    assert len(queue) == 3
    table.step("C confirms, 3 pictures running", 24, 120, 6)
    picture_loop.make(queue.pop(0))
    assert passes(1) == []
    table.step("C picture 1 costs 14: 4 above its hold, from the free room", 38, 110, 2)
    picture_loop.make(queue.pop(0))
    assert passes(1) == [2]
    table.step("C picture 2 costs 14: 2 from the free room, 2 pass the budget", 52, 100, -2)
    picture_loop.make(queue.pop(0))
    assert passes(1) == [2, 4]
    table.step("C picture 3 costs 14: 4 pass the budget", 66, 90, -6)
    assert states(c) == MADE and len(alerts("picture_budget_passed")) == 2
    costs(8)
    work(queue)

    # ---- after a pass no request starts: a new start, a confirmed plan's first pictures, a retry
    asked = sent()
    at(1, 18)
    refused_start()
    confirm_now(d)
    work(queue)
    assert states(d) == OVER and rest(d) == 30
    page = post("help", d)
    assert lines(page, "picture.could_not_make") == 3 and not imgs(page)
    post("open", d)
    work(queue)
    assert states(d) == OVER and sent() == asked
    table.step("D confirms and opens while the budget is passed", 66, 90, -6)

    # ---- B (opened twice) and E are released after their 7 days: D's pictures are made with no visit
    sweep_releases([b, e], clock.eat(2027, 1, 19, 10, 0))
    table.step("B and E released by the hourly job", 66, 30, 54)
    work(queue)
    assert states(d) == MADE and rest(d) is None and sent() == asked + 3
    table.step("D's pictures made with no visit", 90, 0, 60)

    # ---- a late Confirm whose check passes (B), and one whose check fails (E)
    at(1, 20)
    confirm_now(b)
    work(queue)
    assert states(b) == MADE and not row(b).no_pictures
    table.step("B confirms late: the check passes", 114, 0, 36)
    at(1, 30)
    g = start()
    table.step("G starts", 114, 30, 6)
    asked = sent()
    page = confirm_now(e)
    work(queue)
    assert row(e).no_pictures and states(e) == [] and lines(page, "picture.could_not_make") == 1
    table.step("E confirms late: the check fails", 114, 30, 6)

    # ---- the month change carries the open amount; E still gets no request, now or at a visit
    at(2, 1, 0, 0)
    post("open", e)
    work(queue)
    assert sent() == asked and row(e).no_pictures
    table.step("February begins, G's set-aside carried over", 0, 30, 120)
    sweep_releases([g], clock.eat(2027, 2, 6, 10, 0))
    table.step("G released", 0, 0, 150)

    # ---- February: a second pass; a confirmed plan blocked by it is made at the month change
    at(2, 26)
    h, i, j, k, m = [start() for _ in range(5)]
    table.step("H to M start", 0, 150, 0)
    costs(20)
    confirm_now(h)
    work(queue)
    assert states(h) == MADE and passes(2) == [10, 10, 10]
    table.step("H's three pictures cost 20 each against holds of 10", 60, 120, -30)
    costs(8)
    asked = sent()
    at(2, 27)
    confirm_now(i)
    work(queue)
    post("open", i)
    work(queue)
    at(2, 28)
    refused_start()
    assert states(i) == OVER and rest(i) == 30 and sent() == asked
    table.step("I confirms and opens while the budget is passed", 60, 120, -30)
    at(3, 1, 0, 0)
    table.step("March begins, four set-asides carried over", 0, 120, 30)
    work(queue)
    assert states(i) == MADE and rest(i) is None and sent() == asked + 3
    table.step("I's pictures made with no visit", 24, 90, 36)
    sweep_releases([j, k, m], clock.eat(2027, 3, 5, 10, 0))
    table.step("J, K and M released", 24, 0, 126)

    # ---- every pass recorded and alerted; no plan has more than 3 pictures; late checks counted once
    assert PicturePass.objects.count() == 5 and len(alerts("picture_budget_passed")) == 5
    plan_ids = list(Picture.objects.values_list("plan_id", flat=True))
    assert plan_ids and max(plan_ids.count(one) for one in set(plan_ids)) == 3
    assert sum(day.late_pictures for day in PictureDay.objects.all()) == 1
    assert sum(day.late_no_room for day in PictureDay.objects.all()) == 1


@pytest.mark.parametrize("room", [True, False])
def test_ac1_ver_037_the_heavier_picture_fixture(queue, settings, room):
    settings.PLANNER_PICTURE_BUDGET_KES = "1000"             # free room ample
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    at(1, 12)
    token = start()
    costs(14)
    confirm_now(token)
    table = Table()
    table.step("set-aside 30", 0, 30, 970)
    for cost_so_far, left in ((14, 16), (28, 2)):
        tick()
        picture_loop.make(queue.pop(0))
        assert recorded() == cost_so_far and rest(token) == left
        table.step(f"a picture costs 14, rest {left}", cost_so_far, left, 1000 - cost_so_far - left)
    work(queue)                                              # picture 3's hold of 10 does not fit in 2
    assert states(token) == [("made", ""), ("made", ""), ("failed", "did not fit")]
    assert sent() == 2 and rest(token) is None and not PicturePass.objects.exists()
    table.step("the rest of 2 released at once", 28, 0, 972)
    page = post("help", token)
    assert lines(page, "picture.could_not_make") == 1 and len(imgs(page)) == 2

    costs(8)
    if not room:
        PictureMonth.objects.update(budget_kes=Decimal("37.99"))     # free room 9.99, under one hold
    post("open", token)                                      # the next counted visit
    work(queue)
    if room:
        assert states(token) == MADE and sent() == 3
        third = PictureHold.objects.get(from_rest=False)
        assert (third.kes, third.cost_kes) == (10, 8)        # what is left of the hold goes back to free room
        table.step("picture 3 from the free room", 36, 0, 964)
    else:
        assert states(token)[2] == ("failed", "did not fit") and sent() == 2
        table.step("free room under a hold: not requested", 28, 0, Decimal("9.99"))


def test_ac1_ver_037_the_7_day_fixture_with_real_pictures(queue, settings):
    """The 7-day fixture with the pictures made by the loop. The harm pause is left out (SLICE-014), so D
    confirms on 7 March outside one and its pictures are made then."""
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    table = Table()
    at(3, 1)
    PictureMonth.objects.create(month=dt.date(2027, 3, 1), recorded_kes=180, budget_kes=300)
    at(3, 2)
    a, b, c, d = [start() for _ in range(4)]
    table.step("A to D start", 180, 120, 0)
    at(3, 2, 11)
    refused_start()
    at(3, 4)
    confirm_now(a)
    work(queue)
    assert states(a) == MADE
    table.step("A confirms, 3 pictures cost 24", 204, 90, 6)
    refused_start()
    at(3, 5)
    post("open", b)
    at(3, 7)
    confirm_now(d)
    work(queue)
    assert states(d) == MADE
    table.step("D confirms, 3 pictures cost 24", 228, 60, 12)
    at(3, 8)
    post("open", b)
    sweep_releases([b, c], clock.eat(2027, 3, 9, 10, 0))
    table.step("B and C released by 11:00 on 9 March", 228, 0, 72)
    at(3, 10)
    f = start()
    table.step("F starts", 228, 30, 42)
    at(3, 11)
    confirm_now(b)
    work(queue)
    assert states(b) == MADE
    table.step("B confirms late: room, 3 pictures", 252, 30, 18)
    asked = sent()
    at(3, 12)
    page = confirm_now(c)
    assert row(c).no_pictures and lines(page, "picture.could_not_make") == 1
    at(3, 13)
    post("open", c)
    work(queue)
    assert states(c) == [] and sent() == asked
    table.step("C confirms late: no room, no request", 252, 30, 18)
    assert rest(f) == 30 and not PicturePass.objects.exists()
    at(3, 31)
    start()                                                  # its own locked step releases F, long past 7 days
    assert rest(f) is None
    table.step("31 March: F released, a new plan starts", 252, 30, 18)
    at(4, 1, 0, 0)
    table.step("April begins", 0, 30, 270)
