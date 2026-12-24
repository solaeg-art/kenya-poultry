"""TASK-051 (I-002 SLICE-012, FR-023, FR-025, ADR-019, ADR-020): pictures at a
step 2 admission, the money of each attempt, the recoveries of a killed worker
and of a lost write, and the counts (AC1 admission part, AC4, AC5, AC6).

The loop's wake (`tick`) is run by the test and each call is made in the test's
own thread, so every amount is exact. Made-up values only (CON-004): the rate
of KES 100 for one US dollar (tests/conftest.py), the default hold of KES 6 and
per-plan limit of KES 20, made-up `usage` and byte streams, the stand-in. No
network, no key.
"""
import base64
import datetime as dt
import json
import uuid
from decimal import Decimal

import pytest
from django.db import connections, transaction

from apps.core import clock, jobs as core_jobs, policy
from apps.core.models import Alert
from apps.planner import (
    claude_money, jobs, picture_loop, picture_money, picture_provider, picture_request, picture_standin,
    picture_status, pictures, plans, standin, wording,
)
from apps.planner.models import (
    ClaudeRate, Picture, PictureCompany, PictureCount, PictureDay, PictureEntry, PictureHold,
    PictureLease, PictureLoop, PictureMonth, PicturePass, PictureSettings, Plan,
)
from tests.test_planner_task036 import _plain, _wipe, submit
from tests.test_planner_task037 import confirm, is_step2, row
from django.test import Client

from tests.test_content_backoffice import komy_client
from tests.test_planner_task048_gate import MADE_UP_KEY, record

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

JAN = dt.date(2027, 1, 1)
FEB = dt.date(2027, 2, 1)
CHEAP = {"input_tokens": 300, "output_tokens": 1100}   # USD 0.0354: KES 3.54 at 100
HEAVY = {"input_tokens": 0, "output_tokens": 8000}     # USD 0.24: KES 24 at 100
JPEG = b"\xff\xd8\xff"
REAL_ANSWER = picture_standin.answer
# every call that changes what is recorded or open (S14)
MONEY_STEPS = ("set_aside", "confirm", "release_due", "release_locked", "take_hold", "settle_hold",
               "record_cost", "record_restore_correction")


def wipe():
    _wipe()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    for model in (Picture, PictureCompany, PictureCount, PictureDay, PictureEntry, PictureHold,
                  PictureLease, PictureLoop, PictureMonth, PicturePass, PictureSettings):
        model.objects.all().delete()
    with connections["planner"].cursor() as cursor:
        cursor.execute("DELETE FROM planner_picturelaunch")


def excess():
    """Recorded plus open, over the month's budget and its recorded passes."""
    with transaction.atomic(using="default"):
        now = clock.now()
        claude_money._lock_month(now)
        month = now.astimezone(clock.EAT).date().replace(day=1)
        passed = sum((p.kes for p in PicturePass.objects.filter(month=month)), Decimal(0))
        return (recorded(month) + picture_money.open_kes(now)
                - picture_money.month_budget_kes(now) - passed)


def watch_budget(monkeypatch, broken):
    """Check S14 after every money step: none may take recorded plus open
    above the budget but by a recorded pass. (A test that lowers the budget by
    hand starts above it; no step may then add to that.) Failures are kept,
    since a step may run on a loop or call thread."""
    def watched(name, step):
        def run(*args, **kwargs):
            before = excess()
            result = step(*args, **kwargs)
            after = excess()
            if after > max(before, Decimal(0)):
                broken.append((name, before, after))
            return result
        return run

    for name in MONEY_STEPS:
        monkeypatch.setattr(picture_money, name, watched(name, getattr(picture_money, name)))


