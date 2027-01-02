"""TASK-068 (I-002 SLICE-014, FR-013, FR-014, FR-018, VER-013, VER-207,
VER-220): the harm pause, the money rules and the limits together on a closed
copy laid out like the hosted one, and komy's page against the ledger.

The copy is TASK-059's (the compose file's two web processes and the worker,
real processes, one platform database, both AI stand-ins) with the test-only
part of `tests/planner_task068_copy.py`. One scripted run through two harm
pauses and their resumes: AC1 the locked step across processes; AC2 komy's page
equals the ledger after every step; AC4 no typed marker and no address is kept
anywhere. Made-up data and documentation-range addresses only; no network, no
key. The run prints one counts-only line per step (run with -s).
"""
import datetime as dt
import hashlib
import html
import http.client
import itertools
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import (
    backoffice, claude_money, findings, harm, jobs, picture_money, resume, standin, wording,
)
from apps.planner.models import (
    ClaudeDay, ClaudeEntry, ClaudeMonth, DailyLimitCount, HarmPause, Picture, PictureDay, PictureEntry,
    PictureHold, PictureMonth, Plan, ResultMark,
)
from apps.planner.plans import token_hash
from tests import planner_closed_copy, planner_task068_copy
from tests.planner_closed_copy import BUDGETS
from tests.test_content_backoffice import komy_client
from tests.test_planner_task036 import VALUES, _plain, submit as submit_here
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task059 import Copy, _until
from tests.test_planner_task065 import TABLE, Tables, use
from tests.test_planner_task066 import change_inputs, pictures_of
from tests.test_planner_task067 import dump

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)

PAGE = "/komy/planner/"
MONTH = dt.date(2027, 3, 1)
CAP = Decimal(BUDGETS["PLANNER_CLAUDE_CAP_KES"])
BUDGET = Decimal(BUDGETS["PLANNER_PICTURE_BUDGET_KES"])
RATE = Decimal("100")  # the made-up rate of tests/conftest.py


def day(number):
    return dt.date(2027, 3, number)


class SliceCopy(Copy):
    """TASK-059's closed copy with this task's settings, gates and tables."""

    def __init__(self, folder):
        super().__init__(folder)
        self.tables_folder = folder / "tables"
        self.tables_folder.mkdir()
        self.tables = Tables(self.tables_folder)
        self.env["DJANGO_SETTINGS_MODULE"] = "tests.planner_task068_settings"
        self.env[planner_task068_copy.TABLES] = str(self.tables_folder)
        self.gates = []
        self.addresses = []
        self.tokens = []
        self._numbers = itertools.count(1)

    def write(self):
        draft = Path(f"{self.control}.new")
        draft.write_text(json.dumps(
            {"now": clock.now().isoformat(), "answer": self.answer, "gates": self.gates}), encoding="utf-8")
        os.replace(draft, self.control)

    def hold(self, *names):
        for name in names:
            for old in self.control.parent.glob(f"{self.control.name}.at-{name}.*"):
                old.unlink()
        self.gates = [*self.gates, *names]
        self.write()

    def release(self, *names):
        self.gates = [] if not names else [gate for gate in self.gates if gate not in names]
        self.write()

    def at_gate(self, name, number=1):
        _until(lambda: planner_task068_copy.arrivals(self.control, name) >= number,
               f"{number} request(s) at the gate {name}")

    def asked(self):
        """(text requests, picture requests) of the stand-ins, all processes."""
        path = planner_task068_copy.requests_file(self.control)
        lines = path.read_text(encoding="utf-8").split() if path.exists() else []
        return lines.count("claude"), lines.count("picture")

    def address(self):
        """A made-up documentation-range address, new each time."""
        number = next(self._numbers)
        address = f"203.0.113.{number}" if number < 250 else f"198.51.100.{number - 249}"
        self.addresses.append(address)
        return address

    def new_token(self):
        token = self.token()
        self.tokens.append(token)
        return token

    # ------------------------------------------------ farmer requests

    def send(self, path, token, process, values=None, address=None):
        """One farmer request served by `process`; the page."""
        return self.post(path, token, address or self.address(), process, values)

    def held(self, gate, path, token, process, values=None):
        """The same request, sent in the background and left waiting at
        `gate` inside `process`."""
        before = planner_task068_copy.arrivals(self.control, gate)
        address, box = self.address(), {}

        def go():
            try:
                box["answer"] = self.request(
                    "POST", f"/planner/en/{path}/", {**(values or {}), "form_token": token}, address)
            except Exception as error:  # noqa: BLE001 - raised again by answer()
                box["error"] = error

        thread = threading.Thread(target=go, daemon=True)
        with self.only(process):
            thread.start()
            self.at_gate(gate, before + 1)

        def answer():
            thread.join(100)
            assert not thread.is_alive(), f"the held {path} never answered"
            if "error" in box:
                raise box["error"]
            status, page, served = box["answer"]
            assert (status, served) == (200, process)
            return page

        return answer


