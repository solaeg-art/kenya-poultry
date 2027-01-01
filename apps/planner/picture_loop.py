"""The picture loop of the worker process (TASK-051, ADR-020 (1) to (4),
ADR-019 (5), (6), ADR-022 (4)).

The job entry `planner_pictures` calls `ensure` once a minute: it starts the
loop thread when none is alive and replaces one that has written no heartbeat
for 2 minutes. The web process never calls it. The loop thread admits wanted
pictures and hands each to a call thread; it never makes or waits on a call.

Each attempt has one money hold, marked `started` just before its request
goes; a hold never marked (the process died during the admission) is released
at no cost and its picture waits again. Whoever closes the hold owns the attempt:
the call thread that returns with it still open stores and pays, and the
stopped-attempt rule (5 minutes) records it as its cost; so nothing is paid
or stored twice. Logs hold no plan data, key or picture.
"""
import datetime as dt
import logging
import threading
import uuid

from django.conf import settings
from django.db import close_old_connections, connections, transaction

from apps.core import alerts, clock, policy
from apps.planner import (
    claude_money, harm, picture_client, picture_money, picture_request, picture_status, pictures,
)
from apps.planner.models import (
    Picture, PictureEntry, PictureHold, PictureLease, PictureLoop, Plan,
)

log = logging.getLogger(__name__)

WAKE_SECONDS = 3.0
CALL_SLOTS = 3
STOPPED_AFTER = dt.timedelta(minutes=5)
REPLACE_AFTER = dt.timedelta(minutes=2)
STALLED_AFTER = dt.timedelta(minutes=10)
MINUTE_CHECK = dt.timedelta(seconds=60)
LASTING_PAUSE = dt.timedelta(minutes=15)
OVERSIZE_BYTES = 300 * 1024
MOST_BYTES = 2 * 1024 * 1024
# The first bytes of the one format requested.
MAGIC = {"jpeg": b"\xff\xd8\xff"}

NO_ANSWER = "no answer"
BAD_FORMAT = "bad format"
TOO_BIG = "too big"
PLAN_GONE = "plan deleted"
# TASK-067: the row went while the plan stayed (a remake changed the house).
REPLACED = "picture replaced"
REASONS = {picture_client.SHORT: "short", picture_client.LASTING: "lasting",
           picture_client.CONTENT: pictures.CONTENT, picture_client.NO_PICTURE: "no picture",
           picture_client.NOT_SENT: pictures.STOPPED}

ALERT_ABOVE = "picture_cost_above_most_cost"
ALERT_NO_USAGE = "picture_usage_missing"
ALERT_STALLED = "picture_loop_stalled"

# An admission that found the money settings unusable.
SETTINGS = object()

# This start of the worker: the holder of its leases.
WORKER = uuid.uuid4()

_stop = threading.Event()
_thread = None
_booted = False
_minute_checked = None


def call_slots():
    value = getattr(settings, "PLANNER_PICTURE_CALL_SLOTS", None)
    return CALL_SLOTS if value is None else min(int(value), CALL_SLOTS)


def _guarded(step, *args):
    """A step whose failure is logged and never stops the rest."""
    try:
        return step(*args)
    except Exception:  # noqa: BLE001
        log.exception("picture loop: %s failed", step.__name__)
        return None


# ------------------------------------------------------------ the job entry


def ensure():
    """Keep the loop alive; returns at once."""
    global _booted
    now = clock.now()
    PictureLoop.objects.get_or_create(id=1, defaults={"heartbeat_at": now})
    if not _booted:
        # a worker start frees every lease of an earlier one
        PictureLease.objects.exclude(worker=WORKER).delete()
        PictureLoop.objects.filter(id=1).update(heartbeat_at=now)
        _booted = True
    row = PictureLoop.objects.get(id=1)
    if _thread is not None and _thread.is_alive():
        age = now - row.heartbeat_at
        if age >= STALLED_AFTER:
            alerts.send(ALERT_STALLED, "Picture loop stalled: no heartbeat for 10 minutes. Restart the worker.",
                        dedupe_key=row.heartbeat_at.isoformat(), dedupe_hours=24 * 365)
        # one replacement until it has beaten, so hung threads do not pile up
        if age < REPLACE_AFTER or row.beaten != row.generation:
            return {"started": 0}
    _start()
    return {"started": 1}


def _next_generation():
    with transaction.atomic(using="default"):
        row = PictureLoop.objects.select_for_update().get(id=1)
        row.generation += 1
        row.save(update_fields=["generation"])
    return row.generation


def _start():
    global _thread, _minute_checked
    _stop.clear()
    _minute_checked = None
    _thread = threading.Thread(target=_run, args=(_next_generation(),), daemon=True, name="picture-loop")
    _thread.start()


