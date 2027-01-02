"""TASK-069 (I-002 SLICE-015): SLICE-014's small leftovers.

AC1 the closed copy skips a held port; AC2 the no-outbound flow with a slowed
stand-in; AC3 the reconcile helper and the address search's keyed forms; AC4
komy's page at an older platform migration; AC5 komy's page and the resume
while a table file cannot be read. Made-up data and documentation-range
addresses only; both stand-ins; no network, no key.
"""
import socket
import subprocess
import sys
import time
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.db import ProgrammingError
from django.test import Client

from apps.core import clock
from apps.core.models import Alert
from apps.planner import backoffice, findings, harm, jobs, resume, standin
from apps.planner.models import (
    ClaudeMonth, HarmFinding, HarmPause, PictureMonth, RemakeCount, ResumeRun,
)
from tests import test_planner_client as client_flow
from tests import test_planner_task059 as closed
from tests import test_planner_task061 as interrupted_runs
from tests import test_planner_task067 as restore
from tests import test_planner_task068 as slice_run
from tests.test_content_backoffice import komy_client
from tests.test_planner_task036 import VALUES, _plain
from tests.test_planner_task063 import at, planner_world
from tests.test_planner_task065 import ENDED, PAGE, plan_of, signed, snapshot, versions

__all__ = ["planner_world", "signed", "versions"]

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

blocked_network = client_flow.blocked_network


@pytest.fixture(autouse=True)
def clean(settings):
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "1000"
    settings.PLANNER_PICTURE_BUDGET_KES = "3000"
    standin.reset()
    for model in (HarmFinding, ResumeRun, RemakeCount):
        model.objects.all().delete()
    yield
    standin.reset()


# ------------------------------------------------------------------ AC1

@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
@pytest.mark.parametrize("how", ["keyboard", "SIGTERM", "SIGHUP", "SIGALRM", "twice"])
def test_ac1_an_interrupted_run_passes_when_the_first_port_choice_is_held(how, monkeypatch, tmp_path, komy):
    with socket.socket() as listener:
        held = closed._copy_port()
        listener.bind(("0.0.0.0", held))
        listener.listen()
        others = [port for port in closed._port_choices() if port != held]
        monkeypatch.setattr(closed, "_port_choices", lambda: [held, *others])
        chosen, choose = [], closed._copy_port

        def noted():
            chosen.append(choose())
            return chosen[-1]

        monkeypatch.setattr(closed, "_copy_port", noted)
        interrupted_runs.test_ac4_an_interrupted_run_leaves_no_process_and_frees_the_port(
            how, monkeypatch, tmp_path, komy)
        assert chosen and held not in chosen
        assert not interrupted_runs.port_is_free(held), "the port check fails while anything listens"
    assert interrupted_runs.port_is_free(chosen[-1])


def _unreadable_range(name):
    raise OSError("made up: no such file")


@pytest.mark.parametrize("read", [
    lambda: "1024\t65535", lambda: "1060\t65535", lambda: "", lambda: _unreadable_range(None)],
    ids=["starts at 1024", "too few below", "empty", "unreadable"])
def test_ac1_ports_are_chosen_whatever_the_system_range_says(read, monkeypatch):
    monkeypatch.setattr(closed, "Path", lambda name: SimpleNamespace(read_text=read))
    ports = closed._port_choices()
    assert len(set(ports)) == 50 and all(1024 <= port < 32768 for port in ports)


# ------------------------------------------------------------------ AC2

@pytest.mark.parametrize("lang", client_flow.LANGS)
@pytest.mark.parametrize("mode", ["good", "silent", "error", "refuse", "bad_text", "key_set"])
def test_ac2_the_flow_passes_with_a_slowed_stand_in(settings, monkeypatch, blocked_network, lang, mode):
    standin.slow(1)                                     # a made-up delay
    began = time.monotonic()
    client_flow.test_ac5_the_full_flow_makes_no_outbound_connection(
        settings, monkeypatch, blocked_network, lang, mode)
    assert standin.delays() == [1.0] and blocked_network == []
    if mode == "silent":
        assert settings.PLANNER_BUDGET_SECONDS == 0.3 and time.monotonic() - began < 10


