"""TASK-065 (I-002 SLICE-014, FR-014, FR-017, ADR-007 (4), ADR-012, VER-024,
VER-029, VER-208, VER-209, VER-220): komy's resume after a harm pause.

AC1 the refusal; AC2 what is removed and what is shown; AC3 faults, retries and
a change between the steps; AC4 the pause-end date; AC5 after the resume, and
the held-result fixture; AC6 who may press. Made-up data only (CON-004): the
made-up table versions L1 and L2 are files written into a temporary directory
that the planner's loaded table files include for the test; both stand-ins; no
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
from apps.planner import (
    check, claude_money, client, findings, harm, jobs, picture_loop, picture_standin, plans, resume, standin, wording,
)
from apps.planner.models import (
    ClaudeEntry, ClaudeMonth, HarmFinding, HarmPause, Picture, PictureEntry, PictureMonth, Plan,
    ResultMark, ResumeRun, Step2Count,
)
from tests.test_content_backoffice import komy_client
from tests.test_content_reader_cookies import komy_signed_in_client
from tests.test_planner_task036 import VALUES, _plain, busy, open_kes, submit
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task051_money import states, tick
from tests.test_planner_task063 import (
    at, figures, held_page, marks, money, pair, planner_world, report_during_request, requests, says,
)
from tests.test_task001_access import signed_in_client

__all__ = ["planner_world"]      # the made-up money world of TASK-063, autouse here too

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

PAGE = "/komy/planner/"
TABLE = "made_up_layer_table"


class Tables:
    """The made-up versions L1 and L2 and their approval records, as table
    files the planner loads."""

    def __init__(self, directory):
        self.directory = directory

    def add(self, label, approved=True, checked=False, recheck=False, file=None):
        file = file or label.lower().replace("-", "_")
        raw = (f"table,version,checked\n{TABLE},{label},{'yes' if checked else 'no'}\n"
               f"key,value\nmade_up,{label}\n").encode()
        (self.directory / f"{file}.csv").write_bytes(raw)
        fingerprint = hashlib.sha256(raw).hexdigest()
        self.approve(file, label, fingerprint if approved else "0" * 64, recheck)
        return TABLE, label, fingerprint

    def approve(self, file, label, fingerprint, recheck=False):
        lines = ["# Made-up approval record (not komy's real approval).",
                 "table,version,fingerprint,approved_by,approved_on,status",
                 f"{TABLE},{label},{fingerprint},made-up approver,2027-09-01,made up and unchecked"]
        if recheck:
            lines.append(f"{TABLE},{label},{fingerprint},made-up checker,2027-09-02,re-check of the changed values")
        (self.directory / f"{file}.approval.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def versions(tmp_path, monkeypatch):
    real = findings.table_dirs()
    monkeypatch.setattr(findings, "table_dirs", lambda: real + [tmp_path])
    return Tables(tmp_path)


@pytest.fixture(autouse=True)
def clean_resume(settings):
    settings.PLANNER_CLAUDE_CAP_KES = "1000"
    settings.PLANNER_PICTURE_BUDGET_KES = "3000"
    HarmFinding.objects.all().delete()
    ResumeRun.objects.all().delete()
    yield
    HarmFinding.objects.all().delete()
    ResumeRun.objects.all().delete()


def help_plan(token, lang="en"):
    return Client().post(f"/planner/{lang}/help/", {"form_token": token}).content.decode()


def use(token, version, held_step2=False, checked=False):
    """The plan's step 1 (or held step 2) used this made-up version."""
    plan = row(token)
    table, name, fingerprint = version
    entry = {"table": table, "version": name, "fingerprint": fingerprint, "checked": checked}
    with policy.system_scope("planner test: a made-up version on a plan"):
        if held_step2:
            held = plan.outputs["held_step2"]
            outputs = {**plan.outputs, "held_step2": {**held, "tables_used": held["tables_used"] + [entry]}}
            Plan.objects.filter(pk=plan.pk).update(outputs=outputs)
        else:
            Plan.objects.filter(pk=plan.pk).update(tables_used=plan.tables_used + [entry])


def plan_of(version=None, lang="en"):
    clock.advance(seconds=1)
    token, _ = submit(lang=lang)
    if version:
        use(token, version)
    return token


def held_step1(monkeypatch, version=None, lang="en"):
    """A step 1 whose request ran when the report came."""
    clock.advance(seconds=1)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        token, html = submit(lang=lang)
    assert held_page(html, token, lang)
    if version:
        use(token, version)
    return token


def held_step2(monkeypatch, token, version=None, lang="en"):
    """The plan's step 2 request ran when the report came."""
    with monkeypatch.context() as patch:
        report_during_request(patch)
        assert held_page(confirm(token, lang), token, lang)
    if version:
        use(token, version, held_step2=True)
    return token


def unpause():
    """Between two held results of one test the pause is lifted by hand, so the
    next request can start and meet a report of its own."""
    HarmPause.objects.all().delete()


def state():
    pause = HarmPause.objects.first()
    return None if pause is None else pause.state


def snapshot(*tokens):
    return (money(), list(ResultMark.objects.order_by("pk").values()), list(HarmPause.objects.values()),
            [(r.state, r.result, r.outputs, r.tables_used, r.kept_at, r.set_aside_ref, r.last_visit)
             for r in map(row, tokens)])


def releases(token):
    return [release for _, _, release in pair(token)]