def stop(timeout=10):
    """End the loop of this process and forget its start (tests, drills)."""
    global _thread, _booted, _minute_checked
    _stop.set()
    if _thread is not None:
        _thread.join(timeout)
    _stop.clear()
    _thread, _booted, _minute_checked = None, False, None


def _run(generation):
    try:
        while not _stop.is_set():
            try:
                if not tick(generation):
                    return
            except Exception:  # noqa: BLE001 - the next wake tries again
                log.exception("picture loop: a wake failed")
            close_old_connections()
            _stop.wait(WAKE_SECONDS)
    finally:
        connections.close_all()


# ------------------------------------------------------------------ a wake


def tick(generation):
    """One wake of the loop of this generation. Returns False when a newer
    generation has taken over."""
    global _minute_checked
    now = clock.now()
    if not PictureLoop.objects.filter(id=1, generation=generation).update(
            heartbeat_at=now, beaten=generation):
        return False
    _guarded(stop_holds)
    _guarded(stop_pictures)
    if _minute_checked is None or now - _minute_checked >= MINUTE_CHECK:
        _minute_checked = now
        _guarded(minute_check)
    admit_wanted(generation)
    return True


def _want_again(hold_ref):
    Picture.objects.filter(attempt_ref=hold_ref, state=Picture.RUNNING).update(
        state=Picture.WANTED, attempt_ref=None, started_at=None, generation=None)


def release_unstarted(refs):
    """Release at no cost the holds whose request never went, with their
    leases; a picture already marked running for one waits again."""
    for ref in refs:
        if picture_money.settle_hold(ref, 0, unstarted_only=True):
            PictureLease.objects.filter(hold_ref=ref).delete()
            _guarded(_want_again, ref)


def stop_holds():
    """Stopped attempts, platform side: a hold older than 5 minutes is
    recorded as its cost, or released when its request never went; expired
    leases go."""
    now = clock.now()
    cutoff = now - STOPPED_AFTER
    for ref, started in list(PictureHold.objects.filter(
            state=PictureHold.OPEN, created_at__lte=cutoff).values_list("ref", "started")):
        if not started:
            release_unstarted([ref])
        elif picture_money.settle_hold(ref, None):
            pictures.count(pictures.ESTIMATED)
    PictureLease.objects.filter(expires_at__lte=now).delete()


def stop_pictures():
    """Stopped attempts, planner side: a picture running for 5 minutes is failed."""
    now = clock.now()
    pictures.count(NO_ANSWER, Picture.objects.filter(
        state=Picture.RUNNING, started_at__lte=now - STOPPED_AFTER,
    ).update(state=Picture.FAILED, reason=NO_ANSWER, ended_at=now))


def release_complete():
    """Release the rests of plans that show step 2 with all their pictures."""
    refs = list(PictureEntry.objects.filter(state=PictureEntry.OPEN, release_at__isnull=True)
                .values_list("ref", flat=True))
    if not refs:
        return 0
    with policy.system_scope("planner: which kept set-asides belong to a shown step 2"):
        ids = list(Plan.objects.filter(set_aside_ref__in=refs, state=Plan.STATE_STEP2)
                   .values_list("pk", flat=True))
    return sum(1 for plan_id in ids if pictures.release_if_complete(plan_id))


def minute_check():
    """Repair lost "wanted" writes, want the "over budget" pictures again once
    back within the budget, and release the rests no picture needs."""
    refs = list(PictureEntry.objects.filter(state=PictureEntry.OPEN, release_at__isnull=True)
                .values_list("ref", flat=True))
    if refs:
        with policy.system_scope("planner: confirmed plans with a picture set-aside"):
            confirmed = list(Plan.objects.filter(
                set_aside_ref__in=refs, state__in=pictures.CONFIRMED, no_pictures=False))
        for plan in confirmed:
            if not Picture.objects.filter(plan_id=plan.pk).exists():
                pictures.want_missing(plan, pictures.DEFAULT_LANG, from_visit=False)
        if picture_money.free_room(clock.now()) >= 0:
            waiting = Picture.objects.filter(state=Picture.FAILED, reason=picture_money.OVER_BUDGET)
            with policy.system_scope("planner: over-budget pictures of plans that keep a rest"):
                ids = list(Plan.objects.filter(
                    pk__in=list(waiting.values_list("plan_id", flat=True)), set_aside_ref__in=refs,
                    no_pictures=False).values_list("pk", flat=True))
            waiting.filter(plan_id__in=ids).update(
                state=Picture.WANTED, reason="", from_visit=False, ended_at=None,
                wanted_at=clock.now())
    release_complete()


