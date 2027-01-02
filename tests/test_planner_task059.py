"""TASK-059 (I-002 SLICE-013, FR-018, FR-012, VER-030, VER-207, VER-021): the
whole slice on a closed copy laid out like the hosted one.

The copy: the compose file's gunicorn web command (its two web processes) and
the worker, as real separate processes against one platform database and the
planner database of this run. The test moves their clock and chooses the AI
stand-in's answers through `tests/planner_closed_copy.py`. A submit is steered
to one web process by pausing the other for that moment, so the run knows which
process served what.

One made-up day with its midnight: AC1 both daily limits, a restart of one web
process and komy's page; AC2 the three alerts; AC3 the two money pots at every
step. Made-up data and documentation-range addresses only; no network, no key,
no container. Every moment is fixed, so the result does not depend on the real
date. The run prints one line per step (run with -s); no line holds an address.
"""
import contextlib
import datetime as dt
import http.client
import itertools
import os
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from decimal import ROUND_UP, Decimal
from pathlib import Path

import pytest
from django.db import connections, transaction
from django.test import Client

from apps.core import clock, jobs as core_jobs, policy
from apps.core.models import Alert, JobRun
from apps.planner import claude_alerts, claude_money, limits, picture_money, picture_standin, plans, wording
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeCost, ClaudeEntry, ClaudeMonth, DailyLimitCount, InvalidInputCount,
    OutcomeCount, PictureEntry, PictureHold, PictureMonth, Plan, Step2Count,
)
from tests import planner_closed_copy
from tests.planner_closed_copy import BUDGETS, CONTROL, SERVED_BY
from tests.test_content_backoffice import komy_client
from tests.test_planner_concurrency import ROOT, Holders, _compose_command, _free_port
from tests.test_planner_task036 import VALUES, _plain, _wipe, plan_rows

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)

BEFORE, DAY, AFTER = dt.date(2027, 1, 11), dt.date(2027, 1, 12), dt.date(2027, 1, 13)
MONTH = dt.date(2027, 1, 1)
RATE = Decimal("100")  # the made-up rate of tests/conftest.py
FRONT_DOOR = "127.0.0.1"
# One form of each lasting kind: (status, type, code, retry_after).
LASTING = [
    (400, "invalid_request_error", None, False),
    (429, "rate_limit_error", "enforced_spend_limit_reached", False),
    (402, "billing_error", None, False),
    (401, "authentication_error", None, False),
    (403, "permission_error", None, False),
    (400, "invalid_request_error", "organization_on_hold", False),
    (404, "not_found_error", None, False),
]
SHORT = ["no answer", (529, "overloaded_error", None, False), (500, "api_error", None, False),
         (429, "rate_limit_error", None, True)]
SHARE_KINDS = (claude_alerts.KIND_WITHHELD, claude_alerts.KIND_NOT_MADE)
# Made-up documentation-range addresses by label.
ADDRESSES = {"A": "192.0.2.10", "B": "198.51.100.10", "C": "203.0.113.10", "E": "192.0.2.200"}


def _port_choices():
    """Ports below the range the system gives to outgoing connections, so no
    such connection takes the copy's port while it runs or once it stops."""
    try:
        low = int(Path("/proc/sys/net/ipv4/ip_local_port_range").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        low = 32768                                 # the usual start
    if low < 1024 + 50:                             # too few ports below it to choose from
        low = 32768
    return random.sample(range(max(1024, low - 10000), low), 50)


def _copy_port():
    """The first choice nothing listens on, on any local address."""
    for port in _port_choices():
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("0.0.0.0", port))
            except OSError:
                continue
        return port
    raise AssertionError("no free port for the closed copy")