@pytest.fixture
def signed(komy):
    class Komy:
        """A sign-in does not last across the test's moved days."""
        day, client = None, None

        def browser(self):
            if self.day != clock.today_eat():
                self.day, self.client = clock.today_eat(), komy_client(Client(), komy)
            return self.client

        def get(self):
            html = self.browser().get(PAGE).content.decode()
            return html[html.index("<main"):html.index("</main>")] if "<main" in html else html

        def press(self, value="start"):
            assert self.browser().post(PAGE, {"resume": value}).status_code == 302
            return _plain(self.get())

    return Komy()


ENDED = "The harm pause has ended. New plans can start."
REFUSED = "Resume refused."
UNFINISHED = "The resume is not finished, so the harm pause stays on."


# ------------------------------------------------------------------ AC1

def test_ac1_refused_until_the_version_found_wrong_has_an_approved_newer_one(versions, signed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = plan_of(l1)
    harm.record(harm.HARM)
    findings.record([l1])
    at(2, 10)
    before = snapshot(token)
    assert resume.refusal() == [(resume.NOT_REPLACED, *l1)]
    text = signed.press()
    assert REFUSED in text and "Found wrong and still loaded with no newer approved version" in text
    assert snapshot(token) == before and not ResumeRun.objects.exists()
    html = signed.get()                                 # the refusal names a fingerprint, grouped
    assert "A resume is refused now" in _plain(html) and not re.search(r"[0-9a-f]{32}", html)
    l2 = versions.add("made-up-L2", approved=False)     # its record names another fingerprint
    assert resume.refusal() == [(resume.NOT_REPLACED, *l1)] and REFUSED in signed.press()
    assert snapshot(token) == before
    versions.approve("made_up_l2", "made-up-L2", l2[2])
    assert resume.refusal() == []
    html = signed.get()
    assert not re.search(r"[0-9a-f]{32}", html) and "A resume is refused now" not in _plain(html)
    assert ENDED in signed.press() and state() is None
    assert ResumeRun.objects.get().ended_at == clock.now()
    assert list(l2) in ResumeRun.objects.get().versions


@pytest.mark.parametrize("approved", [True, False], ids=["approved", "unapproved"])
def test_ac1_a_named_version_no_longer_loaded_blocks_nothing(versions, approved):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = plan_of(l1)
    harm.record(harm.HARM)
    findings.record([l1])
    versions.add("made-up-L2", approved=approved, file="made_up_l1")   # L2 takes L1's file
    assert resume.refusal() == [] and resume.press() == resume.ENDED
    assert row(token).state == Plan.STATE_PRELIMINARY


@pytest.mark.parametrize("where", ["the named version", "the newer version", "a plan"])
def test_ac1_a_checked_table_needs_the_checkers_re_check(versions, where):
    at(1, 10)
    l1 = versions.add("made-up-L1", checked=where == "the named version")
    token = plan_of()
    use(token, l1, checked=where == "a plan")
    harm.record(harm.HARM)
    findings.record([l1])
    l2 = versions.add("made-up-L2", checked=where == "the newer version")
    before = snapshot(token)
    assert resume.refusal() == [(resume.NOT_RECHECKED, *l1)]
    with pytest.raises(resume.Refused):
        resume.press()
    assert snapshot(token) == before
    versions.approve("made_up_l2", "made-up-L2", l2[2], recheck=True)
    assert resume.press() == resume.ENDED and state() is None


def test_ac1_refused_while_the_latest_findings_step_has_not_finished(versions, signed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = plan_of(l1)
    harm.record(harm.HARM)
    confirm(token)                                      # kept during the pause
    with policy.system_scope("planner test: a step 2 attempt is running"):
        Plan.objects.filter(pk=row(token).pk).update(state=Plan.STATE_CONFIRMING, attempt_started_at=clock.now())
    findings.record([l1])
    versions.add("made-up-L2")
    before = snapshot(token)
    assert resume.refusal() == [resume.STEP_NOT_FINISHED]
    assert "The finding step has not finished for the latest finding." in signed.press()
    assert snapshot(token) == before
    with policy.system_scope("planner test: the attempt ended"):
        Plan.objects.filter(pk=row(token).pk).update(state=Plan.STATE_PRELIMINARY)
    findings.run_step()
    assert ENDED in signed.press()


def test_ac1_a_reason_appearing_between_the_two_checks_leaves_the_pause_open(monkeypatch, versions, signed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = plan_of(l1)
    harm.record(harm.HARM)
    before, real, calls = snapshot(token), resume.refusal, []

    def refusal():
        reasons = real()
        if not calls:
            findings.record([l1])                       # recorded right after the first check
        calls.append(reasons)
        return reasons

    monkeypatch.setattr(resume, "refusal", refusal)
    with pytest.raises(resume.Refused):
        resume.press()
    assert calls[0] == [] and calls[1] and state() == HarmPause.OPEN
    assert snapshot(token) == before and not ResumeRun.objects.exists()


def test_a_resume_with_no_finding_and_nothing_held_ends_the_pause(signed):
    at(1, 10)
    harm.record(harm.HARM)
    asked = requests()
    assert "Resume (end the harm pause)" in signed.get()
    assert ENDED in signed.press() and state() is None and requests() == asked
    assert "Resume (end the harm pause)" not in signed.get()
    assert "No harm pause is open. Nothing is changed." in signed.press()
    assert "No resume is under way." in signed.press("finish")
    assert shown_plan(submit()[1])
    harm.record(harm.HARM)                              # a later report pauses again
    assert state() == HarmPause.OPEN and HarmPause.objects.get().opened_at == clock.now()


def shown_plan(html):
    return wording.text("plan_title", "en") in _plain(html)


def shown(token):
    return wording.text("step2.title", "en") in _plain(open_plan(token))


# ------------------------------------------------------------------ AC2

def assert_removed_step1(token, lang="en"):
    plan = row(token)
    assert plan.result == "" and plan.outputs["remake_due"] == "step1"
    assert set(plan.outputs) <= {"remake_due", "held", "resumed"}


def remake_page(html, token, lang="en"):
    return (says(html, "message_busy", lang) and f"/planner/{lang}/p/{token}/" in html
            and "<section" not in html and "KES" not in _plain(html) and "/confirm/" not in html)


def openings(token, lang="en"):
    """Every route that shows a result, with no visit: help and a link preview."""
    return [help_plan(token, lang), Client().get(f"/planner/{lang}/p/{token}/").content.decode()]


def no_result(html):
    return "<section" not in html and "KES" not in _plain(html)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_ac2_changed_results_are_removed_before_the_pause_ends_and_the_others_shown(
        monkeypatch, versions, signed, lang):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    gone1 = held_step1(monkeypatch, l1, lang)
    unpause()
    kept1 = held_step1(monkeypatch, None, lang)
    unpause()
    gone2 = held_step2(monkeypatch, plan_of(None, lang), l1, lang)
    unpause()
    kept2 = held_step2(monkeypatch, plan_of(None, lang), None, lang)
    findings.record([l1])
    versions.add("made-up-L2")
    at(3, 10)
    stored = {token: row(token) for token in (kept1, gone2, kept2)}
    step2_count, asked = Step2Count.objects.get().count, requests()
    seen, seen_step1, real = [], [], resume._end

    def end(*args):
        assert state() == HarmPause.RESUMING
        assert_removed_step1(gone1)
        for token in (gone1, kept1, kept2):             # still marked held: nothing of a result
            seen.extend(openings(token, lang))
        # the removed step 2 is gone: its plan already shows its own step 1, and no step 2
        seen_step1.extend(openings(gone2, lang))
        return real(*args)

    monkeypatch.setattr(resume, "_end", end)
    assert ENDED in signed.press() and requests() == asked
    assert len(seen) == 6 and all(no_result(page) for page in seen)
    assert len(seen_step1) == 2
    assert all(wording.text("step2.title", lang) not in _plain(page) for page in seen_step1)
    assert_removed_step1(gone1)
    assert "held_step2" not in row(gone2).outputs and row(gone2).outputs["remake_due"] == "step2"
    assert (row(gone2).result, row(gone2).tables_used) == (stored[gone2].result, stored[gone2].tables_used)
    assert not ResultMark.objects.exists() and Step2Count.objects.get().count == step2_count
    assert releases(gone2) == [None, None]              # its set-asides stay kept
    assert not {"held", "held_reply"} & set(row(kept1).outputs)     # kept: no copy left
    assert "reply" not in row(kept2).outputs["held_step2"]

    # a removed step 1: no part of it by any route
    before = money()
    for html in (help_plan(gone1, lang), submit(token=gone1, lang=lang)[1]):
        assert remake_page(html, gone1, lang)
    assert (money(), requests()) == (before, asked)
    html = (open_plan if lang == "en" else confirm)(gone1, lang)    # TASK-066: a counted visit remakes it
    assert wording.text("plan_title", lang) in _plain(html) and requests()[0] == asked[0] + 1
    assert row(gone1).state == Plan.STATE_PRELIMINARY and "remake_due" not in row(gone1).outputs
    # a removed step 2: the plan is step 1 again; a Confirm keeps and asks nothing
    html = help_plan(gone2, lang)
    assert wording.text("plan_title", lang) in _plain(html) and requests()[0] == asked[0] + 1
    html = (confirm if lang == "en" else open_plan)(gone2, lang)    # TASK-066: remade as step 2
    assert wording.text("step2.title", lang) in _plain(html) and row(gone2).state == Plan.STATE_STEP2
    assert requests()[0] == asked[0] + 2 and Step2Count.objects.get().count == step2_count
    asked = requests()

    # a kept step 1 is shown as written
    html = open_plan(kept1, lang)
    assert wording.text("plan_title", lang) in _plain(html) and row(kept1).result == stored[kept1].result
    # a kept held step 2: help shows it and writes nothing; the opening shows it as written
    before = snapshot(kept2)
    assert wording.text("step2.title", lang) in _plain(help_plan(kept2, lang)) and snapshot(kept2) == before
    html = open_plan(kept2, lang)
    held = stored[kept2].outputs["held_step2"]
    assert wording.text("step2.title", lang) in _plain(html) and row(kept2).state == Plan.STATE_STEP2
    assert (row(kept2).result, row(kept2).tables_used) == (held["result"], held["tables_used"])
    assert [s for s, _, _ in pair(kept2)][0] == "released"
    assert requests()[0] == asked[0] and Step2Count.objects.get().count == step2_count
    assert wording.text("step2.title", lang) in _plain(open_plan(kept2, lang))


@pytest.mark.parametrize("route", ["confirm", "repeat submit"])
def test_ac2_a_kept_held_step_2_is_shown_by_a_confirm_or_a_repeated_submit_too(monkeypatch, route):
    at(1, 10)
    token = held_step2(monkeypatch, plan_of())
    assert resume.press() == resume.ENDED
    asked = requests()
    html = confirm(token) if route == "confirm" else submit(token=token)[1]
    assert is_step2(token) and wording.text("step2.title", "en") in _plain(html)
    assert requests()[0] == asked[0] and Step2Count.objects.get().count == 1


def made_up_word_list(monkeypatch, word):
    """A changed word list, as a release would carry it: `word` is withheld."""
    monkeypatch.setitem(check._PLAIN, "structural", check._withhold([word]))


@pytest.mark.parametrize("lang", ["en", "sw"])
@pytest.mark.parametrize("step", [1, 2])
@pytest.mark.parametrize("fails", [False, True], ids=["still-passes", "now-withheld"])
def test_ac2_a_changed_word_list_is_checked_again_with_no_request(monkeypatch, step, fails, lang):
    at(1, 10)
    token = (held_step1(monkeypatch, None, lang) if step == 1
             else held_step2(monkeypatch, plan_of(None, lang), None, lang))
    checked, real = [], check.check_reply

    def check_reply(reply, inputs, slots, language, layout=check.SECTIONS):
        checked.append(language)
        return real(reply, inputs, slots, language, layout)

    monkeypatch.setattr(check, "check_reply", check_reply)
    plan = row(token)
    kept = plan.outputs["held_reply"] if step == 1 else plan.outputs["held_step2"]["reply"]
    assert kept["lang"] == lang
    reply = kept["text"]
    words = [w for w in re.findall(r"[A-Za-z]{4,}", re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", reply))]
    made_up_word_list(monkeypatch, words[0] if fails else "zzmadeupword")
    asked = requests()
    assert resume.press() == resume.ENDED and requests() == asked and checked == [lang]
    html = open_plan(token, lang)
    assert requests()[0] == asked[0] + fails            # TASK-066: a removed result is remade at the visit
    if not fails:
        assert wording.text("plan_title" if step == 1 else "step2.title", lang) in _plain(html)
    elif step == 1:                                     # the remade reply is withheld too: still due
        assert row(token).result == "" and row(token).outputs["remake_due"] == "step1"
        assert set(row(token).outputs) <= {"remake_due", "held", "resumed", "remakes"}
        assert remake_page(html, token, lang) and releases(token)[0] == clock.now() + dt.timedelta(days=7)
    else:
        assert row(token).state == Plan.STATE_PRELIMINARY and row(token).outputs["remake_due"] == "step2"


def test_ac2_a_held_result_with_no_kept_reply_is_removed(monkeypatch):
    at(1, 10)
    token = held_step1(monkeypatch)
    with policy.system_scope("planner test: a row held without the reply"):
        outputs = {k: v for k, v in row(token).outputs.items() if k != "held_reply"}
        Plan.objects.filter(pk=row(token).pk).update(outputs=outputs)
    assert resume.press() == resume.ENDED
    assert_removed_step1(token)


def during_settle(monkeypatch, action):
    """`action` runs after the reply was stored and before its settle."""
    real = claude_money.settle

    def settle(*args, **kwargs):
        action()
        return real(*args, **kwargs)

    monkeypatch.setattr(claude_money, "settle", settle)


def drop_pending():
    """The hourly job dropped the "pending" mark before the pause was recorded."""
    ResultMark.objects.filter(kind=ResultMark.PENDING).delete()


@pytest.mark.parametrize("how", ["resumed during the request", "resumed before the settle",
                                 "pause gone before the settle", "pending mark dropped"])
def test_ac2_a_plan_that_is_not_held_keeps_no_reply(monkeypatch, how):
    at(1, 10)
    ended = []

    def press():
        ended.append(resume.press())

    with monkeypatch.context() as patch:
        report_during_request(patch)                    # admitted before the report
        if how == "resumed during the request":
            ask = client.ask

            def resumed(*args, **kwargs):
                reply = ask(*args, **kwargs)
                press()
                return reply

            patch.setattr(client, "ask", resumed)
        else:
            during_settle(patch, {"resumed before the settle": press, "pause gone before the settle": unpause,
                                  "pending mark dropped": drop_pending}[how])
        token, html = submit()
    assert shown_plan(html) and not {"held", "held_reply"} & set(row(token).outputs)
    assert ResultMark.HELD not in marks(token)
    assert ended == ([resume.ENDED] if how.startswith("resumed") else [])


@pytest.mark.parametrize("step", [1, 2])
def test_ac2_only_a_held_result_keeps_the_reply_until_the_resume_has_judged_it(monkeypatch, step):
    at(1, 10)
    token = held_step1(monkeypatch) if step == 1 else held_step2(monkeypatch, plan_of())
    outputs = row(token).outputs
    assert (outputs["held_reply"] if step == 1 else outputs["held_step2"]["reply"])
    assert resume.press() == resume.ENDED
    outputs = row(token).outputs
    assert not {"held", "held_reply"} & set(outputs) and "reply" not in outputs.get("held_step2", {})


def test_the_restore_to_a_point_in_the_pause_holds_a_resumed_result_again(monkeypatch):
    at(1, 10)
    token = held_step1(monkeypatch)
    ref = row(token).set_aside_ref
    assert resume.press() == resume.ENDED and "held" not in row(token).outputs
    # the platform database goes back: the pause and the held mark return, undated
    HarmPause.objects.create(id=1, state=HarmPause.OPEN, opened_at=clock.now())
    ResultMark.objects.create(entry_ref=ref, kind=ResultMark.HELD, at=clock.now())
    ClaudeEntry.objects.filter(ref=ref).update(release_at=None)
    PictureEntry.objects.filter(ref=ref).update(release_at=None)
    at(10, 10)                                          # past first start plus 7 days
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert [s for s, _, _ in pair(token)] == ["open"] * 2 and releases(token) == [None, None]
    # judged again with no reply kept: removed, never shown unchecked
    assert resume.press() == resume.ENDED
    assert_removed_step1(token)


def test_ac2_a_stale_pending_mark_on_a_shown_step_2_does_not_stop_the_resume():
    at(1, 10)
    token = plan_of()
    confirm(token)
    assert is_step2(token)
    ResultMark.objects.create(entry_ref=row(token).set_aside_ref, kind=ResultMark.PENDING, at=clock.now())
    harm.record(harm.HARM)
    before = row(token).result
    assert resume.press() == resume.ENDED and not ResultMark.objects.exists()
    assert row(token).result == before and shown(token)


@pytest.mark.parametrize("plan_state", [Plan.STATE_CONFIRMING, Plan.STATE_STEP2])
def test_ac3_a_held_step_1_on_a_plan_that_is_not_step_1_is_not_dated(monkeypatch, plan_state):
    at(1, 10)
    token = held_step1(monkeypatch)
    with policy.system_scope("planner test: a state the resume does not handle"):
        Plan.objects.filter(pk=row(token).pk).update(state=plan_state, attempt_started_at=clock.now())
    assert resume.press() == resume.UNFINISHED
    assert state() == HarmPause.RESUMING and releases(token) == [None, None]


def unsettled(monkeypatch, token):
    """A step 1 whose settle failed during a pause: stored, not shown, no held mark."""
    def broken(*args, **kwargs):
        raise RuntimeError("made-up fault")

    with monkeypatch.context() as patch:
        patch.setattr(claude_money, "settle", broken)
        report_during_request(patch)
        with pytest.raises(RuntimeError):
            submit(token=token)
    assert marks(token) == {ResultMark.PENDING}
    return token


@pytest.mark.parametrize("changed", [False, True], ids=["unchanged", "changed"])
def test_ac2_an_unsettled_step_1_is_judged_like_a_held_one_and_gets_no_date(monkeypatch, versions, changed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = unsettled(monkeypatch, "c" * 64)
    release = claude_money.ClaudeEntry.objects.get(ref=row(token).set_aside_ref).release_at
    if changed:
        use(token, l1)
        findings.record([l1])
        versions.add("made-up-L2")
    assert held_page(open_plan(token), token) and resume.press() == resume.ENDED
    assert not ResultMark.objects.exists()
    assert ClaudeEntry.objects.get(ref=row(token).set_aside_ref).release_at == release
    asked = requests()[0]
    html = open_plan(token)
    assert shown_plan(html) and requests()[0] == asked + changed     # TASK-066: a removed one is remade
    assert "remake_due" not in row(token).outputs


# ------------------------------------------------------------------ AC3

def two_held(monkeypatch, versions):
    """Two held step 1 results, one of which used the version found wrong."""
    at(1, 10)
    l1 = versions.add("made-up-L1")
    gone = held_step1(monkeypatch, l1)
    unpause()
    kept = held_step1(monkeypatch)
    findings.record([l1])
    versions.add("made-up-L2")
    at(3, 10)
    return gone, kept


def assert_still_paused(*tokens):
    assert state() == HarmPause.RESUMING and harm.paused()
    for token in tokens:
        assert held_page(open_plan(token), token) and releases(token) == [None, None]
    asked = requests()
    assert says(submit()[1], "message_pause") and requests() == asked


def assert_done(gone, kept):
    assert state() is None and releases(gone) == releases(kept) == [clock.now() + dt.timedelta(days=7)] * 2
    assert_removed_step1(gone)
    asked = requests()[0]
    assert shown_plan(open_plan(gone)) and shown_plan(open_plan(kept))   # TASK-066: the removed one is remade
    assert requests()[0] == asked + 1 and "remake_due" not in row(gone).outputs
    assert all(v["table"] != TABLE for v in row(gone).tables_used)
    before = snapshot(gone, kept)
    jobs.sweep()
    assert resume.finish() is None and snapshot(gone, kept) == before


@pytest.mark.parametrize("by", ["finish", "hourly"])
def test_ac3_the_planner_database_lost_in_step_2(monkeypatch, versions, signed, by):
    gone, kept = two_held(monkeypatch, versions)

    def lost(*args, **kwargs):
        raise DatabaseError("made-up: the planner database cannot be reached")

    with monkeypatch.context() as patch:
        patch.setattr(plans, "judge_held_step1", lost)
        assert UNFINISHED in signed.press()
        assert_still_paused(gone, kept)
        jobs.sweep()                                    # still lost: nothing changes
        assert state() == HarmPause.RESUMING and releases(kept) == [None, None]
    assert "Finish resume" in signed.get()
    if by == "finish":
        assert ENDED in signed.press("finish")
    else:
        jobs.sweep()
    assert_done(gone, kept)


@pytest.mark.parametrize("by", ["finish", "hourly"])
def test_ac3_the_process_killed_in_the_middle_of_step_2(monkeypatch, versions, by):
    gone, kept = two_held(monkeypatch, versions)
    real, calls = plans.judge_held_step1, []

    def killed(*args):
        if calls:
            raise KeyboardInterrupt
        calls.append(args)
        return real(*args)

    with monkeypatch.context() as patch:
        patch.setattr(plans, "judge_held_step1", killed)
        with pytest.raises(KeyboardInterrupt):
            resume.press()
    assert_still_paused(gone, kept)
    if by == "finish":
        assert resume.finish() == resume.ENDED
    else:
        jobs.sweep()
    assert_done(gone, kept)


def before_the_end(monkeypatch, action):
    """`action` happens between step 2 and step 3, once."""
    real, done = resume._end, []

    def end(*args):
        if not done:
            done.append(True)
            action()
        return real(*args)

    monkeypatch.setattr(resume, "_end", end)


def test_ac3_a_version_changed_between_the_steps_and_the_retry_compares_the_new_set(monkeypatch, versions):
    gone, kept = two_held(monkeypatch, versions)
    added = []
    before_the_end(monkeypatch, lambda: added.append(versions.add("made-up-L3")))
    assert resume.press() == resume.UNFINISHED
    assert state() == HarmPause.RESUMING and releases(kept) == [None, None]
    assert list(added[0]) not in ResumeRun.objects.get().versions
    assert held_page(open_plan(kept), kept)
    assert resume.finish() == resume.ENDED
    assert list(added[0]) in ResumeRun.objects.get().versions
    assert_done(gone, kept)


def test_ac3_a_result_held_between_the_steps_is_not_dated_until_it_is_judged(monkeypatch, versions):
    gone, kept = two_held(monkeypatch, versions)

    def held_late():
        ResultMark.objects.create(entry_ref=row(gone).set_aside_ref, kind=ResultMark.HELD_STEP2, at=clock.now())
        with policy.system_scope("planner test: its attempt still runs"):
            Plan.objects.filter(pk=row(gone).pk).update(state=Plan.STATE_CONFIRMING, attempt_started_at=clock.now())

    before_the_end(monkeypatch, held_late)
    assert resume.press() == resume.UNFINISHED
    assert resume.finish() == resume.UNFINISHED         # the attempt still runs
    assert state() == HarmPause.RESUMING and releases(kept) == [None, None]


@pytest.mark.parametrize("what", ["harm report", "finding"])
def test_ac3_a_report_or_a_finding_during_the_resume_stops_its_end(monkeypatch, versions, what):
    gone, kept = two_held(monkeypatch, versions)
    action = (lambda: harm.record(harm.HARM)) if what == "harm report" else (lambda: findings.record([]))
    before_the_end(monkeypatch, action)
    assert resume.press() == resume.UNFINISHED
    assert releases(kept) == [None, None]
    if what == "harm report":
        assert state() == HarmPause.OPEN
        jobs.sweep()                                    # the hourly run does not end an open pause
        assert state() == HarmPause.OPEN and resume.finish() is None
        assert resume.press() == resume.ENDED
    else:
        assert state() == HarmPause.RESUMING
        assert resume.finish() == resume.ENDED
    assert_done(gone, kept)


def test_ac3_a_failing_finding_step_or_resume_stops_no_money_step(monkeypatch):
    at(1, 10)
    token = plan_of()
    harm.record(harm.HARM)
    HarmPause.objects.update(state=HarmPause.RESUMING)

    def lost(*args, **kwargs):
        raise DatabaseError("made-up fault")

    monkeypatch.setattr(findings, "run_step", lost)
    monkeypatch.setattr(resume, "finish", lost)
    released = []
    monkeypatch.setattr(claude_money, "release_shown", lambda *a: released.append(True) or 0)
    at(8, 11)
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}
    assert released and state() == HarmPause.RESUMING
    assert ClaudeEntry.objects.get(ref=row(token).set_aside_ref).state != "open"


# ------------------------------------------------------------------ AC4

def held_and_withdrawn(monkeypatch, versions):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    withdrawn = plan_of(l1)
    held = held_step1(monkeypatch)
    confirm(withdrawn)                                  # kept during the pause
    findings.record([l1])                               # and withdrawn
    versions.add("made-up-L2")
    return held, withdrawn


def test_ac4_the_pause_end_dates_both_pots_and_nothing_else_does(monkeypatch, versions):
    held, withdrawn = held_and_withdrawn(monkeypatch, versions)
    at(5, 10)
    with monkeypatch.context() as patch:
        def lost(*args, **kwargs):
            raise DatabaseError("made-up fault")

        patch.setattr(claude_money, "date_held", lost)
        assert resume.press() == resume.UNFINISHED
    assert releases(held) == releases(withdrawn) == [None, None]
    assert marks(held) == {ResultMark.HELD} and state() == HarmPause.RESUMING
    at(20, 9)
    jobs.sweep()
    until = clock.eat(2027, 9, 27, 9)
    assert releases(held) == releases(withdrawn) == [until, until]
    assert marks(held) == set() and marks(withdrawn) == {ResultMark.KEPT_IN_PAUSE, ResultMark.WITHDRAWN}
    # a second pause before the date does not move it
    at(22, 9)
    harm.record(harm.HARM)
    findings.record([])
    assert resume.press() == resume.ENDED and releases(held) == releases(withdrawn) == [until, until]
    for day in range(23, 28):                           # opened every day
        at(day, 8)
        open_plan(held)
        open_plan(withdrawn)
    jobs.sweep()
    assert [s for s, _, _ in pair(held) + pair(withdrawn)] == ["open"] * 4
    at(27, 10)
    jobs.sweep()
    assert [s for s, _, _ in pair(held) + pair(withdrawn)] == ["released"] * 4


@pytest.mark.parametrize("lost", ["entries", "state"])
def test_the_restore_reconcile_keeps_the_date_the_resume_gave(monkeypatch, versions, lost):
    held, withdrawn = held_and_withdrawn(monkeypatch, versions)
    assert resume.press() == resume.ENDED
    until = clock.now() + dt.timedelta(days=7)
    refs = [row(token).set_aside_ref for token in (held, withdrawn)]
    ResultMark.objects.all().delete()
    if lost == "entries":
        ClaudeEntry.objects.filter(ref__in=refs).delete()
        PictureEntry.objects.filter(ref__in=refs).delete()
    else:
        ClaudeEntry.objects.filter(ref__in=refs).update(release_at=None)
        PictureEntry.objects.filter(ref__in=refs).update(release_at=None)
    at(3, 10)
    for _ in range(2):
        call_command("reconcile_claude_pot")
        call_command("reconcile_picture_pot")
        assert releases(held) == releases(withdrawn) == [until, until]
        assert not ResultMark.objects.filter(kind__in=(ResultMark.HELD, ResultMark.HELD_STEP2)).exists()
    assert shown_plan(open_plan(held))
    at(9, 10)
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert [s for s, _, _ in pair(held) + pair(withdrawn)] == ["released"] * 4


@pytest.mark.parametrize("then", ["shown", "removed", "not yet shown"])
def test_the_restore_reconcile_does_not_hold_a_step_2_again(monkeypatch, versions, then):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = held_step2(monkeypatch, plan_of(), l1 if then == "removed" else None)
    if then == "removed":
        findings.record([l1])
        versions.add("made-up-L2")
    assert resume.press() == resume.ENDED
    if then == "shown":
        open_plan(token)
    at(2, 10)
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert not marks(token) & {ResultMark.HELD, ResultMark.HELD_STEP2}
    asked = requests()[0]
    html = open_plan(token)
    assert wording.text("step2.title", "en") in _plain(html)     # TASK-066: a removed one is remade
    assert requests()[0] == asked + (then == "removed")


# ------------------------------------------------------------------ AC5

class Pictures:
    def __init__(self, monkeypatch):
        self.queue = []
        monkeypatch.setattr(picture_loop, "_dispatch", self.queue.append)

    def make(self):
        for _ in range(4):
            tick()
            while self.queue:
                picture_loop.make(self.queue.pop(0))


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_ac5_a_kept_confirm_gets_step_2_at_its_first_counted_visit_with_no_room_check(
        monkeypatch, settings, lang):
    at(1, 10)
    token = plan_of(None, lang)
    harm.record(harm.HARM)
    confirm(token, lang)
    kept = pair(token)
    at(3, 10)
    assert resume.press() == resume.ENDED and pair(token) == kept
    asked = requests()
    assert wording.text("plan_title", lang) in _plain(help_plan(token, lang))
    Client().get(f"/planner/{lang}/p/{token}/")
    jobs.sweep()
    assert requests() == asked and row(token).state == Plan.STATE_PRELIMINARY
    ClaudeMonth.objects.update(recorded_kes=Decimal("5000"))        # far over the cap
    html = open_plan(token, lang)
    assert is_step2(token) and wording.text("step2.title", lang) in _plain(html)
    assert requests()[0] == asked[0] + 1
    Pictures(monkeypatch).make()
    assert [s for s, _ in states(token)] == [Picture.MADE] * 3


def test_ac5_a_kept_confirm_that_fails_at_a_visit_is_tried_again_at_the_next(monkeypatch):
    at(1, 10)
    token = plan_of()
    harm.record(harm.HARM)
    confirm(token)
    assert resume.press() == resume.ENDED
    standin.behave("error")
    html = open_plan(token)
    assert says(html, "message_busy") and row(token).state == Plan.STATE_PRELIMINARY
    assert shown_plan(help_plan(token)) and releases(token) == [None, None]
    standin.behave("good")
    assert wording.text("step2.title", "en") in _plain(open_plan(token)) and is_step2(token)


def test_ac5_a_confirm_let_through_before_the_pause_and_pressed_again_in_it_does_not_run_itself():
    at(1, 10)
    token = plan_of()
    standin.behave("error")
    assert says(confirm(token), "message_busy")         # let through, kept, no step 2
    standin.behave("good")
    harm.record(harm.HARM)
    assert says(confirm(token), "message_pause_confirm")
    assert ResultMark.KEPT_IN_PAUSE not in marks(token)
    assert resume.press() == resume.ENDED
    asked = requests()
    assert shown_plan(open_plan(token)) and requests() == asked
    assert row(token).state == Plan.STATE_PRELIMINARY
    assert wording.text("step2.title", "en") in _plain(confirm(token)) and is_step2(token)


def test_ac5_a_resumed_held_step_2_under_a_later_pause_gets_the_notice_only(monkeypatch, versions):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = held_step2(monkeypatch, plan_of(), l1)
    assert resume.press() == resume.ENDED
    at(2, 10)
    harm.record(harm.HARM)
    findings.record([l1])
    asked = requests()
    notice = wording.text("figure_corrected_notice", "en")
    for html in (help_plan(token), open_plan(token)):
        assert wording.text("step2.title", "en") in _plain(html) and notice in _plain(html)
    assert is_step2(token) and requests() == asked


def test_ac5_new_plans_start_and_a_withdrawn_confirm_makes_no_step_2(monkeypatch, versions):
    held, withdrawn = held_and_withdrawn(monkeypatch, versions)
    assert says(submit()[1], "message_pause")
    assert resume.press() == resume.ENDED
    asked = requests()
    html = open_plan(withdrawn)                         # TASK-066: the visit remakes step 1
    assert not says(html, "figure_corrected_notice") and "/confirm/" in html
    open_plan(withdrawn)                                # and no later visit makes a step 2 by itself
    assert requests()[0] == asked[0] + 1 and row(withdrawn).state == Plan.STATE_PRELIMINARY
    assert states(withdrawn) == []
    asked = requests()
    assert shown_plan(submit()[1]) and requests()[0] == asked[0] + 1


def test_ac5_a_held_step_2_is_counted_in_the_month_it_was_produced(monkeypatch):
    at(30, 10)
    token = held_step2(monkeypatch, plan_of())
    clock.set(clock.eat(2027, 10, 2, 9))
    assert resume.press() == resume.ENDED and is_step2(token) is False
    assert wording.text("step2.title", "en") in _plain(open_plan(token))
    open_plan(token)
    assert list(Step2Count.objects.values_list("day", "count")) == [(dt.date(2027, 9, 30), 1)]


@pytest.mark.parametrize("h_confirms", [True, False], ids=["H-confirms", "variant-H-does-not"])
def test_ac5_the_held_result_fixture_from_the_resume_to_28_september(monkeypatch, settings, h_confirms):
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    # KES 8 a picture: 10,000 image input tokens at USD 8 for 1M, at KES 100
    picture_standin.configure(usage={"input_tokens": 10000, "output_tokens": 0})
    queue = Pictures(monkeypatch)
    ClaudeMonth.objects.create(month=dt.date(2027, 9, 1), recorded_kes=67)
    PictureMonth.objects.create(month=dt.date(2027, 9, 1), budget_kes=300, recorded_kes=180)
    seen = []

    def stated(label, *expected):
        got = figures()
        assert got == tuple(Decimal(n) for n in expected), label
        assert got[0] + open_kes() <= 100 and got[3] + got[4] <= 300
        seen.append(f"| {label} | " + " | ".join(format(n.normalize(), "f") for n in got) + " |")

    def step2(token, press):
        standin.usage("0.05")
        html = press(token)
        standin.usage("0.03")
        assert is_step2(token) and wording.text("step2.title", "en") in _plain(html)
        queue.make()
        assert [s for s, _ in states(token)] == [Picture.MADE] * 3

    at(1, 10)
    m, _ = submit()
    at(8, 11)
    jobs.sweep()
    at(8, 12)
    k, _ = submit()
    at(8, 12, 5)
    l, _ = submit()
    at(9, 9, 59)
    with monkeypatch.context() as patch:
        report_during_request(patch, when=clock.eat(2027, 9, 9, 10, 0))
        h, _ = submit()
    at(10, 10)
    assert says(confirm(m), "message_late")
    at(11, 10)
    confirm(k)
    at(15, 13, 5)
    jobs.sweep()
    at(17, 10)
    assert says(confirm(l), "message_pause_confirm")
    stated("17 Sep, L presses: late checks pass", 79, 18, 3, 180, 90, 30)
    asked = requests()
    at(20, 9)
    assert resume.press() == resume.ENDED and requests() == asked
    until = clock.eat(2027, 9, 27, 9)
    assert releases(h) == [until, until] and shown_plan(help_plan(h))
    step2(k, open_plan)
    step2(l, open_plan)
    stated("20 Sep 09:00, resumed; K and L made", 89, 6, 5, 228, 30, 42)
    assert shown_plan(open_plan(h)) and requests()[0] == asked[0] + 2
    at(21, 10)
    assert says(confirm(m), "message_late")
    stated("21 Sep, M presses: late, not kept", 89, 6, 5, 228, 30, 42)
    if h_confirms:
        at(25, 10)
        step2(h, confirm)
        stated("25 Sep, H confirms", 94, 0, 6, 252, 0, 48)
        at(28, 10)
        jobs.sweep()
        step2(m, confirm)
        stated("28 Sep, M presses: made", 99, 0, 1, 276, 0, 24)
    else:
        at(27, 8, 59)
        jobs.sweep()
        stated("27 Sep 08:59, H not released", 89, 6, 5, 228, 30, 42)
        at(27, 10)
        jobs.sweep()
        stated("27 Sep 10:00, H released", 89, 0, 11, 228, 0, 72)
    print("\n".join(seen))


# ------------------------------------------------------------------ AC6

@pytest.mark.parametrize("value", ["start", "finish"])
def test_ac6_resume_and_finish_need_komy_the_second_factor_and_the_form_token(monkeypatch, world, value):
    at(1, 10)
    harm.record(harm.HARM)
    if value == "finish":
        HarmPause.objects.update(state=HarmPause.RESUMING)
    signed = komy_client(Client(), world.komy)
    strict = Client(enforce_csrf_checks=True)
    strict.cookies = signed.cookies
    assert strict.get(PAGE).status_code == 200
    ran = []
    for name in ("press", "finish"):
        monkeypatch.setattr(resume, name, lambda: ran.append(True))
    body = {"resume": value}
    before = list(HarmPause.objects.values())
    for extra in ({}, {"csrfmiddlewaretoken": "wrong"}):
        assert strict.post(PAGE, {**body, **extra}).status_code == 403
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        assert signed_in_client(Client(), party, role).post(PAGE, body).status_code in (302, 403), role
    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.post(PAGE, body)
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"
    assert Client().post(PAGE, body).status_code == 302
    assert not ran and list(HarmPause.objects.values()) == before and not ResumeRun.objects.exists()