# ------------------------------------------------------------------ AC3

OVER = "plans stay paused until room returns"


@pytest.mark.parametrize("pot", ["claude", "picture"])
def test_ac3_the_helper_reads_the_over_limit_line_and_fails_on_any_other(pot, settings, monkeypatch):
    at(1, 10)
    plan_of()
    for month in (ClaudeMonth, PictureMonth):           # made up: a pot far over its limit
        month.objects.update(recorded_kes=Decimal("100000"))
    text = restore.run(f"reconcile_{pot}_pot")
    assert OVER in text.lower()
    numbers = restore.reconciled(pot)
    assert len(numbers) == 4
    real = restore.run
    for extra in (f"{text}\nA made-up unexpected line.", text.splitlines()[0] + "\nA made-up unexpected line.",
                  text.replace("no confirmed plan", "one made-up plan")):
        monkeypatch.setattr(restore, "run", lambda name, said=extra: said)
        with pytest.raises((AssertionError, ValueError)):
            restore.reconciled(pot)
    monkeypatch.setattr(restore, "run", real)


def _search(address):
    copy = SimpleNamespace(markers=[], addresses=[address])
    slice_run._nothing_typed_and_no_address_is_kept(copy, {"web log": VALUES["county"]})


def _keyed_by_the_copy(address, folder):
    """The keyed form under the key of TASK-068's closed copy: made by a process
    with that copy's own settings and environment. The key is never printed."""
    copy = slice_run.SliceCopy(folder)
    code = ("import hashlib, hmac, sys; from django.conf import settings; "
            "print(hmac.new(settings.SECRET_KEY.encode(), sys.argv[1].encode(), hashlib.sha256).hexdigest())")
    return subprocess.run([sys.executable, "-c", code, address], cwd=closed.ROOT, env=copy.env,
                          capture_output=True, text=True, check=True, timeout=60).stdout.strip()


@pytest.mark.parametrize("length, named", [(64, "keyed"), (32, "keyed short")])
def test_ac3_the_address_search_finds_a_planted_keyed_form(length, named, tmp_path):
    address = "203.0.113.77"
    _search(address)                                    # nothing planted: 0 matches
    keyed = _keyed_by_the_copy(address, tmp_path)
    Alert.objects.create(kind="made_up_control", message=f"made up {keyed[:length]} end",
                         dedupe_key="made-up-control", at=clock.now())
    with pytest.raises(AssertionError, match=f"'address 0 {named}'"):
        _search(address)


# ------------------------------------------------------------------ AC4

OLDER = "0023_result_mark"


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac4_komys_page_opens_and_pauses_at_the_older_migration(komy):
    browser = komy_client(Client(), komy)
    try:
        call_command("migrate", "planner", OLDER, database="default", verbosity=0, interactive=False)
        response = browser.get(PAGE)
        assert response.status_code == 200
        text = _plain(response.content.decode())
        assert "Findings (East Africa Time)" not in text and "Plan remakes" not in text
        assert browser.post(PAGE, {"report": harm.HARM}).status_code == 302
        assert HarmPause.objects.get().state == HarmPause.OPEN
        response = browser.get(PAGE)                    # the page of a pause, too
        assert response.status_code == 200
        text = _plain(response.content.decode())
        assert "Harm pause: open" in text and "1 harm report" in text
        assert "Findings (East Africa Time)" not in text and "Plan remakes" not in text
    finally:
        call_command("migrate", "planner", database="default", verbosity=0, interactive=False)
    findings.record([])
    RemakeCount.objects.create(day=clock.today_eat(), count=2)
    text = _plain(browser.get(PAGE).content.decode())
    assert "Findings (East Africa Time)" in text and "no table value found wrong" in text
    assert f"Plan remakes in {clock.today_eat():%Y-%m}: 2 requested." in text


def test_ac4_any_other_database_error_is_raised_and_the_transaction_stays_usable():
    with pytest.raises(ProgrammingError):
        findings.rows_if_table(HarmFinding.objects.extra(where=["made_up_column = 1"]))
    assert findings.rows_if_table(HarmFinding.objects.all()) == []


