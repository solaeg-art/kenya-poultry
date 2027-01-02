"""TASK-058 (I-002 SLICE-013, FR-012, ADR-006, RISK-012, RISK-205, VER-021):
komy is alerted at once on the first lasting refusal from Claude in each
form, and after an East Africa Time day has ended if more than 1 in 4 of its
requested plans were withheld, or were not made.

AC1 each lasting form, from the stand-in and from the real path; AC2 each
short form; AC3 alert (a); AC4 alert (b); AC5 komy's page and the search for
farmer data. The stand-in, or the real path with its answers made inside this
process (httpx2 MockTransport): made-up data, no network, no key.
"""
import datetime as dt
import itertools
import logging
import re
import threading

import anthropic
import httpx2
import pytest
from django.core import mail
from django.test import Client

from apps.core import clock, jobs as core_jobs, policy
from apps.core.models import Alert
from apps.planner import backoffice, claude_alerts, client, limits, picture_standin, standin
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeEntry, DailyLimitCount, InvalidInputCount, OutcomeCount, Plan,
)
from apps.sms import outbox
from apps.sms.models import OutboxMessage
from tests.test_content_backoffice import komy_client
from tests.test_planner_concurrency import Holders
from tests.test_planner_task036 import VALUES, busy, shown, submit, token_from
from tests.test_planner_task037 import confirm, is_step2
from tests.test_planner_task051_money import (  # noqa: F401 - `world` and `queue` are this module's fixtures too
    answers, queue, states, work, world,
)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

# made up, built when the test runs
MARKER = "-".join(("zz", "marker", "7q1"))
MADE_UP_KEY = "made-up-not-a-real-key"
DAY = dt.date(2027, 1, 12)
WITHHELD_REPLY = f"[space]\nThe house holds 999 birds {MARKER}.\n[money]\nFeed."
SHARE_KINDS = (claude_alerts.KIND_WITHHELD, claude_alerts.KIND_NOT_MADE)

# name: (status, type, code, retry_after, message)
LASTING = {
    "400-spend-limit": (400, "invalid_request_error", None, False,
                        "You have reached your specified API usage limits."),
    "429-enforced-spend-limit": (429, "rate_limit_error", "enforced_spend_limit_reached", False,
                                 "Your organization has reached its spend limit."),
    "402-billing": (402, "billing_error", None, False, "There is an issue with billing."),
    "402-used-up-credit": (402, "billing_error", None, False, "Your credit balance is used up."),
    "400-credit-balance": (400, "invalid_request_error", None, False,
                           "Your credit balance is too low to access the API."),
    "401-authentication": (401, "authentication_error", None, False, "invalid x-api-key"),
    "403-permission": (403, "permission_error", None, False, "Not allowed."),
    "400-disabled-organization": (400, "invalid_request_error", None, False,
                                  "This organization has been disabled."),
    "400-organization-on-hold": (400, "invalid_request_error", "organization_on_hold", False,
                                 "This organization is on hold."),
    "404-unlisted": (404, "not_found_error", None, False, "model: not found"),
}
# name: (status, type, code, retry_after); None: no answer at all
SHORT = {
    "no-answer": None,
    "timeout": None,
    "429-retry-after": (429, "rate_limit_error", None, True),
    "500-api-error": (500, "api_error", None, False),
    "504-timeout": (504, "timeout_error", None, False),
    "529-overloaded": (529, "overloaded_error", None, False),
    "503-overloaded": (503, "overloaded_error", None, False),
}
PATHS = ("standin", "real")

_addresses = itertools.count(1)


def _clean():
    for model in (OutcomeCount, DailyLimitCount, AddressTurnAwayCount, InvalidInputCount, Alert):
        model.objects.all().delete()
    mail.outbox.clear()


@pytest.fixture(autouse=True)
def alert_world(world):
    clock.set(clock.eat(DAY.year, DAY.month, DAY.day, 9, 0))
    _clean()
    yield
    _clean()


def visitor():
    """Each submit from its own documentation-range address."""
    return Client(REMOTE_ADDR=f"203.0.113.{next(_addresses) % 250 + 1}")


