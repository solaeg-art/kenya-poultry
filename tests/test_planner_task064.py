"""TASK-064 (I-002 SLICE-014, FR-013, FR-014, ADR-007, ADR-012, VER-024,
VER-209, VER-220): komy records what he found, and from a finding that names a
table version every shown plan that used it carries the notice and a Confirm
kept on it during a pause is withdrawn.

AC1 the records and komy's page; AC2 the notice and the noticed step 1; AC3 kept,
then noticed, with a fault between the two databases; AC4 the scope across two
pauses; AC5 komy's finding action. L1 is a made-up layer table version written
onto the plans that "used" it. Made-up data only (CON-004); both stand-ins; no
network, no key.
"""
import datetime as dt
import hashlib
import re
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import DatabaseError
from django.test import Client

from apps.core import clock, policy
from apps.parties.models import Account
from apps.planner import claude_money, findings, harm, jobs, picture_loop, plans, wording
from apps.planner.models import (
    ClaudeEntry, ClaudeEvent, HarmFinding, HarmPause, Plan, PictureEntry, ResultMark,
)
from tests.test_content_backoffice import komy_client
from tests.test_content_reader_cookies import komy_signed_in_client
from tests.test_planner_task036 import VALUES, _plain, submit
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task063 import (
    at, end_pause, held_page, marks, money, pair, planner_world, report_during_request, requests,
)
from tests.test_task001_access import signed_in_client

__all__ = ["planner_world"]      # the made-up money world of TASK-063, autouse here too

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

PAGE = "/komy/planner/"
LANGS = ("en", "sw")
L1 = ("made_up_layer_table", "made-up-L1", hashlib.sha256(b"made-up layer table L1").hexdigest())
KEPT = {ResultMark.KEPT_IN_PAUSE}
WITHDRAWN = {ResultMark.KEPT_IN_PAUSE, ResultMark.HELD, ResultMark.WITHDRAWN}
DATED = {ResultMark.KEPT_IN_PAUSE, ResultMark.WITHDRAWN}
NOT_FINISHED = "Finding step: not finished yet for the latest finding."
FINISHED = "Finding step: finished for the latest finding."


@pytest.fixture(autouse=True)
def no_findings(settings):
    settings.PLANNER_CLAUDE_CAP_KES = "1000"
    settings.PLANNER_PICTURE_BUDGET_KES = "3000"
    HarmFinding.objects.all().delete()
    yield
    HarmFinding.objects.all().delete()


def use_l1(token):
    """The plan's shown step used the made-up version L1."""
    plan = row(token)
    table, version, fingerprint = L1
    with policy.system_scope("planner test: a made-up version on a plan"):
        Plan.objects.filter(pk=plan.pk).update(tables_used=plan.tables_used + [
            {"table": table, "version": version, "fingerprint": fingerprint, "checked": False}])


def plan_of(used=True, step2=False, lang="en"):
    clock.advance(seconds=1)
    token, _ = submit(lang=lang)
    if step2:
        confirm(token, lang)
        assert is_step2(token)
    if used:
        use_l1(token)
    return token


def grouped(fingerprint):
    return " ".join(fingerprint[i:i + 8] for i in range(0, 64, 8))


def field(version):
    table, name, fingerprint = version
    return f"found:{table}|{name}|{grouped(fingerprint)}"


class Komy:
    """komy's browser. A sign-in does not last across the test's moved days, so
    he signs in again on a new day."""

    def __init__(self, actor):
        self.actor, self.day, self.client = actor, None, None

    def _browser(self):
        if self.day != clock.today_eat():
            self.day, self.client = clock.today_eat(), komy_client(Client(), self.actor)
        return self.client

    def get(self, *args):
        return self._browser().get(*args)

    def post(self, *args):
        return self._browser().post(*args)


@pytest.fixture
def signed(komy):
    return Komy(komy)


def record(signed, *versions):
    body = {"finding": "yes"}
    body.update({field(version): "yes" for version in versions} or {"nothing_wrong": "yes"})
    assert signed.post(PAGE, body).status_code == 302
    return page(signed)