# --------------------------------------------------------------- admission


class Job:
    """What one call thread needs: the row, its hold and the request."""

    def __init__(self, picture_id, plan_id, hold_ref, request):
        self.picture_id = picture_id
        self.plan_id = plan_id
        self.hold_ref = hold_ref
        self.request = request


def admit_wanted(generation):
    """Admit wanted pictures, oldest first, while a call slot is free."""
    # only this thread admits, so a hold not yet marked is a dead admission's
    # (a hung older one finds its hold closed and sends nothing)
    if PictureLoop.objects.filter(id=1, generation=generation).exists():
        release_unstarted(list(PictureHold.objects.filter(
            state=PictureHold.OPEN, started=False).values_list("ref", flat=True)))
    waiting = list(Picture.objects.filter(state=Picture.WANTED)
                   .order_by("wanted_at", "plan_id", "number").values_list("pk", "plan_id"))
    for picture_id, plan_id in waiting:
        if _stop.is_set():
            return
        try:
            more, job = _admit(generation, picture_id, plan_id)
        except Exception:  # noqa: BLE001 - one picture's failure never stops the others
            log.exception("picture loop: an admission failed")
            continue
        if job is not None:
            _guarded(pictures.count, pictures.REQUESTED)
            _dispatch(job)
        if not more:
            return


def _fail(picture, reason):
    picture.state, picture.reason, picture.ended_at = Picture.FAILED, reason, clock.now()
    picture.save(update_fields=["state", "reason", "ended_at"])
    pictures.count(reason)


def _admit(generation, picture_id, plan_id):
    """One admission, then the request is let go. Returns (go on, Job or None)."""
    found = _take(generation, picture_id, plan_id, picture_status.gate())
    if found is SETTINGS:
        claude_money.settings_alert()       # after the locked step has ended
        return False, None
    more, job = found
    if job is None:
        return more, None
    # a request will go: the first real sending time is written now (ADR-021 (8))
    if not picture_money.gate_open(picture_status.admit()):
        if picture_money.settle_hold(job.hold_ref, 0, unstarted_only=True):
            PictureLease.objects.filter(hold_ref=job.hold_ref).delete()
            Picture.objects.filter(pk=job.picture_id, attempt_ref=job.hold_ref).update(
                state=Picture.FAILED, reason=pictures.STOPPED, ended_at=clock.now())
            pictures.count(pictures.STOPPED)
        return True, None
    if not PictureHold.objects.filter(ref=job.hold_ref, state=PictureHold.OPEN).update(started=True):
        _want_again(job.hold_ref)
        return True, None
    return True, job


def _take(generation, picture_id, plan_id, gate):
    """The plan-row lock, then the month-row lock (ADR-020 (3)): the picture is
    refused, or marked running with its hold and lease."""
    with policy.system_scope("planner: a picture is admitted"):
        with transaction.atomic(using="planner"):
            plan = Plan.objects.select_for_update(skip_locked=True).filter(pk=plan_id).first()
            if plan is None:
                if not Plan.objects.filter(pk=plan_id).exists():
                    pictures.delete_for([plan_id])
                return True, None
            picture = Picture.objects.select_for_update().filter(
                pk=picture_id, state=Picture.WANTED).first()
            if picture is None:
                return True, None
            try:
                request = picture_request.for_plan(plan, picture.lang)[picture.number - 1]
            except Exception:  # noqa: BLE001 - a plan no request can be built from
                log.exception("picture loop: a request could not be built")
                _fail(picture, "error")
                return True, None
            now = clock.now()
            hold = reason = None
            with transaction.atomic(using="default"):
                claude_money._lock_month(now)
                loop = PictureLoop.objects.get(id=1)
                if loop.generation != generation:
                    return False, None
                if harm.paused():       # TASK-062: no hold, no lease, no request
                    _fail(picture, pictures.PAUSED)
                    return True, None
                if claude_money.current_rate() is None or not picture_money.settings_match():
                    return SETTINGS
                PictureLease.objects.filter(expires_at__lte=now).delete()
                if PictureLease.objects.count() >= call_slots():
                    return False, None
                claude_money._release_due(now, claude_money.ClaudeEvent.BY_LOCKED_STEP)
                picture_money.record_settings(now)
                if not picture_money.gate_open(gate):
                    reason = pictures.STOPPED
                elif loop.lasting_until is not None and loop.lasting_until > now:
                    reason = REASONS[picture_client.LASTING]
                else:
                    hold, reason = picture_money.take_hold(
                        plan.set_aside_ref, picture.from_visit, now, remake=picture.remake)
                if hold is not None:
                    PictureLease.objects.create(
                        hold_ref=hold.ref, worker=WORKER, generation=generation, started_at=now,
                        expires_at=now + STOPPED_AFTER)
            if hold is None:
                _fail(picture, reason)
                return True, None
            picture.state, picture.attempt_ref = Picture.RUNNING, hold.ref
            picture.started_at, picture.generation = now, generation
            picture.details = pictures.details_of(request)      # TASK-066: the house details sent
            picture.save(update_fields=["state", "attempt_ref", "started_at", "generation", "details"])
    return True, Job(picture.pk, plan.pk, hold.ref, request)