def plan_request():
    return submit(visitor())


def outcomes(day=None):
    row = OutcomeCount.objects.filter(day=day or clock.today_eat()).first()
    return (0, 0, 0) if row is None else (row.requested, row.withheld, row.not_made)


def alerts(*kinds):
    return list(Alert.objects.filter(kind__in=kinds or (claude_alerts.KIND_REFUSAL,)).order_by("at"))


def open_money():
    return ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count()


def real_path(monkeypatch, settings, made):
    """Turn the real path on, its transport inside this process. Returns the
    list of requests that reached it."""
    posted = []

    def handle(request):
        posted.append(request)
        if made == "no-answer":
            raise httpx2.ConnectError(f"made-up connection failure {MARKER}", request=request)
        if made == "timeout":
            raise httpx2.ReadTimeout("made-up timeout", request=request)
        status, type_, code, retry_after, message = made
        error = {"type": type_, "message": f"{message} {MARKER}"}
        if code:
            error["details"] = {"error_code": code}
        headers = {"request-id": f"req_{MARKER}"}
        if retry_after:
            headers["retry-after"] = "30"
        return httpx2.Response(status, headers=headers, json={"type": "error", "error": error})

    library = anthropic.Anthropic

    def inside(**kwargs):
        return library(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))

    monkeypatch.setattr(anthropic, "Anthropic", inside)
    monkeypatch.setattr(client, "LIVE", True)
    settings.PLANNER_AI_CREDENTIAL = MADE_UP_KEY
    settings.PLANNER_MODEL = "made-up-model-name"
    return posted


def answer_with(path, form, monkeypatch, settings):
    """Every later request gets this (status, type, code, retry_after[, message])."""
    if path == "standin":
        standin.answer(*form[:4])
        return None
    return real_path(monkeypatch, settings, form if len(form) == 5 else (*form, "made up"))


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("name", LASTING)
def test_ac1_a_lasting_form_alerts_at_once_and_once_in_the_window(name, path, monkeypatch, settings):
    status, type_, code, _, _ = LASTING[name]
    posted = answer_with(path, LASTING[name], monkeypatch, settings)
    _, html = plan_request()
    assert busy(html) and outcomes() == (1, 0, 1)
    alert, = alerts()
    assert alert.message == (f"Claude gave a lasting refusal: HTTP {status}, type {type_}, "
                             f"code {code or 'none'}, retry-after absent.")
    assert len(mail.outbox) == 1 and alert.sms_outbox_id
    assert open_money() == 0 and limits.in_use() == 0 and not _plans()

    clock.advance(hours=23)
    assert busy(plan_request()[1])
    assert len(alerts()) == 1 and len(mail.outbox) == 1
    if posted is not None:
        assert len(posted) == 2, "one request a submit: no retry"
    clock.advance(hours=2)                                  # past the window
    assert busy(plan_request()[1])
    assert len(alerts()) == 2


def _plans():
    with policy.system_scope("planner test: counting rows"):
        return Plan.objects.count()


@pytest.mark.parametrize("path", PATHS)
def test_ac1_one_alert_for_each_form_and_message_only_variants_are_one_form(path, monkeypatch, settings):
    for name in LASTING:
        answer_with(path, LASTING[name], monkeypatch, settings)
        assert busy(plan_request()[1]), name
        monkeypatch.undo()
    forms = {made[:4] for made in LASTING.values()}
    assert len(forms) == 7 and len(alerts()) == 7
    assert outcomes() == (10, 0, 10)


def test_ac1_the_refusal_of_the_confirm_press_alerts_too():
    token, html = plan_request()
    assert shown(html)
    standin.answer(402, "billing_error")
    assert busy(confirm(token))
    assert not is_step2(token) and len(alerts()) == 1
    assert outcomes() == (2, 0, 1) and limits.in_use() == 0