class Copy:
    """The closed copy: its control file, the web command and the worker."""

    def __init__(self, folder):
        self.control = folder / "control.json"
        self.web_log = folder / "web.log"
        self.worker_log = folder / "worker.log"
        self.port = _copy_port()
        self.env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "tests.planner_closed_copy_settings",
            CONTROL: str(self.control),
            "NAKURU_DB_NAME": connections["default"].settings_dict["NAME"],
            "NAKURU_DB_PLANNER_NAME": connections["planner"].settings_dict["NAME"],
            "NAKURU_PLANNER_PUBLIC": "on",
            "NAKURU_PLANNER_FRONT_DOOR": FRONT_DOOR,
            "GUNICORN_CMD_ARGS": "--threads 8 --timeout 120",
        }
        # the front door is the run's own, whatever the caller's environment holds
        for name in ("NAKURU_PLANNER_STANDIN_DELAY", "NAKURU_PLANNER_STANDIN_MODE", "PLANNER_FRONT_DOOR"):
            self.env.pop(name, None)
        self.answer = "good"
        self.started = []

    # ------------------------------------------------ clock and stand-in

    def write(self):
        planner_closed_copy.write_control(self.control, clock.now(), self.answer)

    def answers(self, answer):
        self.answer = answer
        self.write()

    def at(self, day, hour, minute=0, second=0):
        """Move the clock of the copy (and of this process), then wait until
        the worker's hourly planner job of that hour has run."""
        clock.set(clock.eat(day.year, day.month, day.day, hour, minute, second))
        self.write()
        slot = core_jobs._slot(clock.now(), core_jobs.HOUR, 0)
        _until(lambda: JobRun.objects.filter(
            job="planner_sweep", scheduled_for=slot, finished_at__isnull=False).exists(),
            "the worker's hourly planner job")
        assert JobRun.objects.get(job="planner_sweep", scheduled_for=slot).ok

    # ------------------------------------------------ processes

    def _spawn(self, command, log):
        with log.open("ab") as out:
            process = subprocess.Popen(command, cwd=ROOT, env=self.env, stdout=out, stderr=out)
        self.started.append(process)
        return process

    def __enter__(self):
        # a timeout's or a closed terminal's signal unwinds like Ctrl-C, so the
        # copy is stopped on the way out
        self.handlers = {number: signal.signal(number, _interrupted) for number in INTERRUPTS}
        try:
            self._start()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _start(self):
        self.write()
        command = _compose_command(self.port)  # the compose file's command, two web processes
        assert command[command.index("--workers") + 1] == "2"
        self.web = self._spawn(command, self.web_log)
        self.worker = self._spawn([sys.executable, "manage.py", "worker", "--sleep", "1"], self.worker_log)
        _until(self._answering, "the web processes")
        _until(lambda: len(self.web_processes()) == 2, "two web processes")
        self.p1, self.p2 = self.web_processes()

    def __exit__(self, *exc):
        # the web command's own processes, noted before it goes; a paused one is resumed
        children = []
        with contextlib.suppress(AttributeError, OSError):
            children = self.web_processes()
        for pid in children:
            _signal(pid, signal.SIGCONT)
        ended = False
        try:
            for process in self.started:
                process.terminate()
            for process in self.started:
                process.wait(timeout=30)
            ended = True
        except subprocess.TimeoutExpired:
            pass
        finally:  # also after a second interrupt: nothing is left behind
            if not ended:
                for pid in children:
                    _signal(pid, signal.SIGKILL)
                for process in self.started:
                    process.kill()
                    process.wait(timeout=30)
            for number, handler in self.handlers.items():
                signal.signal(number, handler)

    def _answering(self):
        try:
            return self.request("GET", "/planner/en/")[0] == 200
        except OSError:
            return False

    def web_processes(self):
        children = Path(f"/proc/{self.web.pid}/task/{self.web.pid}/children").read_text()
        return sorted(int(pid) for pid in children.split())

    @contextlib.contextmanager
    def only(self, process):
        """Pause the other web process, so this one takes the next request."""
        others = [pid for pid in self.web_processes() if pid != process]
        assert len(others) == 1
        os.kill(others[0], signal.SIGSTOP)
        try:
            _until(lambda: _paused(others[0]), "the other web process to pause")
            yield
        finally:
            os.kill(others[0], signal.SIGCONT)

    def restart(self, process):
        """Stop one web process; gunicorn starts a new one in its place."""
        before = set(self.web_processes())
        os.kill(process, signal.SIGTERM)
        _until(lambda: len(self.web_processes()) == 2 and process not in self.web_processes(),
               "the new web process")
        new, = set(self.web_processes()) - before
        with self.only(new):
            assert self.request("GET", "/planner/en/")[2] == new
        return new

    # ------------------------------------------------ requests

    def request(self, method, path, data=None, address=None):
        """(status, page, the web process that served it)."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=130)
        try:
            headers = {"Host": "localhost", "Connection": "close"}
            body = None
            if data is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
                body = urllib.parse.urlencode(data)
            if address is not None:
                headers["X-Forwarded-For"] = address  # as the front door writes it
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read().decode(), int(response.getheader(SERVED_BY, "0"))
        finally:
            connection.close()

    def token(self):
        page = self.request("GET", "/planner/en/")[1]
        return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)

    def post(self, path, token, address, process, values=None):
        with self.only(process):
            status, page, served = self.request(
                "POST", f"/planner/en/{path}/", {**(values or {}), "form_token": token}, address)
        assert (status, served) == (200, process)
        return page


# signals that would otherwise end the test process with the copy still running
INTERRUPTS = (signal.SIGTERM, signal.SIGHUP, signal.SIGALRM)


def _interrupted(number, frame):
    raise KeyboardInterrupt(f"signal {number}")


def _signal(pid, number):
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, number)


def _until(true, what, seconds=60):
    deadline = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < deadline, f"waited too long for {what}"
        time.sleep(0.05)


def _paused(process):
    return Path(f"/proc/{process}/stat").read_text().rsplit(")", 1)[1].split()[0] == "T"


def outcome(page):
    text = _plain(page)
    found = [name for name, words in (
        ("shown", wording.text("plan_title", "en")), ("daily limit", wording.text("message_day_limit", "en")),
        ("busy", wording.text("message_busy", "en")), ("paused", wording.text("message_pause", "en")),
    ) if words in text]
    assert len(found) == 1, (found, text[:300])
    return found[0]


def money_rows():
    """Every row and amount of both pots."""
    return tuple(list(model.objects.order_by("pk").values()) for model in
                 (ClaudeEntry, ClaudeCost, ClaudeMonth, PictureEntry, PictureHold, PictureMonth))


class Day:
    """The run's own book: what the counts and both pots must hold."""

    def __init__(self, copy):
        self.copy = copy
        self.shown = {}                 # address label: shown starts on DAY
        self.served = {}                # web process: submits it served on DAY
        self.address_turned = 0
        self.overall_turned = 0
        self.claude = Decimal(0)        # KES recorded
        self.aside = Decimal(0)         # KES open in Claude set-asides
        self.pictures = Decimal(0)      # KES open in picture set-asides
        self.pictured = Decimal(0)      # KES recorded for pictures
        self.tokens = {}                # address label: tokens of its shown plans
        self.numbers = itertools.count(20)

    def name(self, process):
        return {self.copy.p1: "P1", self.copy.p2: "P2"}.get(process, "P1 restarted")

    def count(self, day=DAY):
        row = DailyLimitCount.objects.filter(day=day).first()
        return 0 if row is None else row.starts

    def kes(self):
        recorded = sum((m.recorded_kes for m in ClaudeMonth.objects.all()), Decimal(0))
        rows = ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN)
        holds = [row for row in rows if row.kind == ClaudeEntry.HOLD]
        asides = sum((row.usd for row in rows if row.kind == ClaudeEntry.SET_ASIDE), Decimal(0)) * RATE
        open_pictures = sum((row.kes for row in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))
        pictured = sum((row.recorded_kes for row in PictureMonth.objects.all()), Decimal(0))
        return recorded, asides, open_pictures, pictured, len(holds)

    def check(self, what, day=DAY):
        """AC3, at this step: both pots hold exactly the starts let through."""
        recorded, asides, open_pictures, pictured, holds = self.kes()
        assert (recorded, asides, open_pictures, pictured, holds) == (
            self.claude, self.aside, self.pictures, self.pictured, 0), what
        shown = " ".join(f"{label}={number}" for label, number in sorted(self.shown.items())
                         if label in ("A", "B", "C"))
        print(f"{clock.now():%d %H:%M} | {what} | count {self.count(day)} | {shown or '-'} | "
              f"turned away: address {self.address_turned}, overall {self.overall_turned} | "
              f"Claude recorded {recorded.normalize():f}, set aside {asides.normalize():f} | "
              f"pictures set aside {open_pictures.normalize():f}, recorded {pictured.normalize():f}")

    def submit(self, label, process, answer="good", address=None):
        address = address or ADDRESSES.get(label) or f"203.0.113.{next(self.numbers)}"
        self.copy.answers(answer)
        token = self.copy.token()
        page = self.copy.post("submit", token, address, process, VALUES)
        self.served.setdefault(self.name(process), 0)
        self.served[self.name(process)] += 1
        return token, page

    def start(self, label, process, answer="good", day=DAY):
        """A start that is let through to the AI, ending as `answer` says."""
        token, page = self.submit(label, process, answer)
        if answer == "good":
            assert outcome(page) == "shown", (label, answer)
            if day == DAY:
                self.shown[label] = self.shown.get(label, 0) + 1
            self.tokens.setdefault(label, []).append(token)
            self.claude += 1                                    # the stand-in's USD 0.01
            self.aside += claude_money.step2_most_usd() * RATE
            self.pictures += picture_money.LIMIT_KES
            said = "shown"
        else:
            assert outcome(page) == "busy", (label, answer)
            # a reply that is withheld has its cost; no reply: the most it can cost
            self.claude += 1 if answer == "withheld" else claude_money.step1_most_usd() * RATE
            said = answer if isinstance(answer, str) else f"HTTP {answer[0]} {answer[1]}"
        self.check(f"{label} on {self.name(process)}: {said}", day)
        return token

    def turned_away(self, label, process, reason, address=None):
        """A submit turned away by a daily limit: no request reaches the AI's
        count and no row or amount of either pot changes."""
        before, rows, count = money_rows(), plan_rows(), self.count()
        _, page = self.submit(label, process, address=address)
        assert outcome(page) == "daily limit", (label, reason)
        assert money_rows() == before and plan_rows() == rows and self.count() == count
        if reason == "address":
            self.address_turned += 1
        else:
            self.overall_turned += 1
        assert sum(AddressTurnAwayCount.objects.values_list("turned_away", flat=True)) == self.address_turned
        row = DailyLimitCount.objects.get(day=DAY)
        assert row.turned_away == self.overall_turned
        self.check(f"{label} on {self.name(process)}: turned away ({reason} limit)")

    def confirm(self, label, token, process):
        """Confirm a plan: step 2 is written and the worker makes its pictures."""
        self.copy.answers("good")
        requested = OutcomeCount.objects.get(day=DAY).requested
        page = self.copy.post("confirm", token, ADDRESSES[label], process)
        assert wording.text("message_day_limit", "en") not in _plain(page)
        assert wording.text("message_busy", "en") not in _plain(page)
        with policy.system_scope("planner test: reading the row"):
            plan = Plan.objects.get(token_hash=plans.token_hash(token))
        assert plan.state == Plan.STATE_STEP2
        assert OutcomeCount.objects.get(day=DAY).requested == requested + 1
        _until(lambda: not PictureEntry.objects.filter(ref=plan.set_aside_ref, state=PictureEntry.OPEN).exists(),
               "the worker to make the plan's pictures")
        _until(lambda: not PictureHold.objects.filter(state=PictureHold.OPEN).exists(), "the picture holds")
        holds = PictureHold.objects.filter(set_aside_ref=plan.set_aside_ref)
        each = (picture_money.cost_usd(picture_standin.USAGE) * RATE).quantize(
            picture_money.KES_STEP, rounding=ROUND_UP)
        assert [hold.cost_kes for hold in holds] == [each] * 3
        self.claude += 1
        self.aside -= claude_money.step2_most_usd() * RATE
        self.pictures -= picture_money.LIMIT_KES
        self.pictured += 3 * each
        self.check(f"{label} on {self.name(process)}: Confirm let through, step 2 and 3 pictures")
        for path in ("open", "show"):
            page = self.copy.post(path, token, ADDRESSES[label], process)
            assert "<h1>" in page and wording.text("message_day_limit", "en") not in _plain(page)
        self.check(f"{label}: step 2 opened and pictures shown")