class Komy:
    """komy's page over HTTP, served by the copy. The sign-in is made in this
    process (the session is in the platform database the copy reads) and again
    on each new day of the clock."""

    def __init__(self, copy, komy):
        self.copy, self.komy, self.signed_day, self.cookies = copy, komy, None, {}

    def _request(self, method, data=None, process=None):
        if self.signed_day != clock.today_eat():
            client = komy_client(Client(), self.komy)
            self.cookies = {name: cookie.value for name, cookie in client.cookies.items()}
            self.signed_day = clock.today_eat()
        connection = http.client.HTTPConnection("127.0.0.1", self.copy.port, timeout=130)
        try:
            headers = {"Host": "localhost", "Connection": "close",
                       "Cookie": "; ".join(f"{name}={value}" for name, value in self.cookies.items())}
            body = None
            if data is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
                body = urllib.parse.urlencode(data)
            connection.request(method, PAGE, body=body, headers=headers)
            response = connection.getresponse()
            page = response.read().decode()
            for header, value in response.getheaders():
                if header.lower() == "set-cookie":
                    name, _, rest = value.partition("=")
                    self.cookies[name] = rest.split(";")[0].strip('"')
            if process is not None:
                assert int(response.getheader(planner_closed_copy.SERVED_BY)) == process
            return response.status, page
        finally:
            connection.close()

    def page(self):
        status, page = self._request("GET")
        assert status == 200
        return page

    def text(self):
        """The visible text of the page's main part, line breaks kept."""
        page = self.page()
        main = page[page.index("<main"):page.index("</main>")]
        return html.unescape(re.sub(r"<[^>]*>", "\n", main))

    def press(self, process, data):
        """One of komy's actions, served by `process`; the page's answer."""
        with self.copy.only(process):
            token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', self._request("GET", process=process)[1])
            status, _ = self._request("POST", {**data, "csrfmiddlewaretoken": token.group(1)}, process)
            assert status == 302
            return _plain(self._request("GET", process=process)[1])


# ------------------------------------------------------------------ pages

def message(page):
    """Which one thing a farmer's page says."""
    text = _plain(page)
    for name, key in (("day limit", "message_day_limit"), ("paused", "message_pause"),
                      ("Confirm kept", "message_pause_confirm"), ("held", "message_held"),
                      ("too late", "message_late"), ("busy", "message_busy")):
        if wording.text(key, "en") in text:
            return name
    noticed = " (notice)" if wording.text("figure_corrected_notice", "en") in text else ""
    for name, key in (("step 2", "step2.title"), ("step 1", "plan_title")):
        if wording.text(key, "en") in text:
            return name + noticed
    raise AssertionError(f"no known message: {text[:300]}")


def main_text(page):
    return _plain(page[page.index("<main"):]) if "<main" in page else _plain(page)


# ------------------------------------------------------------------ the ledger against the page

def _kes(amount):
    return f"KES {claude_money._num(amount)}"


def _when(moment):
    return f"{moment.astimezone(clock.EAT):%Y-%m-%d %H:%M}"


def _marked(kind):
    return set(ResultMark.objects.filter(kind=kind).values_list("entry_ref", flat=True))


def _group(amounts):
    return len(amounts), sum(amounts, Decimal(0))