@pytest.mark.parametrize("status,type_,code,retry_after,short", [
    (429, "rate_limit_error", "enforced_spend_limit_reached", True, True),
    (429, "rate_limit_error", None, False, False),
    (500, None, None, False, False),
    (502, None, None, False, False),
    (503, "api_error", None, False, False),
    (408, "timeout_error", None, False, False),
    (500, "api_error", None, True, True),
])
def test_the_class_reads_status_type_and_retry_after_only(status, type_, code, retry_after, short):
    assert claude_alerts.is_short(client.Form(status, type_, code, retry_after)) is short


def test_an_answer_without_a_type_is_lasting_and_free_text_never_enters_an_alert(monkeypatch, settings):
    real_path(monkeypatch, settings, (502, f"a sentence {MARKER}", f"another {MARKER}", False, "x"))
    assert busy(plan_request()[1])
    alert, = alerts()
    assert "HTTP 502, type unreadable, code unreadable" in alert.message
    assert MARKER not in alert.message + alert.dedupe_key


def test_the_same_form_at_the_same_moment_is_sent_once(monkeypatch):
    """The second caller, on its own connection, finds the first one sending."""
    from django.db import connections

    sent = []
    form = client.Form(401, "authentication_error", None, False)

    def send(*args, **kwargs):
        sent.append(args)
        if len(sent) == 1:
            def other():
                try:
                    claude_alerts.refusal(form)
                finally:
                    connections.close_all()

            thread = threading.Thread(target=other)
            thread.start()
            thread.join(30)

    monkeypatch.setattr(claude_alerts.alerts, "send", send)
    claude_alerts.refusal(form)
    assert len(sent) == 1