# ------------------------------------------------------------ the call thread


def _dispatch(job):
    threading.Thread(target=_call_thread, args=(job,), daemon=True, name="picture-call").start()


def _call_thread(job):
    try:
        make(job)
    except Exception:  # noqa: BLE001 - the stopped-attempt rule ends what is left
        log.exception("picture call thread failed")
    finally:
        connections.close_all()


def make(job):
    """Make one admitted picture: call, check the bytes, settle, store."""
    try:
        result = picture_client.send(job.request)
    except Exception:  # noqa: BLE001 - unknown end: it may have been billed
        log.error("picture call: the connector failed")
        result = picture_client.Result(picture_client.SHORT)
    finish(job, result)


def finish(job, result):
    usd = picture_money.cost_usd(result.usage)
    made = result.outcome == picture_client.SUCCESS
    reason = REASONS.get(result.outcome, "")
    if made:
        fmt = job.request["output_format"]
        if not result.picture.startswith(MAGIC.get(fmt, b"\0unknown")):
            reason = BAD_FORMAT
        elif len(result.picture) > MOST_BYTES:
            reason = TOO_BIG
    unanswered = result.outcome == picture_client.SHORT and result.status is None
    if unanswered:
        reason = NO_ANSWER
    if result.outcome == picture_client.NOT_SENT:
        charge = 0
    elif unanswered or (made and usd is None):
        charge = None                       # the hold, marked estimated
    else:
        charge = usd or 0
    if not picture_money.settle_hold(job.hold_ref, charge):
        return                              # the attempt was stopped: nothing stored or paid
    PictureLease.objects.filter(hold_ref=job.hold_ref).delete()
    if charge is None:
        _guarded(pictures.count, pictures.ESTIMATED)
    if result.outcome == picture_client.LASTING:
        PictureLoop.objects.filter(id=1).update(lasting_until=clock.now() + LASTING_PAUSE)
    _guarded(_cost_alerts, result, usd, made)
    _store(job, result, reason)


def _cost_alerts(result, usd, made):
    model = picture_client._shown(result.model)
    if usd is not None and usd > picture_money.hold_usd():
        alerts.send(
            ALERT_ABOVE,
            f"Picture cost above most-cost: USD {picture_money._num(usd)} against USD "
            f"{picture_money.hold_usd()}, model {model}.",
            dedupe_key=clock.today_eat().isoformat(), dedupe_hours=48)
    if made and usd is None:
        alerts.send(ALERT_NO_USAGE, "Picture usage missing: its hold is recorded as an estimated cost.",
                    dedupe_key="picture-usage", dedupe_hours=6)


def _store(job, result, reason):
    """Store the picture, or the failure, if the plan is still there and this
    attempt is still the row's. A picture with no reason of its own whose row a
    remake deleted is counted as replaced, not as its plan deleted."""
    now = clock.now()
    with policy.system_scope("planner: a picture attempt ends"):
        with transaction.atomic(using="planner"):
            plan = Plan.objects.select_for_update().filter(pk=job.plan_id).first()
            picture = None if plan is None else Picture.objects.select_for_update().filter(
                pk=job.picture_id, state=Picture.RUNNING, attempt_ref=job.hold_ref).first()
            if picture is None:
                replaced = plan is not None and not Picture.objects.filter(pk=job.picture_id).exists()
                pictures.count(reason or (REPLACED if replaced else PLAN_GONE))
                return
            picture.ended_at = now
            picture.model = picture_client._shown(result.model)
            if reason:
                picture.state, picture.reason = Picture.FAILED, reason
            else:
                picture.state = Picture.MADE
                picture.data, picture.size = result.picture, len(result.picture)
                picture.image_format = job.request["output_format"]
                picture.key_hash = pictures.key_hash(pictures.key_for(picture.pk, picture.attempt))
            picture.save(update_fields=[
                "state", "reason", "ended_at", "model", "data", "size", "image_format", "key_hash"])
    if reason:
        pictures.count(reason)
        return
    pictures.count(pictures.MADE)
    if len(result.picture) > OVERSIZE_BYTES:
        pictures.count(pictures.OVERSIZE)
    _guarded(pictures.release_if_complete, job.plan_id)