def ledger():
    """komy's money figures, read from the ledger rows alone."""
    held, withdrawn = _marked(ResultMark.HELD), _marked(ResultMark.WITHDRAWN)
    claude = [(e, e.usd * RATE) for e in ClaudeEntry.objects.filter(state="open", usd__gt=0)]
    asides = [(e, kes) for e, kes in claude if e.kind == ClaudeEntry.SET_ASIDE]
    pictures = [(e, e.kes) for e in PictureEntry.objects.filter(state="open", kes__gt=0)]
    since = clock.today_eat() - dt.timedelta(days=6)
    claude_days = {d.day for d in ClaudeDay.objects.filter(day__gte=since)
                   if d.paused_by_cost or d.paused_by_set_asides}
    picture_days = set(PictureDay.objects.filter(day__gte=since, paused=True).values_list("day", flat=True))
    claude_month = ClaudeMonth.objects.filter(month=MONTH).first()
    picture_month = PictureMonth.objects.filter(month=MONTH).first()
    days = list(ClaudeDay.objects.filter(day__gte=MONTH))
    picture_outcomes = list(PictureDay.objects.filter(day__gte=MONTH))

    def split(rows):
        return {
            "unconfirmed": sorted((e.release_at, kes) for e, kes in rows if e.release_at is not None),
            "held": [kes for e, kes in rows if e.release_at is None and e.ref in held - withdrawn],
            "withdrawn": [kes for e, kes in rows if e.release_at is None and e.ref in held & withdrawn],
        }

    c, p = split(asides), split(pictures)
    c["kept"] = [kes for e, kes in asides if e.release_at is None and e.ref not in held]
    p["kept"] = [kes for e, kes in pictures if e.release_at is None and e.ref not in held and e.shown_at is None]
    p["missing"] = [kes for e, kes in pictures if e.release_at is None and e.shown_at is not None]
    holds = sum((h.kes for h in PictureHold.objects.filter(state="open")), Decimal(0))
    return {
        "claude": c, "pictures": p,
        "holds": [kes for e, kes in claude if e.kind == ClaudeEntry.HOLD],
        "claude_recorded": Decimal(0) if claude_month is None else claude_month.recorded_kes,
        "claude_open": sum((kes for _, kes in claude), Decimal(0)),
        "picture_recorded": Decimal(0) if picture_month is None else picture_month.recorded_kes,
        "picture_open": sum((kes for _, kes in pictures), Decimal(0)),
        "picture_holds": holds,
        "claude_days": len(claude_days), "days": len(claude_days | picture_days),
        "late": (sum(d.late_passed for d in days), sum(d.late_turned_away for d in days)),
        "late_pictures": (sum(d.late_pictures for d in picture_outcomes),
                          sum(d.late_no_room for d in picture_outcomes)),
    }


def compare(text, book):
    """Every pot figure of komy's page equals the ledger's; returns the names of
    the kinds that are not zero."""
    flat = re.sub(r"\s+", " ", text)
    claude, pictures = book["claude"], book["pictures"]

    def line(words):
        assert words in flat, (words, flat)

    def timed(rows, template):
        for at, kes in rows:
            line(template.format(_kes(kes), _when(at)))

    def optional(label, amounts):
        if amounts:
            number, total = _group(amounts)
            line(f"{label}: {number}, {_kes(total)}.")
        else:
            assert label not in flat, label

    line(f"Claude cost recorded this month: {_kes(book['claude_recorded'])}.")
    line(f"Open holds and set-asides at the rate now: {_kes(book['claude_open'])}.")
    number, total = _group(book["holds"])
    line(f"Held for requests in progress: {number}, {_kes(total)}.")
    number, total = _group([kes for _, kes in claude["unconfirmed"]])
    line(f"Not yet confirmed (released at their release time): {number}, {_kes(total)}.")
    timed(claude["unconfirmed"], "{}, releases {}")
    assert len(re.findall(r", releases \d{4}", flat)) == number
    number, total = _group(claude["kept"])
    line(f"Kept (a Confirm was let through): {number}, {_kes(total)}.")
    optional("Held until resume (Confirm withdrawn by a finding)", claude["withdrawn"])
    optional("Held until resume (a result kept back by a harm pause)", claude["held"])
    line("Next release: " + (_when(claude["unconfirmed"][0][0]) if claude["unconfirmed"] else "nothing waiting") + ".")
    line(f"Late confirmations this month: {book['late'][0]} passed, {book['late'][1]} turned away.")
    line(f"Days in the last 7 on which a check found new plans paused: {book['claude_days']} (")
    warning = f"Warning: new plans were paused on {book['claude_days']} of the last 7 days."
    assert (warning in flat) == (book["claude_days"] >= 3) == ("Warning: new plans were paused" in flat)

    line(f"Picture cost recorded: {_kes(book['picture_recorded'])}. "
         f"Picture set-asides open: {_kes(book['picture_open'])}. Free picture room: "
         f"{_kes(BUDGET - book['picture_recorded'] - book['picture_open'] - book['picture_holds'])}.")
    number, total = _group([kes for _, kes in pictures["unconfirmed"]])
    line(f"Picture set-asides awaiting a Confirm: {number}, {_kes(total)}.")
    timed(pictures["unconfirmed"], "{}, release time {}")
    assert len(re.findall(r", release time \d{4}", flat)) == number
    for label, kind in (("Picture set-asides confirmed, step 2 not yet shown", "kept"),
                        ("Picture set-asides of confirmed plans with pictures missing", "missing")):
        number, total = _group(pictures[kind])
        line(f"{label}: {number}, {_kes(total)}.")
    optional("Picture set-asides of withdrawn Confirms, held until resume", pictures["withdrawn"])
    optional("Picture set-asides held until resume", pictures["held"])
    line("Picture pot next release time: "
         + (_when(pictures["unconfirmed"][0][0]) if pictures["unconfirmed"] else "none waiting") + ".")
    line(f"Late picture confirmations this month: {book['late_pictures'][0]} given pictures, "
         f"{book['late_pictures'][1]} with no room, {book['late'][1]} turned away for Claude.")
    line(f"Days in the last 7 on which either pot paused new plans: {book['days']}.")
    warning = f"Picture pot warning: either pot paused new plans on {book['days']} of the last 7 days."
    assert (warning in flat) == (book["days"] >= 3) == ("Picture pot warning: either pot paused" in flat)
    found = {f"claude {kind}" for kind, rows in claude.items() if rows}
    found |= {f"pictures {kind}" for kind, rows in pictures.items() if rows}
    found |= {name for name, number in (
        ("late passed", book["late"][0]), ("late turned away", book["late"][1]),
        ("late given pictures", book["late_pictures"][0]),
        ("late no picture room", book["late_pictures"][1])) if number}
    return found