def page(signed):
    html = signed.get(PAGE).content.decode()
    return html[html.index("<main"):html.index("</main>")] if "<main" in html else html


def step_finished(signed):
    text = _plain(page(signed))
    assert (NOT_FINISHED in text) != (FINISHED in text)
    return FINISHED in text


def noticed(html, lang="en"):
    return wording.text("figure_corrected_notice", lang) in _plain(html)


def has_confirm(html):
    return "/confirm/" in html


def snapshot(*tokens):
    return (money(), list(ResultMark.objects.order_by("pk").values()),
            [(r.state, r.outputs, r.kept_at, r.set_aside_ref) for r in map(row, tokens)])


def pause_then_resume_stand_in(*tokens):
    """ADR-007 (4) as TASK-065 will do it: the marked pairs get the pause end
    plus 7 days, the "held until resume" mark goes and the pause ends."""
    until = clock.now() + dt.timedelta(days=7)
    for token in tokens:
        ref = row(token).set_aside_ref
        ClaudeEntry.objects.filter(ref=ref).update(release_at=until)
        PictureEntry.objects.filter(ref=ref).update(release_at=until)
        ResultMark.objects.filter(entry_ref=ref, kind=ResultMark.HELD).delete()
    end_pause()
    return until


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("versions", [(), (L1,)], ids=["nothing-wrong", "naming-L1"])
def test_ac1_a_finding_is_its_own_record_the_pause_stays_open_and_no_plan_is_named(signed, versions):
    at(1, 10)
    token = plan_of()
    harm.record(harm.HARM)
    assert "Record a finding" in page(signed)
    at(2, 10)
    html = record(signed, *versions)
    finding = HarmFinding.objects.get()
    table, name, fingerprint = L1
    assert finding.at == clock.now()
    assert finding.versions == ([{"table": table, "version": name, "fingerprint": fingerprint}]
                                if versions else [])
    assert HarmPause.objects.get().state == HarmPause.OPEN
    text = _plain(html)
    assert "The finding is recorded." in text and step_finished(signed)
    if versions:
        assert f"table {table}, version {name}, fingerprint {grouped(fingerprint)}" in text
    else:
        assert "2027-09-02 10:00: no table value found wrong." in text
    plan = row(token)
    for secret in (token, plan.token_hash, str(plan.pk), str(plan.set_aside_ref), VALUES["county"]):
        assert secret not in html and secret not in str(finding.__dict__)
    assert not re.search(r"[0-9a-f]{32}", html) and "/planner/" not in html.replace("/komy/planner/", "")


@pytest.mark.parametrize("body", [
    {}, {"nothing_wrong": "yes", field(L1): "yes"},
    {"found:made_up_layer_table|other|" + grouped("0" * 64): "yes"}, {"found:nonsense": "yes"},
], ids=["neither", "both", "unknown-version", "malformed"])
def test_ac1_a_finding_that_does_not_read_records_nothing(signed, body):
    at(1, 10)
    plan_of()
    harm.record(harm.HARM)
    assert signed.post(PAGE, {"finding": "yes", **body}).status_code == 302
    assert not HarmFinding.objects.exists()


def test_a_finding_with_no_harm_pause_is_refused(signed):
    at(1, 10)
    plan_of()
    assert "Record a finding" not in page(signed)
    record_body = {"finding": "yes", field(L1): "yes"}
    assert signed.post(PAGE, record_body).status_code == 302
    assert not HarmFinding.objects.exists()
    assert "only while a harm pause is open" in _plain(page(signed))


# ------------------------------------------------------------------ AC2