def refusal_alerts():
    """The alert (c) records (the clock is fixed, so they have no order)."""
    return list(Alert.objects.filter(kind=claude_alerts.KIND_REFUSAL))


def share_alerts():
    return list(Alert.objects.filter(kind__in=SHARE_KINDS).order_by("kind"))


def _waiting_for_a_lock():
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
        return cursor.fetchone()[0]


def two_at_once_at_59(day, first, second):
    """Two submits, one in each web process, both past the early read at 59 and
    held at the locked money step: exactly one starts."""
    copy = day.copy
    copy.answers("good")
    assert day.count() == 59
    tokens = {process: copy.token() for process in (first, second)}
    addresses = {process: f"203.0.113.{next(day.numbers)}" for process in (first, second)}
    pages, threads = {}, []

    def go(process):
        pages[process] = copy.request(
            "POST", "/planner/en/submit/", {**VALUES, "form_token": tokens[process]}, addresses[process])

    with transaction.atomic(using="default"):
        ClaudeMonth.objects.select_for_update().get(month=MONTH)  # hold the locked step
        for number, process in enumerate((first, second), start=1):
            with copy.only(process):
                threads.append(threading.Thread(target=go, args=(process,)))
                threads[-1].start()
                _until(lambda: _waiting_for_a_lock() == number, "the submit at the locked step")
        assert day.count() == 59
    for thread in threads:
        thread.join(60)
    assert {process: page[2] for process, page in pages.items()} == {first: first, second: second}
    ends = sorted(outcome(page[1]) for page in pages.values())
    assert ends == ["daily limit", "shown"], ends
    for process in (first, second):
        day.served[day.name(process)] += 1
    day.shown["race winner"] = 1
    day.claude += 1
    day.aside += claude_money.step2_most_usd() * RATE
    day.pictures += picture_money.LIMIT_KES
    day.overall_turned += 1
    assert day.count() == 60
    assert DailyLimitCount.objects.get(day=DAY).turned_away == day.overall_turned
    day.check("two at once at 59, one on each web process: 1 shown, 1 turned away (overall limit)")