@pytest.fixture(autouse=True)
def world(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100000"
    standin.reset()
    standin.usage("0.03")
    picture_standin.reset()
    picture_standin.configure(usage=CHEAP)
    picture_loop.stop()
    wipe()
    broken = []
    watch_budget(monkeypatch, broken)
    yield
    picture_loop.stop()
    standin.reset()
    picture_standin.reset()
    wipe()
    assert broken == [], "a money step passed the budget (S14)"


@pytest.fixture
def queue(monkeypatch):
    """Calls handed over by the loop, made only when the test says so."""
    held = []
    monkeypatch.setattr(picture_loop, "_dispatch", held.append)
    return held


# ---------------------------------------------------------------- helpers


def confirmed():
    """A made-up confirmed plan showing step 2."""
    clock.advance(seconds=1)
    token, _ = submit()
    confirm(token)
    assert is_step2(token)
    return token


def unconfirmed():
    token, _ = submit()
    return token


def tick():
    PictureLoop.objects.get_or_create(id=1, defaults={"heartbeat_at": clock.now()})
    picture_loop._minute_checked = None
    assert picture_loop.tick(PictureLoop.objects.get(id=1).generation)


def work(queue):
    """Wake and make calls until nothing more is admitted."""
    while True:
        tick()
        if not queue:
            return
        while queue:
            picture_loop.make(queue.pop(0))


def rows(token):
    return list(Picture.objects.filter(plan_id=row(token).pk).order_by("number"))


def states(token):
    return [(p.state, p.reason) for p in rows(token)]


def rest(token):
    entry = PictureEntry.objects.filter(ref=row(token).set_aside_ref, state=PictureEntry.OPEN).first()
    return None if entry is None else entry.kes


def recorded(month=JAN):
    found = PictureMonth.objects.filter(month=month).first()
    return Decimal(0) if found is None else found.recorded_kes


def check_budget():
    """S14: recorded plus open is at most the budget, but for recorded passes."""
    now = clock.now()
    month = now.astimezone(clock.EAT).date().replace(day=1)
    passed = sum((p.kes for p in PicturePass.objects.filter(month=month)), Decimal(0))
    assert recorded(month) + picture_money.open_kes(now) <= picture_money.month_budget_kes(now) + passed


def alerts(kind):
    return list(Alert.objects.filter(kind=kind))


def counted():
    out = {}
    for outcome, number in PictureCount.objects.values_list("outcome", "count"):
        out[outcome] = out.get(outcome, 0) + number
    return out


def answers(monkeypatch, *made):
    """The stand-in's next answers, then its own again."""
    waiting = list(made)

    def answer(body):
        real = REAL_ANSWER(body)
        return waiting.pop(0)(real) if waiting else real

    monkeypatch.setattr(picture_standin, "answer", answer)


def with_bytes(picture):
    def make(real):
        reply = json.loads(real[2])
        reply["data"] = [{"b64_json": base64.b64encode(picture).decode()}]
        return 200, None, json.dumps(reply).encode()
    return make


def failed_with(status, usage=None, code="server_error"):
    def make(real):
        reply = {"error": {"code": code}}
        if usage:
            reply["usage"] = usage
        return status, None, json.dumps(reply).encode()
    return make


# ------------------------------------------------------- AC1, admission part


def test_ac1_the_step_2_admission_wants_three_pictures_and_they_are_made(queue):
    token = confirmed()
    assert states(token) == [("wanted", "")] * 3
    work(queue)
    assert states(token) == [("made", "")] * 3
    assert len(picture_standin.requests()) == 3
    for picture in rows(token):
        assert bytes(picture.data).startswith(JPEG)
        assert picture.key_hash == pictures.key_hash(pictures.key_for(picture.pk, 1))
        assert picture.model == picture_money.model_version()
    # 3 x KES 3.54 recorded; all made and step 2 shown: the rest is released
    assert recorded() == Decimal("10.62") and rest(token) is None
    assert not PictureLease.objects.exists()
    check_budget()


@pytest.mark.parametrize("lang, other", [("sw", "en"), ("en", "sw")])
def test_ac1_the_pictures_are_asked_with_labels_in_the_confirms_language(queue, lang, other):
    token, _ = submit(lang=lang)
    confirm(token, lang=lang)
    work(queue)
    assert [p.lang for p in rows(token)] == [lang] * 3
    sent = sorted(request["prompt"] for request in picture_standin.requests())
    assert sent == sorted(r["prompt"] for r in picture_request.for_plan(row(token), lang))
    text = " ".join(sent)
    mine, theirs = (wording.text("picture.part.feed_store", code) for code in (lang, other))
    assert mine != theirs and f'"{mine}"' in text and f'"{theirs}"' not in text


def test_ac1_a_refused_admission_marks_nothing_wanted(monkeypatch):
    token = unconfirmed()
    monkeypatch.setattr(claude_money, "confirm_admit", lambda *args: (claude_money.LATE, None))
    confirm(token)
    assert not is_step2(token) and rows(token) == []


def test_ac1_a_closed_gate_at_the_admission_writes_them_failed_stopped_at_once(monkeypatch, queue):
    token = unconfirmed()
    with monkeypatch.context() as closed:
        closed.setattr(picture_status, "gate", lambda record=None: picture_status.STOPPED)
        confirm(token)
    assert states(token) == [("failed", "stopped")] * 3
    assert counted() == {"stopped": 3}
    assert picture_standin.requests() == [] and rest(token) == 20


def test_ac1_the_job_list_has_the_one_new_entry():
    assert core_jobs.JOBS["planner_pictures"] == (60, 0, "apps.planner.jobs.pictures")


# ----------------------------------------------------------------- AC4


def test_ac4_a_raised_rate_takes_the_excess_from_the_rest_then_one_rule(settings, queue):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    ClaudeRate.objects.create(kes_per_usd=Decimal("200"), set_at=clock.now())
    tick()
    assert PictureHold.objects.get().kes == 6 and rest(token) == 14
    picture_loop.make(queue.pop())
    assert recorded() == Decimal("7.08") and rest(token) == Decimal("12.92")
    work(queue)
    assert states(token) == [("made", ""), ("made", ""), ("failed", "did not fit")]
    assert len(picture_standin.requests()) == 2
    assert rest(token) is None and recorded() == Decimal("14.16")
    check_budget()
    assert pictures.want_missing(row(token)) == 1
    work(queue)
    assert states(token) == [("made", "")] * 3 and recorded() == Decimal("21.24")
    free = PictureHold.objects.get(from_rest=False)
    assert free.cost_kes == Decimal("7.08")


def test_ac4_not_from_free_room_smaller_than_a_hold(settings, queue):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    ClaudeRate.objects.create(kes_per_usd=Decimal("200"), set_at=clock.now())
    work(queue)
    PictureMonth.objects.filter(month=JAN).update(budget_kes=recorded() + Decimal("5.99"))
    pictures.want_missing(row(token))
    work(queue)
    assert states(token)[2] == ("failed", "did not fit") and len(picture_standin.requests()) == 2


def over_budget(settings, queue):
    """A's first picture passes a made-up budget of KES 60 while B and C keep
    their set-asides."""
    settings.PLANNER_PICTURE_BUDGET_KES = "60"
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    a, b, c = confirmed(), confirmed(), unconfirmed()
    picture_standin.configure(usage={"input_tokens": 0, "output_tokens": 10000})  # KES 30
    tick()
    picture_loop.make(queue.pop())
    picture_standin.configure(usage=CHEAP)
    return a, b, c


@pytest.mark.parametrize("by", ["a release", "the month change"])
def test_ac4_over_budget_fails_with_the_rest_kept_and_is_made_once_back_within(settings, queue, by):
    a, b, c = over_budget(settings, queue)
    passes = list(PicturePass.objects.all())
    # KES 30 against a rest of 20 and no free room: passed by 10
    assert recorded() == 30 and [p.kes for p in passes] == [Decimal("10")]
    assert len(passes) == 1 and len(alerts("picture_budget_passed")) == 1
    requests = len(picture_standin.requests())
    work(queue)
    assert states(a)[1:] == [("failed", "over budget")] * 2
    assert states(b) == [("failed", "over budget")] * 3 and rest(b) == 20
    pictures.want_missing(row(b))              # a retry at a visit
    work(queue)
    assert states(b) == [("failed", "over budget")] * 3 and rest(b) == 20
    assert len(picture_standin.requests()) == requests
    if by == "a release":
        picture_money.release([row(c).set_aside_ref])
    else:
        clock.set(clock.eat(2027, 2, 1, 9, 0))
    work(queue)
    assert states(b) == [("made", "")] * 3
    assert len(alerts("picture_budget_passed")) == 1
    check_budget()


def test_ac4_a_failed_automatic_attempt_is_left_for_a_visit(settings, queue, monkeypatch):
    a, b, c = over_budget(settings, queue)
    work(queue)
    picture_money.release([row(c).set_aside_ref])
    answers(monkeypatch, *[failed_with(503)] * 3)
    work(queue)
    assert states(b) == [("failed", "short")] * 3 and rest(b) == 20
    work(queue)
    assert states(b) == [("failed", "short")] * 3
    # A drew its whole rest: released under the one rule, no further automatic attempt
    assert rest(a) is None
    assert states(a)[1:] == [("failed", "did not fit")] * 2


def test_ac4_above_most_cost_alerts_once_a_day_naming_only_cost_most_and_model(queue):
    picture_standin.configure(usage=HEAVY)
    confirmed()
    work(queue)
    (alert,) = alerts("picture_cost_above_most_cost")
    assert alert.message == (
        "Picture cost above most-cost: USD 0.24 against USD 0.040, model gpt-image-2.6-flare.")


def test_ac4_no_usage_is_stored_at_the_hold_as_an_estimate_with_one_alert(queue):
    picture_standin.configure(usage=None)
    token = confirmed()
    work(queue)
    assert states(token) == [("made", "")] * 3 and recorded() == 18
    assert all(h.estimated and h.cost_kes == 6 for h in PictureHold.objects.all())
    assert len(alerts("picture_usage_missing")) == 1
    assert counted()["estimated"] == 3


def test_ac4_billed_and_unbilled_failures(queue, monkeypatch, settings):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    answers(monkeypatch, failed_with(503, usage=CHEAP), failed_with(503),
            failed_with(400, code="content_policy_violation"))
    work(queue)
    assert states(token) == [("failed", "short"), ("failed", "short"), ("failed", "content")]
    assert recorded() == Decimal("3.54") and rest(token) == Decimal("16.46")
    assert counted() == {"requested": 3, "short": 2, "content": 1}
    assert len(alerts("picture_content_refusals")) == 1


def test_ac4_a_call_with_no_answer_records_the_hold(queue, monkeypatch, settings):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    answers(monkeypatch, lambda real: (None, None, b""))
    tick()
    picture_loop.make(queue.pop())
    assert states(token)[0] == ("failed", "no answer")
    assert recorded() == 6 and rest(token) == 14


def test_ac4_bytes_wrong_format_too_big_and_oversize(queue, monkeypatch, settings):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    answers(monkeypatch, with_bytes(b"\x89PNG made up"), with_bytes(JPEG + b"0" * (2 * 1024 * 1024)),
            with_bytes(JPEG + b"0" * (300 * 1024)))
    work(queue)
    assert states(token) == [("failed", "bad format"), ("failed", "too big"), ("made", "")]
    assert [bool(p.data) for p in rows(token)] == [False, False, True]
    assert counted() == {"requested": 3, "bad format": 1, "too big": 1, "made": 1, "oversize": 1}
    assert recorded() == Decimal("10.62") and rest(token) == Decimal("9.38")


def test_ac4_a_lasting_refusal_stops_admissions_for_15_minutes(queue, monkeypatch, settings):
    settings.PLANNER_PICTURE_CALL_SLOTS = 1
    token = confirmed()
    answers(monkeypatch, failed_with(401, code="invalid_api_key"))
    work(queue)
    assert states(token) == [("failed", "lasting")] * 3 and len(picture_standin.requests()) == 1
    assert rest(token) == 20 and recorded() == 0
    clock.advance(minutes=15, seconds=1)
    pictures.want_missing(row(token))
    work(queue)
    assert states(token) == [("made", "")] * 3


def test_ac4_the_prices_are_in_the_money_settings_fingerprint(settings):
    before = picture_money.fingerprint()
    settings.PLANNER_PICTURE_PRICE_IMAGE_OUT_USD = "31"
    assert picture_money.fingerprint() != before
    split = {"input_tokens": 300, "output_tokens": 0,
             "input_tokens_details": {"text_tokens": 100, "image_tokens": 200}}
    assert picture_money.cost_usd(split) == Decimal("0.0021")
    assert picture_money.cost_usd({"input_tokens": 300, "output_tokens": 0}) == Decimal("0.0024")
    assert picture_money.cost_usd({"output_tokens": 5}) is None


def test_ac4_an_open_hold_is_counted_and_on_no_set_aside_list(queue):
    confirmed()
    tick()
    now = clock.now()
    report = picture_money.report(now, now.date())
    assert report["held_kes"] == 18 and report["missing"] == [2]
    assert report["free_kes"] == 10000 - 20
    claude_money.release_refs([PictureEntry.objects.get().ref])
    assert picture_money.open_kes(now) == 18, "a delete never releases a running attempt's hold"


# ----------------------------------------------------------------- AC5


def test_ac5_a_worker_killed_during_a_call(queue, monkeypatch):
    token = confirmed()
    tick()
    queue.clear()                      # the worker is gone with its calls
    assert PictureLease.objects.count() == 3
    monkeypatch.setattr(picture_loop, "WORKER", uuid.uuid4())     # the next start
    monkeypatch.setattr(picture_loop, "_start", lambda: None)
    picture_loop.ensure()
    assert not PictureLease.objects.exists(), "every lease of the earlier start is freed"
    clock.advance(minutes=4, seconds=59)
    tick()
    assert states(token) == [("running", "")] * 3
    clock.advance(seconds=1)
    work(queue)
    assert states(token) == [("failed", "no answer")] * 3
    assert recorded() == 18 and rest(token) == 2
    assert all(h.estimated for h in PictureHold.objects.all())
    jobs.sweep()
    assert recorded() == 18
    check_budget()


def test_ac5_a_worker_killed_between_the_reply_and_the_settle(queue, monkeypatch):
    token = confirmed()
    tick()

    def killed(*args):
        raise SystemExit

    with monkeypatch.context() as dead:
        dead.setattr(picture_money, "settle_hold", killed)
        with pytest.raises(SystemExit):
            picture_loop.make(queue.pop(0))
    queue.clear()
    clock.advance(minutes=5)
    jobs.sweep()                       # the hourly job does it too
    assert states(token) == [("failed", "no answer")] * 3
    assert recorded() == 18 and rest(token) == 2
    assert not PictureHold.objects.filter(state="open").exists()


def test_ac5_a_plan_deleted_while_its_picture_runs(queue):
    token = confirmed()
    tick()
    jobs_held = list(queue)
    queue.clear()
    assert plans.delete_now(row(token)) is True
    assert not Picture.objects.exists()
    assert not PictureEntry.objects.filter(state="open").exists()
    for job in jobs_held:
        picture_loop.make(job)
    assert not Picture.objects.exists() and recorded() == Decimal("10.62")
    assert picture_money.held_kes() == 0
    assert counted() == {"requested": 3, "plan deleted": 3}


def test_ac5_an_expired_plan_takes_its_pictures(queue):
    confirmed()
    work(queue)
    clock.advance(days=31)
    assert plans.delete_expired() == 1
    assert not Picture.objects.exists()


def test_ac5_the_rest_goes_when_step_2_is_shown_with_all_pictures(queue):
    token = confirmed()
    assert rest(token) == 20, "shown with pictures missing keeps the rest"
    jobs.sweep()
    assert rest(token) == 20
    work(queue)
    assert rest(token) is None


# ----------------------------------------------------------------- AC6


def test_ac6_a_lost_wanted_write_is_repaired_at_the_minute_check(queue, monkeypatch):
    def lost(*args):
        Picture.objects.create(plan_id=uuid.uuid4(), number=1, lang="en", state="wanted")
        raise RuntimeError("made-up failure")

    with monkeypatch.context() as dead:
        dead.setattr(pictures, "on_admission", lost)
        token = confirmed()
    assert rows(token) == [] and rest(token) == 20
    assert Picture.objects.count() == 0, "the write was rolled back"
    work(queue)
    assert states(token) == [("made", "")] * 3 and len(picture_standin.requests()) == 3


def test_ac6_the_counts_are_on_komys_page_and_hold_nothing_of_a_farmer(queue, monkeypatch, komy):
    token = confirmed()
    answers(monkeypatch, failed_with(503))
    work(queue)
    assert counted() == {"requested": 3, "made": 2, "short": 1}
    assert [f.name for f in PictureCount._meta.fields] == ["ref", "day", "outcome", "count"]
    page = _plain(komy_client(Client(), komy).get("/komy/planner/").content.decode())
    for label in ("Pictures in 2027-01", "Pictures on 2027-01-11"):
        assert f"{label}: 3 requested, 2 made, 1 not made (1 short); 0 costs estimated." in page
    assert token not in page


# ------------------------------------------- a death during an admission


@pytest.mark.parametrize("found_by", ["the next wake", "the hourly sweep"])
@pytest.mark.parametrize("point", ["before the running mark", "after the running mark"])
def test_ac5_a_death_between_the_two_commits_charges_once(queue, monkeypatch, point, found_by):
    token = confirmed()

    def die(*args, **kwargs):
        raise SystemExit

    with monkeypatch.context() as dead:
        if point == "before the running mark":
            dead.setattr(Picture, "save", die)          # after the platform commit
        else:
            dead.setattr(picture_status, "admit", die)  # after the planner commit
        with pytest.raises(SystemExit):
            tick()
    assert PictureHold.objects.get().state == "open" and rest(token) == 14 and queue == []
    assert states(token)[0] == ("wanted" if point == "before the running mark" else "running", "")
    if found_by == "the hourly sweep":
        clock.advance(minutes=5)
        jobs.sweep()
        assert states(token) == [("wanted", "")] * 3 and rest(token) == 20
        assert recorded() == 0 and not PictureLease.objects.exists()
    work(queue)
    assert states(token) == [("made", "")] * 3 and len(picture_standin.requests()) == 3
    assert recorded() == Decimal("10.62") and rest(token) is None
    assert sorted(h.cost_kes for h in PictureHold.objects.all()) == [0] + [Decimal("3.54")] * 3
    assert "estimated" not in counted()


# ------------------------------------------- retries, the gate and the slots


def test_ac4_a_retry_keeps_the_plans_own_language(queue, monkeypatch):
    token, _ = submit(lang="sw")
    confirm(token, lang="sw")
    answers(monkeypatch, *[failed_with(503)] * 3)
    work(queue)
    assert pictures.want_missing(row(token)) == 3
    work(queue)
    assert [(p.lang, p.state) for p in rows(token)] == [("sw", "made")] * 3
    sent = [request["prompt"] for request in picture_standin.requests()]
    assert sorted(sent[3:]) == sorted(r["prompt"] for r in picture_request.for_plan(row(token), "sw"))
    # one lost row takes its siblings' language; with none stored one is asked for
    Picture.objects.filter(plan_id=row(token).pk, number=3).delete()
    assert pictures.want_missing(row(token)) == 1
    assert [p.lang for p in rows(token)] == ["sw"] * 3
    Picture.objects.filter(plan_id=row(token).pk).delete()
    with pytest.raises(ValueError):
        pictures.want_missing(row(token))
    assert rows(token) == []


def test_ac1_the_first_real_sending_is_recorded_only_when_a_request_goes(queue, monkeypatch, settings):
    made = record()
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: made)
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY
    with picture_provider.use_test_provider():
        assert picture_status.gate() == picture_status.ALLOWED
        token = confirmed()
        budget = picture_money.month_budget_kes(clock.now())
        PictureMonth.objects.filter(month=JAN).update(budget_kes=1)
        work(queue)
        assert states(token) == [("failed", "over budget")] * 3
        assert picture_status.first_sending_time() is None
        # back within the budget, with a rest too small: wanted again, refused again
        PictureEntry.objects.filter(ref=row(token).set_aside_ref).update(kes=1)
        PictureMonth.objects.filter(month=JAN).update(budget_kes=budget)
        work(queue)
        assert states(token) == [("failed", "did not fit")] * 3
        assert picture_standin.requests() == [] and picture_status.first_sending_time() is None
        pictures.want_missing(row(token))          # a visit: from free room
        work(queue)
        assert states(token) == [("made", "")] * 3
        assert picture_status.first_sending_time() == clock.now()


def test_ac1_never_more_than_three_calls_whatever_the_setting(queue, settings):
    settings.PLANNER_PICTURE_CALL_SLOTS = 10
    assert picture_loop.call_slots() == 3
    confirmed()
    confirmed()
    tick()
    assert len(queue) == 3 and PictureLease.objects.count() == 3