class Run:
    """The run's book: after every step komy's page is compared with the ledger,
    both pots are inside their limits, and one counts-only line is printed."""

    def __init__(self, copy, komy):
        self.copy, self.komy = copy, komy
        self.seen = set()
        self.steps = 0
        # late confirmations expected: ((passed, turned away), (given pictures, no room))
        self.late = (0, 0), (0, 0)

    def quiet(self):
        _until(lambda: not PictureHold.objects.filter(state="open").exists(), "the picture holds", 60)
        with policy.system_scope("planner test: pictures still to be made"):
            _until(lambda: not Picture.objects.filter(state__in=(Picture.WANTED, Picture.RUNNING)).exists(),
                   "the pictures to end", 60)

    def step(self, what, said="-"):
        self.quiet()
        book = ledger()
        # only a press on a released plan is late-checked: none that stays kept
        assert (book["late"], book["late_pictures"]) == self.late, what
        assert book["claude_recorded"] + book["claude_open"] <= CAP, what
        assert book["picture_recorded"] + book["picture_open"] + book["picture_holds"] <= BUDGET, what
        page = self.komy.page()
        for token in self.copy.tokens:
            assert token not in page and token_hash(token) not in page, what
        assert not re.search(r"[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-", _plain(page)), what
        assert not re.search(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", _plain(page)), what
        found = compare(self.komy.text(), book)
        new, self.seen = sorted(found - self.seen), self.seen | found
        self.steps += 1
        today = DailyLimitCount.objects.filter(day=clock.today_eat()).first()
        texts, pictures = self.copy.asked()
        number = lambda rows: sum(len(v) for v in rows.values())  # noqa: E731
        print(f"STEP | {self.steps} | {clock.now().astimezone(clock.EAT):%m-%d %H:%M} | {what} | {said} | "
              f"count {0 if today is None else today.starts} | requests {texts} text, {pictures} picture | "
              f"Claude {book['claude_recorded'].normalize():f} + {book['claude_open'].normalize():f} of {CAP} | "
              f"pictures {book['picture_recorded'].normalize():f} + "
              f"{(book['picture_open'] + book['picture_holds']).normalize():f} of {BUDGET} | "
              f"open set-asides {number(book['claude'])} Claude, {number(book['pictures'])} picture | "
              f"pause days {book['days']} | late {book['late']} {book['late_pictures']} | "
              f"page equals ledger | first non-zero: {', '.join(new) or '-'}")
        return book


def money_rows():
    """Every column of every money row, by model and reference, so that a row
    changed in place differs too, not only a row added or removed."""
    return {model: {values["ref"]: values for values in model.objects.values()}
            for model in (ClaudeEntry, PictureEntry, PictureHold)}


def confirms_kept(rows, *tokens):
    """`rows` with the one change a Confirm kept in a pause makes: its plan's
    two set-asides have no release time."""
    kept = {row(token).set_aside_ref for token in tokens}
    return {model: {ref: {**values, "release_at": None} if ref in kept else values
                    for ref, values in of_model.items()}
            for model, of_model in rows.items()}


def pair(token):
    ref = row(token).set_aside_ref
    claude, picture = ClaudeEntry.objects.get(ref=ref), PictureEntry.objects.get(ref=ref)
    return ((claude.state, claude.usd * RATE, claude.release_at), (picture.state, picture.kes, picture.release_at))


def plans_with(token):
    with policy.system_scope("planner test: the rows of one token"):
        return Plan.objects.filter(token_hash=token_hash(token)).count()


@contextmanager
def raised(model, value):
    """Made-up: the month's recorded cost is `value` inside the block; what is
    recorded meanwhile stays on top of the earlier figure."""
    model.objects.get_or_create(month=MONTH, **({"defaults": {"budget_kes": BUDGET}} if model is PictureMonth else {}))
    before = model.objects.get(month=MONTH).recorded_kes
    model.objects.filter(month=MONTH).update(recorded_kes=value)
    try:
        yield
    finally:
        added = model.objects.get(month=MONTH).recorded_kes - value
        model.objects.filter(month=MONTH).update(recorded_kes=before + added)


# ------------------------------------------------------------------ the run

def test_the_harm_pause_money_and_limits_on_the_closed_copy(tmp_path, komy, settings):
    for name, value in BUDGETS.items():
        setattr(settings, name, value)
    clock.set(clock.eat(2027, 3, 1, 9, 0))
    began = time.monotonic()
    with SliceCopy(tmp_path) as copy:
        try:
            _run(copy, Komy(copy, komy))
        finally:
            copy.release()
        assert copy.worker.poll() is None and copy.web.poll() is None
    logs = {"web log": copy.web_log.read_text(errors="replace"),
            "worker log": copy.worker_log.read_text(errors="replace")}
    assert "Traceback" not in logs["web log"] and "WORKER TIMEOUT" not in logs["web log"], logs["web log"][-3000:]
    _nothing_typed_and_no_address_is_kept(copy, logs)
    print(f"closed copy run took {time.monotonic() - began:.0f} s")


def _run(copy, komy):
    run = Run(copy, komy)
    p1, p2 = copy.p1, copy.p2
    step2_kes = claude_money.step2_most_usd() * RATE
    limit_kes = picture_money.limit_kes()

    def submit(process, values=VALUES):
        token = copy.new_token()
        page = copy.send("submit", token, process, values)
        return token, page

    def start(process):
        token, page = submit(process)
        assert message(page) == "step 1", message(page)
        return token

    # ---------------- made-up markers typed as a farmer's answers
    copy.at(day(1), 9)
    copy.markers = ["MADEUPANSWER" + secrets.token_hex(8) for _ in range(6)]
    for number, (name, marker) in enumerate(zip(("length", "width", "budget", "county", "layers"), copy.markers)):
        _, page = submit((p1, p2)[number % 2], {**VALUES, name: marker})
        assert wording.text("plan_title", "en") not in _plain(page)
    token, page = submit(p1, {**VALUES, "notes": copy.markers[5]})       # a field the form does not have
    assert message(page) == "step 1"
    run.step("markers typed as answers; one plan", "5 refused, 1 step 1")

    # ---------------- AC2: pause days 2 then 3; one state, one message
    full = []
    for number, process in ((1, p1), (2, p2), (3, p1)):
        copy.at(day(number), 10)
        with raised(ClaudeMonth, CAP - 1):
            _, page = submit(process)
        assert message(page) == "paused"
        full.append(main_text(page))
        book = run.step(f"pot made full for one submit, day {number}", "paused")
        assert (book["days"], book["claude_days"]) == (number, number)
    assert len(set(full)) == 1

    # ---------------- AC1 (1) and (6): two at once at 59
    copy.at(day(4), 10)
    DailyLimitCount.objects.update_or_create(day=day(4), defaults={"starts": 59})
    copy.hold("admit")
    waiting = [copy.held("admit", "submit", copy.new_token(), process, VALUES) for process in (p1, p2)]
    copy.release()
    pages = [answer() for answer in waiting]
    assert sorted(message(page) for page in pages) == ["day limit", "step 1"]
    assert DailyLimitCount.objects.get(day=day(4)).starts == 60
    locked, = [main_text(page) for page in pages if message(page) == "day limit"]
    _, page = submit(p2)                                                 # the fast check
    assert message(page) == "day limit" and main_text(page) == locked
    run.step("two submits at a count of 59, one in each web process, then a third",
             "1 step 1, 2 day limit (locked step and fast check the same)")

    # ---------------- the plans of the first pause
    copy.at(day(5), 9)
    w, v, m, r = start(p1), start(p2), start(p1), start(p2)
    late_a, late_b, late_c = start(p1), start(p2), start(p1)
    assert message(copy.send("confirm", r, p1)) == "step 2"
    run.quiet()
    assert [p["state"] for p in pictures_of(r)] == [Picture.MADE] * 3
    run.step("seven plans; one confirmed with its three pictures", "step 1 x7, step 2 x1")

    # ---------------- AC1 (4): two submits with one form token
    token, before = copy.new_token(), money_rows()
    count = DailyLimitCount.objects.get(day=day(5)).starts
    asked = copy.asked()[0]
    copy.hold("claude")
    first = copy.held("claude", "submit", token, p2, VALUES)
    second = copy.send("submit", token, p1, VALUES)
    assert message(second) == "busy"
    copy.release()
    assert message(first()) == "step 1"
    assert message(copy.send("submit", token, p1, VALUES)) == "step 1"
    after = money_rows()
    ref = row(token).set_aside_ref
    assert plans_with(token) == 1 and copy.asked()[0] == asked + 1
    assert DailyLimitCount.objects.get(day=day(5)).starts == count + 1
    new = ClaudeEntry.objects.filter(pk__in=after[ClaudeEntry].keys() - before[ClaudeEntry].keys())
    assert sorted(e.kind for e in new) == [ClaudeEntry.HOLD, ClaudeEntry.SET_ASIDE]
    assert after[PictureEntry].keys() - before[PictureEntry].keys() == {ref} and [e.state for e in new if e.kind == ClaudeEntry.HOLD] == ["settled"]
    run.step("two submits with one form token, one in each web process", "1 plan, 1 hold, 1 set-aside a pot")

    # ---------------- AC1 (3): a text request waiting when the report comes
    l1 = copy.tables.add("made-up-L1")
    for plan in (w, m, r):
        use(plan, l1)
    h = copy.new_token()
    copy.hold("claude")
    waiting_h = copy.held("claude", "submit", h, p2, VALUES)
    assert "The report is recorded." in komy.press(p1, {"report": "harm"})
    copy.release()
    assert message(waiting_h()) == "held"
    assert ResultMark.objects.filter(entry_ref=row(h).set_aside_ref, kind=ResultMark.HELD).exists()
    assert pair(h) == (("open", step2_kes, None), ("open", limit_kes, None))
    run.step("harm report on komy's page while a text request waits", "its result held")

    # ---------------- Confirms kept during the pause, and the finding
    for plan, process in ((w, p1), (v, p2)):
        assert message(copy.send("confirm", plan, process)) == "Confirm kept"
    v_pair = pair(v)
    assert v_pair == (("open", step2_kes, None), ("open", limit_kes, None))
    run.step("two Confirms during the pause", "Confirm kept x2")
    shown = f"found:{TABLE}|made-up-L1|" + " ".join(l1[2][i:i + 8] for i in range(0, 64, 8))
    assert "The finding is recorded." in komy.press(p1, {"finding": "yes", shown: "yes"})
    assert ResultMark.objects.filter(entry_ref=row(w).set_aside_ref, kind=ResultMark.WITHDRAWN).exists()
    run.step("komy's finding names version L1", "1 Confirm withdrawn")

    copy.tables.add("made-up-L2")
    assert "The harm pause has ended." in komy.press(p2, {"resume": backoffice.RESUME})
    assert not HarmPause.objects.exists()
    run.step("komy resumes", "pause ended")
    # AC1 (6): new plans start on both web processes
    start(p1), start(p2)
    run.step("a new plan on each web process after the resume", "step 1 x2")

    # ---------------- AC1 (5): a submit and a picture remake for the last room
    change_inputs(r, layers="600", budget="3000000", length="60", width="30")
    before_pictures = {p["pk"] for p in pictures_of(r)}
    PictureMonth.objects.get_or_create(month=MONTH, defaults={"budget_kes": BUDGET})
    book = ledger()
    room = BUDGET - book["picture_open"] - book["picture_holds"] - limit_kes      # free room: one plan's limit
    s = copy.new_token()
    with raised(PictureMonth, room):
        assert picture_money.free_room(clock.now()) == limit_kes
        copy.hold("picture", "admit")
        remaking = copy.held("picture", "open", r, p2)
        submitting = copy.held("admit", "submit", s, p1, VALUES)
        copy.release()
        remade, new_page = remaking(), submitting()
        run.quiet()
        assert message(remade) == "step 2"
        rows = pictures_of(r)
        assert before_pictures.isdisjoint({p["pk"] for p in rows}) and all(p["remake"] for p in rows)
        made = sum(1 for p in rows if p["state"] == Picture.MADE)
        month = PictureMonth.objects.get(month=MONTH)
        opened = sum((e.kes for e in PictureEntry.objects.filter(state="open")), Decimal(0))
        assert month.recorded_kes + opened <= BUDGET
        # exactly one side got the room
        outcome = (message(new_page), made > 0)
        assert outcome in (("step 1", False), ("paused", True)), outcome
    said = f"submit: {message(new_page)}; remade pictures made: {made} of 3"
    run.step("a submit and a picture remake compete for the last picture room", said)

    # ---------------- AC1 (2): four held between the fast checks and the locked step
    copy.at(day(6), 9)
    c, c2, x = start(p1), start(p2), start(p1)
    s = copy.new_token()
    copy.hold("picture")
    confirming_x = copy.held("picture", "confirm", x, p2)
    copy.hold("admit", "confirm", "remake")
    submitting = copy.held("admit", "submit", s, p2, VALUES)
    confirming = copy.held("confirm", "confirm", c, p2)
    remaking = copy.held("remake", "open", m, p2)
    before, asked = money_rows(), copy.asked()
    assert "The report is recorded." in komy.press(p1, {"report": "harm"})
    copy.release()
    pages = {"submit": submitting(), "Confirm": confirming(), "remake": remaking()}
    confirming_x()
    run.quiet()
    assert copy.asked() == asked, "no stand-in request"
    assert money_rows() == confirms_kept(before, c), "no hold, no new set-aside, no other row changed"
    assert {name: message(page) for name, page in pages.items()} == {
        "submit": "paused", "Confirm": "Confirm kept", "remake": "step 1 (notice)"}
    assert plans_with(s) == 0
    assert {p["state"] for p in pictures_of(x)} == {Picture.FAILED}
    with policy.system_scope("planner test: why the pictures were not made"):
        assert set(Picture.objects.filter(plan_id=row(x).pk).values_list("reason", flat=True)) == {"paused"}
    # (6): the fast check says the same in the same state
    _, page = submit(p1)
    assert message(page) == "paused" and main_text(page) == main_text(pages["submit"])
    page = copy.send("confirm", c2, p1)
    assert message(page) == "Confirm kept" and main_text(page) == main_text(pages["Confirm"])
    page = copy.send("open", m, p1)
    assert message(page) == "step 1 (notice)" and main_text(page) == main_text(pages["remake"])
    assert copy.asked() == asked and money_rows() == confirms_kept(before, c, c2)
    run.step("harm report while a submit, a Confirm, a remake and a picture admission are held",
             "none started; locked step and fast check the same")
    assert "The harm pause has ended." in komy.press(p1, {"resume": backoffice.RESUME})
    start(p1), start(p2)
    run.step("komy resumes; a new plan on each web process", "step 1 x2")

    # ---------------- a Confirm kept during a pause is never late-checked
    copy.at(day(7), 9)
    assert message(copy.send("open", c2, p1)) == "step 2"
    run.step("a kept plan is opened after the resume", "step 2")

    # ---------------- late confirmations, by outcome
    copy.at(day(14), 9)
    for plan in (late_a, late_b, late_c):
        assert [state for state, _, _ in pair(plan)] == ["released", "released"]
    assert message(copy.send("confirm", late_a, p1)) == "step 2"
    run.late = (1, 0), (1, 0)
    run.step("a released plan is confirmed", "step 2, late check passed, pictures given")
    with raised(PictureMonth, BUDGET):
        assert message(copy.send("confirm", late_b, p2)) == "step 2"
        run.quiet()
    run.late = (2, 0), (1, 1)
    run.step("a released plan is confirmed with no picture room", "step 2, late check passed, no pictures")
    with raised(ClaudeMonth, CAP - 1):
        assert message(copy.send("confirm", late_c, p1)) == "too late"
    run.late = (2, 1), (1, 1)
    run.step("a released plan is confirmed with no Claude room", "too late")
    for plan in (late_a, late_b):                       # kept now: a press is no second late check
        assert message(copy.send("confirm", plan, p2)) == "step 2"
    book = run.step("the two confirmed plans are pressed again", "step 2 x2")

    # ---------------- RISK-226: kept during a pause, never revisited
    assert pair(v) == v_pair
    assert row(v).state == Plan.STATE_PRELIMINARY
    assert step2_kes in book["claude"]["kept"] and limit_kes in book["pictures"]["kept"]
    assert run.seen == {
        "claude unconfirmed", "claude kept", "claude held", "claude withdrawn",
        "pictures unconfirmed", "pictures kept", "pictures held", "pictures withdrawn", "pictures missing",
        "late passed", "late turned away", "late given pictures", "late no picture room",
    }, run.seen


def _nothing_typed_and_no_address_is_kept(copy, logs):
    """AC4: every table of both databases (the alert records among them), the
    web and worker logs."""
    places = {f"{alias} {table}": "\n".join(rows) for (alias, table), rows in dump().items()}
    places.update(logs)
    places["alert records"] = "\n".join(
        f"{a.kind} {a.message} {a.dedupe_key}" for a in Alert.objects.all())
    # the search does read the rows: a stored answer is found where it belongs
    assert any(VALUES["county"] in text for text in places.values())
    sought = {f"marker {n}": marker for n, marker in enumerate(copy.markers)}
    for number, address in enumerate(copy.addresses):
        sought[f"address {number}"] = address
        sought[f"address {number} digest"] = hashlib.sha256(address.encode()).hexdigest()
        import hmac; from django.conf import settings as live  # noqa: E401, E702 - the key the copy runs with
        keyed = hmac.new(live.SECRET_KEY.encode(), address.encode(), hashlib.sha256).hexdigest()
        sought[f"address {number} keyed"], sought[f"address {number} keyed short"] = keyed, keyed[:32]
    found = sorted((name, place) for name, value in sought.items() for place, text in places.items()
                   if re.search(rf"(?<![\d.]){re.escape(value)}(?![\d.])", text))
    print(f"searched {len(places)} places (tables of both databases, web and worker logs, alert records) "
          f"for {len(copy.markers)} typed markers and {len(copy.addresses)} addresses: {len(found)} matches")
    assert not found, found[:10]


# ------------------------------------------------------------------ VER-220 (4), one variant for AC3

def test_kept_in_one_pause_noticed_in_the_next_and_opened_every_day(tmp_path, monkeypatch, settings):
    """R is kept in pause 1 and withdrawn by pause 2's finding; he opens his
    plan every day and never confirms: both set-asides go no later than 1 hour
    after pause-2 end plus 7 days (in this process; the made-up versions as in
    TASK-065)."""
    settings.PLANNER_PUBLIC = True
    standin.reset()
    real = findings.table_dirs()
    monkeypatch.setattr(findings, "table_dirs", lambda: real + [tmp_path])
    versions = Tables(tmp_path)

    def at(number, hour):
        clock.set(clock.eat(2027, 3, number, hour, 0))

    at(1, 10)
    l1 = versions.add("made-up-L1")
    r, _ = submit_here()
    use(r, l1)
    harm.record(harm.HARM)
    confirm(r)                                          # kept in pause 1
    findings.record([])
    assert resume.press() == resume.ENDED
    at(2, 10)
    harm.record(harm.HARM)
    findings.record([l1])
    versions.add("made-up-L2")
    at(3, 10)
    assert resume.press() == resume.ENDED               # 10 March 10:00 is end plus 7 days
    asked = standin.count()
    for number in range(3, 11):
        at(number, 9)
        open_plan(r)
        jobs.sweep()
        assert [state for state, _, _ in pair(r)] == ["open", "open"] and not is_step2(r), number
    assert standin.count() == asked + 1                 # one remake of step 1, no step 2
    at(10, 11)
    jobs.sweep()
    assert [state for state, _, _ in pair(r)] == ["released", "released"]
    standin.reset()