@pytest.mark.parametrize("lang", LANGS)
def test_ac2_every_opening_of_a_plan_that_used_l1_shows_the_notice(signed, lang):
    at(1, 10)
    with_l1 = plan_of(lang=lang), plan_of(step2=True, lang=lang)
    without = plan_of(used=False, lang=lang), plan_of(used=False, step2=True, lang=lang)

    def openings(token):
        client = Client()
        help_page = client.post(f"/planner/{lang}/help/", {"form_token": token}).content.decode()
        return [open_plan(token, lang), help_page, submit(lang=lang, token=token)[1]]

    for token in (*with_l1, *without):
        assert not any(noticed(html, lang) for html in openings(token))
    harm.record(harm.HARM)
    record(signed, L1)
    for token in with_l1:
        before = row(token)
        for html in openings(token):
            assert noticed(html, lang)
            notice = wording.text("figure_corrected_notice", lang)
            assert f'<p class="flag">{notice}</p>' in html
            assert html.index("<h1>") < html.index(notice) < html.index("<h2>")
        visited = row(token).last_visit
        Client().post(f"/planner/{lang}/help/", {"form_token": token})     # help still writes nothing
        assert (row(token).last_visit, row(token).outputs) == (visited, before.outputs)
    assert not has_confirm(open_plan(with_l1[0], lang))
    assert noticed(confirm(with_l1[1], lang), lang)          # a Confirm that shows step 2
    for token in without:
        assert not any(noticed(html, lang) for html in openings(token))
    assert has_confirm(open_plan(without[0], lang))
    entry = wording.ENTRIES["figure_corrected_notice"]
    assert all(text.strip() and not any(c.isdigit() for c in text) for text in entry.values())


@pytest.mark.parametrize("paused", [True, False], ids=["in-pause", "outside-pause"])
def test_ac2_a_confirm_posted_on_a_noticed_step_1_keeps_nothing(signed, paused):
    at(1, 10)
    token = plan_of()
    harm.record(harm.HARM)
    record(signed, L1)
    if not paused:
        end_pause()
    at(3, 10)
    before, asked = money(), requests()
    html = confirm(token)
    if paused:
        assert noticed(html) and not has_confirm(html)
        assert (money(), requests()) == (before, asked) and not ResultMark.objects.exists()
    else:                       # TASK-066: the press remakes step 1 and confirms nothing
        assert not noticed(html) and has_confirm(html)
        assert requests()[0] == asked[0] + 1 and not ResultMark.objects.exists()
    plan = row(token)
    assert plan.state == plan.STATE_PRELIMINARY and plan.kept_at is None
    assert "confirm" not in plan.outputs and plan.last_visit == clock.now()


@pytest.mark.parametrize("step, paused", [("confirm_admit", False), ("confirm_in_pause", True)])
def test_ac2_the_locked_confirm_steps_refuse_a_finding_recorded_after_the_fast_check(
        monkeypatch, signed, step, paused):
    at(1, 10)
    token = plan_of()
    if paused:
        harm.record(harm.HARM)
    real = getattr(claude_money, step)

    def finding_first(*args, **kwargs):
        harm.record(harm.HARM)
        findings.record([L1])
        return real(*args, **kwargs)

    monkeypatch.setattr(claude_money, step, finding_first)
    before, asked = money(), requests()
    html = confirm(token)
    assert noticed(html) and not has_confirm(html)
    assert (money(), requests()) == (before, asked) and not ResultMark.objects.exists()
    assert row(token).state == Plan.STATE_PRELIMINARY and row(token).kept_at is None


def test_ac2_a_held_result_stays_the_held_page(monkeypatch, signed):
    at(1, 10)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        token, _ = submit()
    use_l1(token)
    record(signed, L1)
    assert held_page(open_plan(token), token) and held_page(confirm(token), token)


# ------------------------------------------------------------------ AC3

def p_and_q():
    at(1, 10)
    p, q = plan_of(), plan_of(used=False)
    harm.record(harm.HARM)
    at(3, 10)
    confirm(p)
    confirm(q)
    assert marks(p) == marks(q) == KEPT
    return p, q


def assert_withdrawn(token):
    assert marks(token) == WITHDRAWN
    assert [(state, release) for state, _, release in pair(token)] == [("open", None)] * 2
    plan = row(token)
    assert "confirm" not in plan.outputs and plan.outputs["withdrawn"] == "confirm withdrawn by finding"
    html = open_plan(token)
    assert noticed(html) and not has_confirm(html) and wording.text("plan_title", "en") in _plain(html)