@pytest.fixture(autouse=True)
def closed_world(settings):
    for name, value in BUDGETS.items():
        setattr(settings, name, value)

    def clean():
        _wipe()
        for model in (OutcomeCount, DailyLimitCount, AddressTurnAwayCount, InvalidInputCount, Step2Count,
                      PictureHold, PictureEntry, PictureMonth, Alert, JobRun):
            model.objects.all().delete()

    clean()
    yield
    clean()


def test_the_scripted_day_on_the_closed_copy(tmp_path, komy):
    clock.set(clock.eat(2027, 1, 11, 9, 0))
    began = time.monotonic()
    with Copy(tmp_path) as copy:
        _run(copy, komy)
    logs = copy.web_log.read_text(errors="replace")  # the worker may log unrelated exceptions
    assert "Traceback" not in logs and "WORKER TIMEOUT" not in logs, logs[-3000:]
    print(f"closed copy run took {time.monotonic() - began:.0f} s")


def _run(copy, komy):
    day = Day(copy)
    p1, p2 = copy.p1, copy.p2

    # ---------------- the day before: an earlier plan, and shares of exactly 1 in 4
    copy.at(BEFORE, 9)
    earlier = day.start("E", p1, day=BEFORE)
    day.start("other", p2, day=BEFORE)
    day.start("other", p1, "withheld", day=BEFORE)
    day.start("other", p2, "no answer", day=BEFORE)
    assert day.count(BEFORE) == 4

    copy.at(DAY, 8)
    before_row = OutcomeCount.objects.get(day=BEFORE)
    assert (before_row.requested, before_row.withheld, before_row.not_made) == (4, 1, 1)
    assert not share_alerts(), "exactly 1 in 4 alerts nothing"
    assert day.count() == 0

    # ---------------- A: both web processes, turned away after 10 shown
    for number in range(10):
        day.start("A", (p1, p2)[number % 2])
    day.turned_away("A", p1, "address")
    day.turned_away("A", p2, "address")

    # ---------------- B: one web process, turned away after 5 shown; a withheld start is not one of the 5
    for answer in ("good", "good", "good", "withheld", "good", "good"):
        day.start("B", p1, answer)
    day.turned_away("B", p1, "address")
    day.start("C", p2)                                          # others start meanwhile
    assert day.count() == 17

    # the other two reasons a submit is turned away; neither counts
    before, count = money_rows(), day.count()
    with Holders(limits.MAX_CALLS):
        _, page = day.submit("other", p2)
    assert outcome(page) == "busy"
    token = copy.token()
    page = copy.post("submit", token, ADDRESSES["C"], p1, {**VALUES, "length": ""})
    assert wording.text("plan_title", "en") not in _plain(page)
    assert money_rows() == before and day.count() == count
    assert OutcomeCount.objects.get(day=DAY).turned_away == 1
    assert InvalidInputCount.objects.get(day=DAY).count == 1
    day.check("four already running, and an answer that does not fit")

    # ---------------- AC2: lasting refusals alert at once, once a form
    for number, form in enumerate(LASTING, start=1):
        seen = {alert.pk for alert in refusal_alerts()}
        day.start("other", (p1, p2)[number % 2], form)
        assert len(refusal_alerts()) == number
        new_alert, = [alert for alert in refusal_alerts() if alert.pk not in seen]  # at once
        status, type_, code, _ = form
        assert new_alert.message == (
            f"Claude gave a lasting refusal: HTTP {status}, type {type_}, code {code or 'none'}, "
            "retry-after absent.")
        assert new_alert.emailed and new_alert.sms_outbox_id
        print(f"alert (c) number {number}: {new_alert.message}")
    day.start("other", p2, LASTING[0])                          # the same form, the other process
    assert len(refusal_alerts()) == len(LASTING)
    for form in SHORT * 2:                                      # short failures alert nothing
        day.start("other", (p1, p2)[day.count() % 2], form)
    assert len(refusal_alerts()) == len(LASTING)
    for number in range(15):
        day.start("other", (p1, p2)[number % 2], "withheld")
    row = OutcomeCount.objects.get(day=DAY)
    assert (row.requested, row.withheld, row.not_made) == (48, 16, 16) and day.count() == 48

    # ---------------- the restart of one web process: the overall count holds
    copy.at(DAY, 13)
    held = day.count()
    new = copy.restart(p1)
    assert new not in (p1, p2) and copy.web_processes() == sorted((new, p2))
    assert day.count() == held == 48
    print(f"web process P1 restarted at count {held}; count after the restart {day.count()}")
    day.check("after the restart")
    number = 0
    while day.count() < 59:
        day.start("other", (new, p2)[number % 2])
        number += 1
    assert not share_alerts()

    # ---------------- AC3: two at once at 59, then the 61st from any address
    two_at_once_at_59(day, new, p2)
    day.turned_away("other", new, "overall", address="192.0.2.61")
    day.turned_away("other", p2, "overall", address="198.51.100.61")
    day.turned_away("A", p2, "overall")                          # the overall limit is read first
    day.turned_away("B", new, "overall")

    # ---------------- earlier plans carry on after both limits
    day.confirm("E", earlier, new)
    day.confirm("A", day.tokens["A"][0], p2)
    day.turned_away("A", p2, "overall")
    assert day.count() == 60

    assert sum(day.shown.values()) == 28 and day.shown["A"] == 10 and day.shown["B"] == 5
    assert set(day.served) == {"P1", "P2", "P1 restarted"}
    row = OutcomeCount.objects.get(day=DAY)
    assert (row.requested, row.withheld, row.not_made, row.turned_away) == (62, 16, 16, 1)
    assert (day.address_turned, day.overall_turned) == (3, 6)
    # the shares are judged over 62; with the 9 daily-limit turn-aways in the
    # total, neither 16 would pass 1 in 4
    assert 16 * 4 > 62 and 16 * 4 <= 62 + 9
    print(f"submits served on the scripted day: {day.served}")

    copy.at(DAY, 23, 59, 59)
    assert not share_alerts(), "no share alert while the day runs"
    day.turned_away("other", new, "overall", address="203.0.113.61")

    # ---------------- 00:00 EAT: both limits start again, and the day is judged
    copy.at(AFTER, 0)
    raised = share_alerts()
    assert sorted((alert.kind, alert.message) for alert in raised) == sorted(
        (kind, f"On 2027-01-12, 16 of 62 requested plans were {words}: more than 1 in 4.")
        for kind, words in zip(SHARE_KINDS, ("withheld", "not made")))
    assert all(alert.dedupe_key == "2027-01-12" and alert.emailed and alert.sms_outbox_id for alert in raised)
    for alert in raised:
        print(f"share alert: {alert.message}")
    assert day.count(AFTER) == 0
    for label, process in (("A", new), ("A", p2), ("B", new)):
        day.start(label, process, day=AFTER)
    assert day.count(AFTER) == 3 and day.count() == 60
    for later in ((AFTER, 1), (AFTER, 23), (dt.date(2027, 1, 14), 0)):
        copy.at(*later)
        assert [alert.pk for alert in share_alerts()] == [alert.pk for alert in raised]
    assert len(refusal_alerts()) == len(LASTING)
    kinds = list(Alert.objects.values_list("kind", flat=True))
    print(f"alerts of the whole run, by kind: {sorted((kind, kinds.count(kind)) for kind in set(kinds))}")
    assert copy.worker.poll() is None and copy.web.poll() is None

    # ---------------- AC1: komy's page equals the run
    assert dict(DailyLimitCount.objects.values_list("day", "starts")) == {BEFORE: 4, DAY: 60, AFTER: 3}
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    flat = page.replace("\n", "")
    # asked for, withheld, not made, four already running, not fitting, table errors, step 2
    for label, cells in (("2027-01-11", (4, 1, 1, 0, 0, 0, 0)), ("2027-01-12", (62, 16, 16, 1, 1, 0, 2)),
                         ("2027-01-13", (3, 0, 0, 0, 0, 0, 0)), ("2027-01", (69, 17, 17, 1, 1, 0, 2))):
        assert f"<td>{label}</td>" + "".join(f"<td>{cell}</td>" for cell in cells) in flat, label
    text = _plain(page)
    for name, number in (("across Kenya", 7), ("for one internet address", 3)):
        assert (f"Turned away by the daily limit {name} (East Africa Time). Each month: 2027-01: {number} "
                f"Each day: 2027-01-12: {number}") in text, name
    assert f"Claude cost recorded this month: KES {claude_money._num(day.claude)}." in text
    assert f"Picture cost recorded: KES {claude_money._num(day.pictured)}." in text
    print("komy's page equals the run: 2027-01-12 asked for 62, withheld 16, not made 16, four already "
          "running 1, not fitting 1, step 2 2; turned away overall 7, one address 3")