# ------------------------------------------------------------------ AC5

LINE = "Table file that cannot be read: table made_up_broken, version {}."
BROKEN = {
    "short version line": (b"table,version,checked\nmade_up_broken,made-up-B1\n", "made-up-B1"),
    "no header": (b"table,version,checked\nmade_up_broken,made-up-B1,no\n", "made-up-B1"),
    "wrong first line": (b"made up, not a table\n", "not known"),
    "empty": (b"", "not known"),
    "not text": (b"\xff\xfe made up", "not known"),
}


def _break(versions, how="short version line"):
    raw, version = BROKEN[how]
    (versions.directory / "made_up_broken.csv").write_bytes(raw)
    return LINE.format(version)


def _mend(versions):
    (versions.directory / "made_up_broken.csv").unlink()


@pytest.mark.parametrize("how", list(BROKEN))
def test_ac5_the_page_names_the_unreadable_file_and_no_press_ends_the_pause(how, versions, signed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = plan_of(l1)
    line = _break(versions, how)
    assert "cannot be read" not in _plain(signed.get()), "only during a harm pause"
    harm.record(harm.HARM)
    html = signed.get()
    text = _plain(html)
    assert line in text and "A resume is refused now" not in text
    assert "found:made_up_layer_table|made-up-L1|" in html and "found:made_up_broken" not in html
    before = snapshot(token)
    refused = f"Resume refused. {line} Nothing is changed."
    assert refused in signed.press()
    assert snapshot(token) == before and not ResumeRun.objects.exists()

    HarmPause.objects.update(state=HarmPause.RESUMING)  # a resume that stopped halfway
    assert refused in signed.press("finish")
    with pytest.raises(resume.Refused):
        resume.finish()
    jobs.sweep()
    assert HarmPause.objects.get().state == HarmPause.RESUMING

    _mend(versions)
    assert "cannot be read" not in _plain(signed.get())
    assert ENDED in signed.press("finish") and not HarmPause.objects.exists()


def test_ac5_a_finding_is_recorded_and_its_refusal_shown_as_built(versions, signed):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    plan_of(l1)
    harm.record(harm.HARM)
    line = _break(versions)
    box = f"found:{l1[0]}|{l1[1]}|{backoffice._grouped(l1[2])}"
    assert signed.browser().post(PAGE, {"finding": "yes", box: "on"}).status_code == 302
    assert HarmFinding.objects.count() == 1
    text = _plain(signed.get())
    assert line in text and "A resume is refused now" in text
    assert "Found wrong and still loaded with no newer approved version" in text
    assert "Resume refused." in signed.press() and HarmPause.objects.get().state == HarmPause.OPEN
    _mend(versions)
    assert "Found wrong and still loaded" in signed.press(), "the refusal as built"


def test_ac5_a_file_that_breaks_while_the_resume_runs_leaves_it_resuming(versions, monkeypatch):
    at(1, 10)
    harm.record(harm.HARM)
    seen = resume._seen

    def then_broken():
        _break(versions)
        return seen()

    monkeypatch.setattr(resume, "_seen", then_broken)
    assert resume.press() == resume.UNFINISHED
    assert HarmPause.objects.get().state == HarmPause.RESUMING


@pytest.mark.parametrize("button", ["press", "finish"])
def test_ac5_a_file_that_breaks_between_the_two_reads_is_refused(button, versions, monkeypatch):
    at(1, 10)
    harm.record(harm.HARM)
    if button == "finish":
        HarmPause.objects.update(state=HarmPause.RESUMING)
    state = HarmPause.objects.get().state
    read, looks = findings.readable_files, []

    def then_broken():
        found = read()
        if not looks:
            _break(versions)
        looks.append(found)
        return found

    monkeypatch.setattr(findings, "readable_files", then_broken)
    with pytest.raises(resume.Refused) as refused:
        getattr(resume, button)()
    assert refused.value.reasons == [(resume.UNREADABLE, "made_up_broken", "made-up-B1", None)]
    assert HarmPause.objects.get().state == state and not ResumeRun.objects.exists()