def test_ac3_a_kept_confirm_is_withdrawn_and_the_others_stay_kept(signed):
    at(1, 10)
    another = plan_of()                         # P-like, not pressed
    p, q = p_and_q()
    record(signed, L1)
    assert step_finished(signed)
    assert_withdrawn(p)
    assert marks(q) == KEPT and row(q).outputs["confirm"] == "kept in pause"
    text = _plain(page(signed))
    assert "Held until resume (Confirm withdrawn by a finding): 1, KES 6." in text
    assert "Kept (a Confirm was let through): 1, KES 6." in text
    assert "Picture set-asides of withdrawn Confirms, held until resume: 1, KES 30." in text
    assert "Picture set-asides confirmed, step 2 not yet shown: 1, KES 30." in text
    assert "a result kept back" not in text
    after = snapshot(p, q)
    jobs.sweep()
    assert findings.run_step() == 0 and snapshot(p, q) == after
    # a paused press on a P-like plan after the finding keeps nothing
    before, asked = money(), requests()
    assert noticed(confirm(another))
    assert (money(), requests()) == (before, asked) and marks(another) == set()
    at(20, 10)
    jobs.sweep()
    assert_withdrawn(p)


def test_ac3_stopped_between_the_two_databases_and_retried_by_the_hourly_run(monkeypatch, signed):
    p, q = p_and_q()
    with monkeypatch.context() as patch:
        def stop(row_):
            raise DatabaseError("made-up stop between the two databases")

        patch.setattr(plans, "_write_withdrawal", stop)
        record(signed, L1)
        assert HarmFinding.objects.count() == 1 and not step_finished(signed)
    assert marks(p) == WITHDRAWN and row(p).outputs["confirm"] == "kept in pause"
    ledger = money()
    jobs.sweep()
    assert_withdrawn(p)
    assert marks(q) == KEPT and money()[:2] == ledger[:2] and step_finished(signed)
    after = snapshot(p, q)
    jobs.sweep()
    assert snapshot(p, q) == after


def test_ac3_a_running_step_2_keeps_the_step_unfinished_and_an_unread_database_too(monkeypatch, signed):
    p, _ = p_and_q()
    with policy.system_scope("planner test: a step 2 attempt is running"):
        Plan.objects.filter(pk=row(p).pk).update(state=Plan.STATE_CONFIRMING, attempt_started_at=clock.now())
    record(signed, L1)
    assert not step_finished(signed) and marks(p) == KEPT
    with policy.system_scope("planner test: the attempt ended"):
        Plan.objects.filter(pk=row(p).pk).update(state=Plan.STATE_PRELIMINARY)
    jobs.sweep()
    assert_withdrawn(p)
    assert step_finished(signed)

    def unread(*args, **kwargs):
        raise DatabaseError("made-up: the planner database cannot be read")

    monkeypatch.setattr(plans, "withdrawal_candidates", unread)
    assert not step_finished(signed)


@pytest.mark.parametrize("lost", ["entries", "state"])
def test_the_restore_reconcile_does_not_keep_a_withdrawn_pair_again(signed, lost):
    p, _ = p_and_q()
    record(signed, L1)
    ref = row(p).set_aside_ref
    ResultMark.objects.filter(entry_ref=ref).delete()
    ClaudeEvent.objects.filter(entry_ref=ref).delete()
    if lost == "entries":
        ClaudeEntry.objects.filter(ref=ref).delete()
        PictureEntry.objects.filter(ref=ref).delete()
    else:
        ClaudeEntry.objects.filter(ref=ref).update(release_at=clock.now() + dt.timedelta(days=7))
        PictureEntry.objects.filter(ref=ref).update(release_at=clock.now() + dt.timedelta(days=7))
    at(20, 10)
    for _ in range(2):
        call_command("reconcile_claude_pot")
        call_command("reconcile_picture_pot")
        assert [(state, release) for state, _, release in pair(p)] == [("open", None)] * 2
        assert marks(p) == {ResultMark.HELD, ResultMark.WITHDRAWN}
        assert not ClaudeEvent.objects.filter(entry_ref=ref, kind=ClaudeEvent.KEPT).exists()