@pytest.mark.parametrize("broken", ["send", "sms"])
def test_an_alert_that_cannot_be_raised_changes_nothing_and_is_tried_again(broken, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise OSError("made-up failure")

    standin.answer(401, "authentication_error")
    with monkeypatch.context() as patch:
        if broken == "send":
            patch.setattr(claude_alerts.alerts, "send", fail)
        else:
            patch.setattr(outbox, "queue_raw", fail)        # after the record and the email
        _, html = plan_request()
    assert busy(html) and outcomes() == (1, 0, 1)
    assert open_money() == 0 and limits.in_use() == 0 and not _plans()
    assert not alerts(), "no record holds back the next try"
    assert "could not be raised" in caplog.text
    clock.set(clock.now() + dt.timedelta(minutes=16))
    plan_request()
    assert len(alerts()) == 1


def test_a_share_alert_that_cannot_be_raised_never_stops_the_sweep(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("made-up failure")

    standin.behave("error")
    plan_request()
    next_day(0, 30)
    with monkeypatch.context() as patch:
        patch.setattr(claude_alerts, "judge_ended_day", fail)
        assert sweep() == {"deleted": 0, "cleared": 0}
    with monkeypatch.context() as patch:
        patch.setattr(claude_alerts.alerts, "send", fail)
        assert sweep() == {"deleted": 0, "cleared": 0}
    assert not alerts(*SHARE_KINDS)
    sweep()
    assert len(alerts(*SHARE_KINDS)) == 1


# ------------------------------------------------------------------ AC2

@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("name", SHORT)
def test_ac2_a_short_form_alerts_nothing_and_is_not_retried(name, path, monkeypatch, settings):
    posted = None
    if path == "real":
        made = name if SHORT[name] is None else (*SHORT[name], "made up")
        posted = real_path(monkeypatch, settings, made)
    elif name == "no-answer":
        standin.behave("error")
    elif name == "timeout":
        settings.PLANNER_BUDGET_SECONDS = 1.0
        standin.behave("silent")
    else:
        standin.answer(*SHORT[name])
    _, html = plan_request()
    assert busy(html) and outcomes() == (1, 0, 1)
    assert not Alert.objects.exists() and not mail.outbox
    assert len(posted if posted is not None else standin.requests()) == 1
    assert open_money() == 0 and limits.in_use() == 0


@pytest.mark.parametrize("mode", ["error", "refuse"])
def test_ac2_a_failure_with_no_error_answer_alerts_nothing_at_once(mode):
    standin.behave(mode)
    assert busy(plan_request()[1])
    assert outcomes() == (1, 0, 1) and not Alert.objects.exists()


# ------------------------------------------------------------- AC3, AC4

def next_day(hour=0, minute=0, day=DAY):
    after = day + dt.timedelta(days=1)
    clock.set(clock.eat(after.year, after.month, after.day, hour, minute))


def sweep():
    from apps.planner import jobs

    return jobs.sweep()


def run_sweep_job():
    assert core_jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}


def day_of(sequence):
    """One request per letter: s shown, w withheld, n not made."""
    for letter in sequence:
        if letter == "w":
            standin.script(WITHHELD_REPLY)
        else:
            standin.behave("error" if letter == "n" else "good")
        _, html = plan_request()
        assert shown(html) if letter == "s" else busy(html), letter
        clock.advance(minutes=1)
    standin.behave("good")


def judge_day():
    """No alert while the day runs; then the job's runs of the next day."""
    clock.set(clock.eat(DAY.year, DAY.month, DAY.day, 23, 0))
    run_sweep_job()
    assert not alerts(*SHARE_KINDS)
    next_day(0, 0)
    run_sweep_job()
    first = alerts(*SHARE_KINDS)
    for hour in (1, 2, 23):
        next_day(hour, 30)
        run_sweep_job()
    next_day(0, 30, day=DAY + dt.timedelta(days=1))
    run_sweep_job()
    assert [a.pk for a in alerts(*SHARE_KINDS)] == [a.pk for a in first], "no day is alerted twice"
    return first


ORDERS = ["{bad}{bad}{bad}sssss", "sssss{bad}{bad}{bad}", "{bad}ss{bad}ss{bad}s"]


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("letter,kind,words", [
    ("w", claude_alerts.KIND_WITHHELD, "withheld"), ("n", claude_alerts.KIND_NOT_MADE, "not made")])
def test_ac3_ac4_three_of_eight_alerts_the_day_once(order, letter, kind, words):
    day_of(order.format(bad=letter))
    assert outcomes(DAY)[0] == 8
    alert, = judge_day()
    assert alert.kind == kind and alert.dedupe_key == "2027-01-12"
    assert alert.message == f"On 2027-01-12, 3 of 8 requested plans were {words}: more than 1 in 4."


@pytest.mark.parametrize("sequence", [
    "wwssssss", "ssssssww", "wssswsss", "nnssssss", "ssssssnn", "wwnnssss"])
def test_ac3_ac4_two_of_eight_alerts_nothing_whatever_the_order(sequence):
    day_of(sequence)
    assert judge_day() == []


def test_ac3_ac4_both_shares_alert_separately_and_an_empty_day_neither():
    day_of("wwwnnnss")
    assert sorted(a.kind for a in judge_day()) == sorted(SHARE_KINDS)
    Alert.objects.all().delete()
    OutcomeCount.objects.all().delete()
    OutcomeCount.objects.create(day=DAY, turned_away=9)     # nothing requested
    next_day(0, 30)
    sweep()
    assert not Alert.objects.exists()


def refused_picture(real):
    return 400, None, b'{"error": {"code": "moderation_blocked", "message": "made-up"}}'


@pytest.mark.parametrize("bad,number", [("nn", 0), ("nnn", 1)])
def test_ac4_what_is_not_a_requested_plan_enters_neither_count(bad, number, monkeypatch, queue):
    token, html = plan_request()
    confirm(token)                                          # 2 of the 8 requested
    answers(monkeypatch, refused_picture, refused_picture, refused_picture)
    work(queue)
    assert picture_standin.requests() and all(state == "failed" for state, _ in states(token))
    day_of(bad + "s" * (6 - len(bad)))
    for _ in range(3):                                      # invalid inputs
        submit(visitor(), values={**VALUES, "county": ""})
    with Holders(limits.MAX_CALLS):                         # the four-call busy message
        for _ in range(3):
            assert busy(plan_request()[1])
    DailyLimitCount.objects.update(starts=limits.DAILY_STARTS)
    for _ in range(3):                                      # daily-limit turn-aways
        plan_request()
    assert InvalidInputCount.objects.get().count == 3 and DailyLimitCount.objects.get().turned_away == 3
    assert OutcomeCount.objects.get(day=DAY).turned_away == 3
    assert outcomes(DAY) == (8, 0, len(bad))
    raised = judge_day()
    assert [a.message for a in raised] == [
        "On 2027-01-12, 3 of 8 requested plans were not made: more than 1 in 4."][:number]


def test_ac4_the_fr012_example_of_2_june():
    clock.set(clock.eat(2027, 6, 2, 6, 0))
    standin.answer(400, "invalid_request_error")
    token = token_from(visitor())
    _, html = submit(visitor(), token=token)
    assert busy(html)
    alert, = alerts()
    assert alert.at == clock.eat(2027, 6, 2, 6, 0) and "HTTP 400" in alert.message
    assert outcomes() == (1, 0, 1)


# ------------------------------------------------------------------ AC5

def test_ac5_komys_page_holds_the_failures_and_nothing_about_a_farmer_is_kept(
        monkeypatch, settings, caplog, capfd, komy):
    failures, tokens, refs = {}, [], []

    def ask(mode):
        address = f"198.51.100.{77 + len(tokens)}"
        token, html = submit(Client(REMOTE_ADDR=address))
        tokens.extend([token, address])
        if mode != "good":
            day = clock.today_eat()
            failures[day] = failures.get(day, 0) + 1
            assert busy(html)
        return token

    days = (dt.date(2027, 1, 30), dt.date(2027, 1, 31), dt.date(2027, 2, 1))
    with caplog.at_level(logging.DEBUG):
        for number, day in enumerate(days):
            clock.set(clock.eat(day.year, day.month, day.day, 8, 0))
            token = ask("good")
            with policy.system_scope("planner test: the row's own ids"):
                refs.extend(str(v) for row in Plan.objects.values_list("pk", "set_aside_ref") for v in row)
            for name in list(LASTING)[number::3]:
                standin.answer(*LASTING[name][:4])
                ask(name)
            for form in list(SHORT.values())[number::3]:
                standin.behave("error") if form is None else standin.answer(*form)
                ask("short")
            standin.script(WITHHELD_REPLY)
            _, html = submit(visitor())
            assert busy(html)
            with monkeypatch.context() as patch:            # the real path, with markers in its answers
                real_path(patch, settings, LASTING["403-permission"])
                ask("real")
            standin.behave("good")
        for day in days:
            next_day(0, 30, day=day)
            sweep()

    daily = backoffice.daily()
    assert {day: entry["not_made"] for day, entry in daily.items()} == failures
    months = backoffice.monthly(daily)
    assert {month: entry["not_made"] for month, entry in months.items()} == {
        "2027-01": failures[days[0]] + failures[days[1]], "2027-02": failures[days[2]]}
    assert sum(failures.values()) == len(standin.requests()) - 6 + 3   # less shown and withheld; plus real
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    for label, entry in [(str(d), e) for d, e in daily.items()] + list(months.items()):
        cells = re.search(rf"<tr>\s*<td[^>]*>{label}</td>(.*?)</tr>", page, re.S)
        assert cells, label
        assert re.findall(r"<td[^>]*>\s*(\d+)\s*</td>", cells.group(1))[2] == str(entry["not_made"])

    assert alerts(claude_alerts.KIND_REFUSAL) and alerts(claude_alerts.KIND_NOT_MADE)
    with policy.system_scope("planner test: reading the queued texts"):
        texts = [m.body for m in OutboxMessage.objects.filter(template_id="ops.alert")]
    captured = capfd.readouterr()
    kept = "\n".join(
        [f"{a.kind} {a.message} {a.dedupe_key}" for a in Alert.objects.all()]
        + [m.subject + m.body for m in mail.outbox] + texts
        + [str(row) for row in OutcomeCount.objects.values()]
        + [r.getMessage() for r in caplog.records] + [captured.out, captured.err])
    secrets_ = [MARKER, MADE_UP_KEY, *tokens, *[ref for ref in refs if ref != "None"]]
    found = [value for value in secrets_ if value in kept]
    print(f"searched alerts, messages, counts and captured output for {len(secrets_)} markers: "
          f"{len(found)} matches")
    assert not found