def test_the_restore_reconcile_leaves_a_date_the_resume_gave(signed):
    p, _ = p_and_q()
    record(signed, L1)
    until = pause_then_resume_stand_in(p)
    dated = pair(p)
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert pair(p) == dated and dated[0][2] == dated[1][2] == until and marks(p) == DATED


# ------------------------------------------------------------------ AC4

def test_ac4_kept_in_one_pause_noticed_in_the_next(signed):
    r, _ = p_and_q()
    record(signed)                              # pause 1 names no version
    assert marks(r) == KEPT
    end_pause()
    at(10, 10)
    harm.record(harm.HARM)
    record(signed, L1)
    assert_withdrawn(r)


def test_ac4_a_pair_withdrawn_in_pause_1_keeps_its_date_at_a_second_finding(signed):
    p, _ = p_and_q()
    record(signed, L1)
    until = pause_then_resume_stand_in(p)
    html = open_plan(p)                                 # TASK-066: the visit remakes step 1
    assert not noticed(html) and has_confirm(html)
    use_l1(p)                                           # the second finding names a version it used
    at(5, 10)
    harm.record(harm.HARM)
    before = snapshot(p)
    record(signed, L1)
    jobs.sweep()
    assert snapshot(p) == before and marks(p) == DATED and step_finished(signed)
    assert [release for _, _, release in pair(p)] == [until, until]
    clock.set(until + dt.timedelta(hours=1))
    jobs.sweep()
    assert [state for state, _, _ in pair(p)] == ["released"] * 2


def test_ac4_let_through_outside_a_pause_made_or_held_step_2_are_not_in_scope(monkeypatch, signed):
    at(1, 10)
    failed, made = plan_of(), plan_of(step2=True)
    with monkeypatch.context() as patch:
        patch.setenv("NAKURU_PLANNER_STANDIN_MODE", "error")
        confirm(failed)                         # let through outside any pause; step 2 failed
    assert row(failed).state == Plan.STATE_PRELIMINARY and row(failed).kept_at
    held = plan_of()
    with monkeypatch.context() as patch:
        report_during_request(patch)
        assert held_page(confirm(held), held)   # its step 2 is held
    confirm(failed)                             # a paused press on an already kept pair
    before = snapshot(failed, made, held)
    record(signed, L1)
    jobs.sweep()
    assert snapshot(failed, made, held) == before and step_finished(signed)
    assert marks(failed) == set() and marks(held) == {ResultMark.HELD_STEP2}


# ------------------------------------------------------------------ AC5

def test_ac5_the_finding_action_needs_komy_the_second_factor_and_the_form_token(monkeypatch, world):
    at(1, 10)
    plan_of()
    harm.record(harm.HARM)
    signed = komy_client(Client(), world.komy)
    strict = Client(enforce_csrf_checks=True)
    strict.cookies = signed.cookies
    html = strict.get(PAGE).content.decode()
    ran = []
    monkeypatch.setattr(findings, "run_step", lambda: ran.append(True))
    body = {"finding": "yes", field(L1): "yes"}
    for extra in ({}, {"csrfmiddlewaretoken": "wrong"}):
        assert strict.post(PAGE, {**body, **extra}).status_code == 403
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        assert signed_in_client(Client(), party, role).post(PAGE, body).status_code in (302, 403), role
    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.post(PAGE, body)
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"
    assert Client().post(PAGE, body).status_code == 302
    assert not HarmFinding.objects.exists() and not ran
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
    assert strict.post(PAGE, {**body, "csrfmiddlewaretoken": token}).status_code == 302
    assert HarmFinding.objects.count() == 1 and ran == [True]
