"""TASK-057 (I-002 SLICE-013, FR-018, ADR-013, DEC-015, VER-030, VER-203,
VER-219): at most 5 new step 1 plans a day from one internet address in each
web process; the address is believed from the trusted front door only; no
address and no per-address count is kept anywhere.

AC1 one process and a moved clock; AC2 submits from one address while earlier
ones run; AC3 the address rule; AC4 a front door that forwards no address;
AC5 the search of the databases, files and output, and komy's page. Made-up
data and documentation-range addresses only; the stand-in; no network, no key.
"""
import datetime as dt
import hashlib
import logging
import os
import re
import socket
import threading
import time
import urllib.parse
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.core import mail
from django.db import connections
from django.test import Client, RequestFactory

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import address_limit, claude_money, limits, standin, wording
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeEntry, DailyLimitCount, OutcomeCount, PictureEntry, PictureMonth,
)
from apps.sms.models import OutboxMessage
from tests.test_content_backoffice import komy_client
from tests.test_planner_concurrency import ROOT, Holders
from tests.test_planner_task036 import (
    VALUES, _plain, _wipe, busy, paused, plan_rows, shown, state, submit, token_from,
)
from tests.test_planner_task037 import confirm, is_step2, open_plan
from tests.test_planner_task056 import OneWorker

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

FIRST, SECOND, DIRECT = "192.0.2.11", "198.51.100.22", "203.0.113.33"
DOOR = "192.0.2.1"
DAY = (2027, 1, 12)
WITHHELD_REPLY = "[space]\nThe house holds 999 birds.\n[money]\nFeed."


def _clean():
    _wipe()
    for model in (OutcomeCount, DailyLimitCount, AddressTurnAwayCount, PictureEntry, PictureMonth, Alert):
        model.objects.all().delete()


@pytest.fixture(autouse=True)
def planner_world(settings, monkeypatch):
    for name in ("NAKURU_PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY", "NAKURU_PLANNER_STANDIN_MODE",
                 "NAKURU_PLANNER_FRONT_DOOR"):
        monkeypatch.delenv(name, raising=False)
    settings.PLANNER_PUBLIC = True
    clock.set(clock.eat(*DAY, 9, 0))
    standin.reset()
    _clean()
    yield
    standin.reset()
    _clean()


def visitor(address, forwarded=None):
    extra = {} if forwarded is None else {"HTTP_X_FORWARDED_FOR": forwarded}
    return Client(REMOTE_ADDR=address, **extra)


def limited(html, lang="en"):
    return wording.text("message_day_limit", lang) in _plain(html)


def turned():
    return sum(AddressTurnAwayCount.objects.values_list("turned_away", flat=True))


def money():
    return tuple(list(model.objects.order_by("pk").values()) for model in
                 (ClaudeEntry, PictureEntry, PictureMonth))


def five_shown(address, forwarded=None):
    for number in range(5):
        _, html = submit(visitor(address, forwarded))
        assert shown(html), number


# ------------------------------------------------------------------ AC1

def test_ac1_five_shown_then_the_message_until_midnight_and_only_for_that_address(settings):
    # ends that show no step 1 count toward the 60 and not toward the 5
    for mode in ("error", "withheld", "error", "withheld", "error", "withheld"):
        standin.script(WITHHELD_REPLY) if mode == "withheld" else standin.behave(mode)
        _, html = submit(visitor(FIRST))
        assert busy(html), mode
    standin.behave("good")
    assert DailyLimitCount.objects.get().starts == 6

    earlier, html = submit(visitor(FIRST))
    assert shown(html)
    for _ in range(4):
        _, again = submit(visitor(FIRST), token=earlier)       # a repeat tap never counts
        assert shown(again)
    for number in range(2, 6):
        assert shown(submit(visitor(FIRST))[1]), number
    assert standin.count() == 11 and DailyLimitCount.objects.get().starts == 11

    before, rows = money(), plan_rows()
    outcomes = list(OutcomeCount.objects.values())
    for lang in ("en", "sw"):
        _, html = submit(visitor(FIRST), lang=lang)
        assert limited(html, lang) and not paused(html, lang) and not busy(html, lang)
    assert standin.count() == 11, "no request for the 6th"
    assert plan_rows() == rows and money() == before
    assert list(OutcomeCount.objects.values()) == outcomes and DailyLimitCount.objects.get().starts == 11
    assert turned() == 2 and DailyLimitCount.objects.get().turned_away == 0
    # a repeat of a plan made before the limit is shown, not turned away
    assert shown(submit(visitor(FIRST), token=earlier)[1]) and turned() == 2

    assert shown(submit(visitor(SECOND))[1]), "another address starts meanwhile"

    confirmed = confirm(earlier, visitor=visitor(FIRST))
    assert is_step2(earlier)
    opened = open_plan(earlier)
    pictures = visitor(FIRST).post("/planner/en/show/", {"form_token": earlier}).content.decode()
    opened_here = visitor(FIRST).post("/planner/en/open/", {"form_token": earlier}).content.decode()
    for html in (confirmed, opened, opened_here, pictures):
        assert not limited(html) and not paused(html) and not busy(html)
    assert "<h1>" in opened_here and "<h1>" in pictures and turned() == 2

    clock.set(clock.eat(*DAY, 23, 59, 59))
    assert limited(submit(visitor(FIRST))[1])
    clock.set(clock.eat(2027, 1, 13, 0, 0))
    five_shown(FIRST)
    assert limited(submit(visitor(FIRST))[1])


def test_ac1_a_start_that_ends_busy_paused_or_refused_is_given_back(settings, monkeypatch):
    for _ in range(4):
        assert shown(submit(visitor(FIRST))[1])
    # each of these ends without step 1, several times over
    for _ in range(3):
        with Holders(limits.MAX_CALLS):
            assert busy(submit(visitor(FIRST))[1])
        with monkeypatch.context() as patch:
            patch.setattr(claude_money, "admit", lambda: (claude_money.PAUSED, None))
            assert paused(submit(visitor(FIRST))[1])
        with monkeypatch.context() as patch:
            patch.setattr(claude_money, "admit", lambda: (claude_money.DAY_FULL, None))
            assert limited(submit(visitor(FIRST))[1])
        with monkeypatch.context() as patch:
            def broken(*args, **kwargs):
                raise RuntimeError("broken")
            patch.setattr(claude_money, "admit", broken)
            with pytest.raises(RuntimeError):
                submit(visitor(FIRST))
    assert shown(submit(visitor(FIRST))[1]), "the 5th is still free"
    assert limited(submit(visitor(FIRST))[1])
    assert turned() == 1


def test_the_overall_limit_is_read_before_the_limit_from_one_address():
    five_shown(FIRST)
    DailyLimitCount.objects.update(starts=limits.DAILY_STARTS)
    assert limited(submit(visitor(FIRST))[1])
    assert DailyLimitCount.objects.get().turned_away == 1 and turned() == 0


def test_the_limit_from_one_address_is_read_before_the_four_call_limit():
    five_shown(FIRST)
    with Holders(limits.MAX_CALLS):
        assert limited(submit(visitor(FIRST))[1])
    assert turned() == 1 and OutcomeCount.objects.get().turned_away == 0


def test_a_paused_month_says_so_to_an_address_at_its_limit_too(monkeypatch):
    five_shown(FIRST)
    monkeypatch.setattr(claude_money, "fast_verdict", lambda: claude_money.PAUSED)
    assert paused(submit(visitor(FIRST))[1]) and turned() == 0


def test_a_place_taken_between_the_read_and_the_claim_leaves_no_row_and_no_request(monkeypatch):
    five_shown(FIRST)
    monkeypatch.setattr(address_limit.Start, "full", lambda self: False)
    before, rows = money(), plan_rows()
    assert limited(submit(visitor(FIRST))[1])
    assert standin.count() == 5 and plan_rows() == rows and money() == before
    assert turned() == 1 and limits.in_use() == 0


def test_an_invalid_answer_and_the_switch_off_count_nothing(settings):
    for _ in range(6):
        submit(visitor(FIRST), values={**VALUES, "length": ""})
    settings.PLANNER_PUBLIC = False
    for number in range(6):
        visitor(FIRST).post("/planner/en/submit/", {**VALUES, "form_token": str(number) * 64})
    settings.PLANNER_PUBLIC = True
    five_shown(FIRST)


# ------------------------------------------------------------------ AC2

@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_eight_submits_at_once_from_one_address_start_at_most_five(monkeypatch):
    monkeypatch.setattr(limits, "MAX_CALLS", 8)     # so the four-call limit turns none away
    standin.slow(1.5)
    tokens = [token_from(visitor(FIRST)) for _ in range(8)]
    barrier = threading.Barrier(8)
    results = [None] * 8

    def go(index):
        try:
            barrier.wait(timeout=30)
            results[index] = submit(visitor(FIRST), token=tokens[index])[1]
        finally:
            connections.close_all()

    threads = [threading.Thread(target=go, args=(i,)) for i in range(8)]
    began = time.monotonic()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    took = time.monotonic() - began
    started = [html for html in results if shown(html)]
    refused = [html for html in results if limited(html)]
    print(f"8 at once from one address: {standin.count()} requests, {len(started)} shown, "
          f"{len(refused)} daily-limit messages, {took:.1f} s")
    assert (standin.count(), len(started), len(refused)) == (5, 5, 3)
    assert plan_rows() == 5 and turned() == 3 and limits.in_use() == 0
    assert OutcomeCount.objects.get().turned_away == 0


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_submits_arriving_while_earlier_ones_run_count_the_running_ones():
    """One start already shown and four running make the five."""
    standin.slow(2)
    results = []

    def go():
        try:
            results.append(submit(visitor(FIRST))[1])
        finally:
            connections.close_all()

    assert shown(submit(visitor(FIRST))[1])
    threads = [threading.Thread(target=go) for _ in range(4)]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + 15
    while standin.count() < 5 and time.monotonic() < deadline:
        time.sleep(0.05)
    assert standin.count() == 5 and not results
    began = time.monotonic()
    for _ in range(3):
        assert limited(submit(visitor(FIRST))[1])
    took = time.monotonic() - began
    for thread in threads:
        thread.join(timeout=60)
    print(f"1 shown and 4 running: 3 more submits refused in {took:.2f} s, {standin.count()} requests in all")
    assert len(results) == 4 and all(shown(html) for html in results)
    assert standin.count() == 5


# ------------------------------------------------------------------ AC3

def counted_as(remote, forwarded=None):
    extra = {} if forwarded is None else {"HTTP_X_FORWARDED_FOR": forwarded}
    return address_limit.client_address(RequestFactory().post("/planner/en/submit/", REMOTE_ADDR=remote, **extra))


CHAIN = "203.0.113.1, 203.0.113.2,198.51.100.3"


@pytest.mark.parametrize("remote, door, forwarded, expected", [
    (DOOR, DOOR, CHAIN, "198.51.100.3"),            # trusted: the rightmost only
    (DOOR, DOOR, " 198.51.100.3 ", "198.51.100.3"),
    (DIRECT, DOOR, CHAIN, DIRECT),                  # any other connection: ignored
    (DIRECT, DOOR, DOOR, DIRECT),
    (DOOR, "", CHAIN, DOOR),                        # unset: never read
    (DIRECT, "", CHAIN, DIRECT),
    ("127.0.0.1", "localhost", CHAIN, "198.51.100.3"),  # a name, looked up
    (DOOR, "front-door.invalid", CHAIN, DOOR),      # a name that cannot be looked up
    ("::ffff:192.0.2.1", DOOR, CHAIN, "198.51.100.3"),
])
def test_ac3_which_address_is_counted(settings, remote, door, forwarded, expected):
    settings.PLANNER_FRONT_DOOR = door
    assert counted_as(remote, forwarded) == expected


def test_ac3_the_environment_value_and_no_part_of_a_request_names_the_front_door(monkeypatch):
    request = RequestFactory().post(
        "/planner/en/submit/?PLANNER_FRONT_DOOR=" + DIRECT, {"NAKURU_PLANNER_FRONT_DOOR": DIRECT},
        REMOTE_ADDR=DIRECT, HTTP_X_FORWARDED_FOR=FIRST, HTTP_NAKURU_PLANNER_FRONT_DOOR=DIRECT,
        HTTP_X_FORWARDED_HOST=DIRECT)
    assert address_limit.client_address(request) == DIRECT
    monkeypatch.setenv("NAKURU_PLANNER_FRONT_DOOR", DOOR)
    assert address_limit.client_address(request) == DIRECT
    assert counted_as(DOOR, FIRST) == FIRST


def test_ac3_the_answer_is_kept_briefly_and_a_recreated_front_door_is_then_known(settings, monkeypatch):
    settings.PLANNER_FRONT_DOOR = "caddy"
    door, moment, lookups = [DOOR], [100.0], []

    def look(name, *args, **kwargs):
        lookups.append(name)
        return [(None, None, None, "", (door[0], 0))]

    monkeypatch.setattr(socket, "getaddrinfo", look)
    monkeypatch.setattr(address_limit, "time", SimpleNamespace(monotonic=lambda: moment[0]))
    for _ in range(3):
        assert counted_as(DOOR, FIRST) == FIRST
    assert len(lookups) == 1
    door[0] = "192.0.2.2"                              # the front door is recreated
    moment[0] += address_limit.CACHE_SECONDS - 0.1
    assert counted_as("192.0.2.2", FIRST) == "192.0.2.2" and len(lookups) == 1
    moment[0] += 0.2
    assert counted_as("192.0.2.2", FIRST) == FIRST and len(lookups) == 2
    assert counted_as(DOOR, FIRST) == DOOR and len(lookups) == 2


@pytest.mark.parametrize("how", ["error", "nothing", "slow"])
def test_a_front_door_that_cannot_be_looked_up_is_logged_and_alerted_once_and_the_header_ignored(
        settings, monkeypatch, caplog, how):
    settings.PLANNER_FRONT_DOOR = "caddy"
    let_go, lookups = threading.Event(), []

    def look(name, *args, **kwargs):
        lookups.append(name)
        if how == "error":
            raise socket.gaierror("no such name")
        if how == "slow":
            let_go.wait(10)
        return []

    monkeypatch.setattr(socket, "getaddrinfo", look)
    monkeypatch.setattr(address_limit, "LOOKUP_SECONDS", 0.05)
    mail.outbox.clear()
    try:
        with caplog.at_level(logging.INFO):
            began = time.monotonic()
            for number in range(5):
                assert shown(submit(visitor(DOOR, FIRST))[1]), number
            assert limited(submit(visitor(DOOR, SECOND))[1]), "the header is ignored"
            took = time.monotonic() - began
            assert len(lookups) == 1 and took < 5, "kept, and never waited out"
            monkeypatch.setattr(address_limit, "CACHE_SECONDS", 0)
            address_limit.reset()
            counted_as(DOOR, FIRST)
            counted_as(DOOR, FIRST)
    finally:
        let_go.set()
    lines = [r.getMessage() for r in caplog.records if r.name == address_limit.__name__]
    assert lines == [address_limit.UNKNOWN_LINE] * 3 and len(lookups) == 3
    alert = Alert.objects.get()
    assert alert.kind == "front-door not found" and len(mail.outbox) == 1
    texts = [alert.message, alert.dedupe_key, mail.outbox[0].subject, mail.outbox[0].body, *lines]
    assert not any(ADDRESS_LIKE.search(text) or "caddy" in text for text in texts)


@pytest.mark.parametrize("empty", ["", "  ", None])
def test_an_empty_setting_falls_back_to_the_environment_value(settings, monkeypatch, empty):
    settings.PLANNER_FRONT_DOOR = empty
    monkeypatch.setenv("NAKURU_PLANNER_FRONT_DOOR", DOOR)
    assert counted_as(DOOR, FIRST) == FIRST


def test_a_setting_that_is_not_empty_comes_before_the_environment_value(settings, monkeypatch):
    settings.PLANNER_FRONT_DOOR = DOOR
    monkeypatch.setenv("NAKURU_PLANNER_FRONT_DOOR", DIRECT)
    assert counted_as(DOOR, FIRST) == FIRST and counted_as(DIRECT, FIRST) == DIRECT


def test_ac3_submits_through_the_front_door_count_under_the_rightmost_address(settings):
    settings.PLANNER_FRONT_DOOR = DOOR
    for number in range(5):                          # the left entries differ each time
        _, html = submit(visitor(DOOR, f"203.0.113.{number}, 203.0.113.{number + 50}, {SECOND}"))
        assert shown(html), number
    assert limited(submit(visitor(SECOND))[1]), "counted under the rightmost"
    assert limited(submit(visitor(DOOR, f"203.0.113.200, {SECOND}"))[1])
    assert shown(submit(visitor(DOOR, f"{SECOND}, {FIRST}"))[1])
    assert shown(submit(visitor("203.0.113.0"))[1]), "a left entry was not counted"


@pytest.mark.parametrize("door", [DOOR, ""])
def test_ac3_forged_values_from_any_other_connection_never_reset_or_split_the_count(settings, door):
    settings.PLANNER_FRONT_DOOR = door
    for number in range(5):
        assert shown(submit(visitor(DIRECT, f"192.0.2.{number + 100}"))[1]), number
    for number in range(3):
        assert limited(submit(visitor(DIRECT, f"192.0.2.{number + 200}"))[1])
    assert shown(submit(visitor("192.0.2.100"))[1])


# ------------------------------------------------------------------ AC4

ADDRESS_LIKE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


@pytest.mark.parametrize("forwarded", [None, "", "not an address", "203.0.113.9, "])
def test_ac4_a_missing_forwarded_address_is_logged_alerted_once_and_counted_under_the_connection(
        settings, caplog, forwarded):
    settings.PLANNER_FRONT_DOOR = DOOR
    mail.outbox.clear()
    with caplog.at_level(logging.INFO):
        for _ in range(5):
            assert shown(submit(visitor(DOOR, forwarded))[1])
        assert limited(submit(visitor(DOOR, forwarded))[1])
    lines = [r.getMessage() for r in caplog.records if "front-door" in r.getMessage()]
    assert lines == [address_limit.MISSING_LINE] * 6
    alert = Alert.objects.get()
    assert alert.kind == "front-door address missing" and len(mail.outbox) == 1
    with policy.system_scope("planner test: counting the alert's text message"):
        sms = OutboxMessage.objects.filter(template_id="ops.alert").count()
    texts = [alert.message, alert.dedupe_key, mail.outbox[0].subject, mail.outbox[0].body, *lines]
    assert sms == 1 and not any(ADDRESS_LIKE.search(text) for text in texts)


def test_ac4_one_alert_in_each_window_and_none_with_a_forwarded_address(settings, caplog):
    settings.PLANNER_FRONT_DOOR = DOOR
    with caplog.at_level(logging.INFO):
        submit(visitor(DOOR, FIRST))
        submit(visitor(DIRECT))
    assert not Alert.objects.exists()
    assert not [r for r in caplog.records if "front-door" in r.getMessage()]
    start = clock.now()
    submit(visitor(DOOR))
    clock.set(start + dt.timedelta(hours=23))
    submit(visitor(DOOR))
    assert Alert.objects.count() == 1
    clock.set(start + dt.timedelta(hours=25))
    submit(visitor(DOOR))
    assert Alert.objects.count() == 2


def test_ac4_an_alert_that_cannot_be_sent_does_not_stop_the_plan(settings, monkeypatch):
    settings.PLANNER_FRONT_DOOR = DOOR

    def broken(*args, **kwargs):
        raise OSError("mail is down")

    monkeypatch.setattr(address_limit.alerts, "send", broken)
    assert shown(submit(visitor(DOOR))[1])


# ------------------------------------------------------------------ AC5

def _dump():
    """Every row of every table of every database of this run, as text."""
    rows = []
    for alias in connections:
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT schemaname, tablename FROM pg_tables "
                           "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")
            tables = cursor.fetchall()
            for schema, table in tables:
                cursor.execute(f'SELECT t::text FROM "{schema}"."{table}" t')
                rows += [row[0] for row in cursor.fetchall()]
    return "\n".join(rows)


def _files_written_since(moment, roots):
    found = []
    for root in roots:
        for folder, names, files in os.walk(root):
            names[:] = [n for n in names if n not in (".git", "__pycache__", ".pytest_cache")]
            for name in files:
                path = Path(folder) / name
                if path.is_file() and path.stat().st_mtime >= moment:
                    found.append(path)
    return found


def _marker(network, host):
    """Built when the test runs, so no file holds a marker as written."""
    return ".".join([*network, str(host)])


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac5_no_address_is_kept_anywhere_and_komys_page_shows_the_count_only(
        settings, caplog, capfd, komy, tmp_path):
    began = time.time() - 1
    markers = [_marker(("192", "0", "2"), 211), _marker(("198", "51", "100"), 212),
               _marker(("203", "0", "113"), 213), _marker(("203", "0", "113"), 214)]
    direct, forwarded, forged, served = markers
    settings.PLANNER_FRONT_DOOR = DOOR
    mail.outbox.clear()
    with caplog.at_level(logging.DEBUG):
        five_shown(direct)                                        # AC1
        assert limited(submit(visitor(direct))[1])
        for _ in range(5):                                        # AC3
            assert shown(submit(visitor(DOOR, f"{forged}, {forwarded}"))[1])
        assert limited(submit(visitor(DOOR, forwarded))[1])
        submit(visitor(DOOR))                                     # AC4
        standin.behave("error")
        submit(visitor(forged))
        standin.behave("good")

        # a real web process, its gunicorn and planner output captured
        from tests.planner_closed_copy import write_control     # its clock is set from a file
        today, control = dt.date(2027, 1, 13), tmp_path / "control.json"  # its day: never DAY
        state(0, month=today.replace(day=1))
        server = OneWorker()
        server.env["NAKURU_PLANNER_FRONT_DOOR"] = "127.0.0.1"
        write_control(control, clock.eat(today.year, today.month, today.day, 9, 0), "good")
        server.env.update(DJANGO_SETTINGS_MODULE="tests.planner_closed_copy_settings", NAKURU_CLOSED_COPY_CONTROL=str(control))
        with server:
            results = [_submit_through(server, served) for _ in range(6)]
            _submit_through(server, None)
        assert [shown(html) for html in results] == [True] * 5 + [False]
        assert limited(results[5])
        assert address_limit.MISSING_LINE in server.errors and "Traceback" not in server.errors
        clock.set(clock.eat(*DAY, 9, 0))

    # two addresses turned away on one day share that day's one number
    days = {dt.date(*DAY): 2, today: 1}
    assert dict(AddressTurnAwayCount.objects.values_list("day", "turned_away")) == days
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    assert "Turned away by the daily limit for one internet address" in page
    assert "  2027-01-12: 2" in page

    captured = capfd.readouterr()
    text = {
        "database dumps": _dump(),
        "files": "".join(p.read_bytes().decode("utf-8", "replace")
                         for p in _files_written_since(began, [ROOT, tmp_path])),
        "django and planner logs": "\n".join(r.getMessage() for r in caplog.records),
        "gunicorn and server output": server.errors,
        "process output": captured.out + captured.err,
        "alerts and messages": "\n".join(
            [f"{a.kind} {a.message} {a.dedupe_key}" for a in Alert.objects.all()]
            + [m.subject + m.body for m in mail.outbox]),
        "komy's page": page,
    }
    assert FIRST not in text["database dumps"] and "front-door address missing" in text["database dumps"]
    found = {(place, number) for place, body in text.items()
             for number, marker in enumerate(markers) if marker in body}
    print(f"searched {len(text)} places for {len(markers)} marker addresses: {len(found)} matches")
    assert not found
    _no_per_address_count(markers, text, caplog.records, days)


def _no_per_address_count(markers, text, records, days):
    """A count kept per address needs something that stands for the address:
    none of the usual digests of a marker is anywhere either, no planner
    column is named for an address, the turn-away table is one number a day
    for all addresses, and the module's own log lines and komy's lines are
    fixed words and day totals."""
    digests = [getattr(hashlib, name)(marker.encode()).hexdigest()
               for name in ("md5", "sha1", "sha224", "sha256", "sha512") for marker in markers]
    assert not [1 for digest in digests for body in text.values() if digest in body]
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT table_name, column_name FROM information_schema.columns "
                       "WHERE starts_with(table_name, 'planner_')")
        columns = cursor.fetchall()
    assert columns
    assert not [(t, c) for t, c in columns if re.search(r"address|(^|_)ip(_|$)|client|remote", c)]
    assert sorted(c for t, c in columns if t == "planner_addressturnawaycount") == ["day", "turned_away"]
    assert {r.getMessage() for r in records if r.name == address_limit.__name__} <= {address_limit.MISSING_LINE}
    months = {}
    for day, number in days.items():
        months[f"{day:%Y-%m}"] = months.get(f"{day:%Y-%m}", 0) + number
    section = " ".join(
        ["Turned away by the daily limit for one internet address (East Africa Time).", "Each month:"]
        + [f"{month}: {months[month]}" for month in sorted(months, reverse=True)] + ["Each day:"]
        + [f"{day.isoformat()}: {days[day]}" for day in sorted(days, reverse=True)])
    assert section in _plain(text["komy's page"]), "komy's lines are day and month totals only"


def _submit_through(server, forwarded):
    """A submit to a real web process, with the header the front door sends."""
    headers = {"Host": "localhost", "Connection": "close"}
    if forwarded:
        headers["X-Forwarded-For"] = forwarded

    def ask(method, path, body=None):
        connection_ = server.http.HTTPConnection("127.0.0.1", server.port, timeout=130)
        try:
            extra = {"Content-Type": "application/x-www-form-urlencoded"} if body else {}
            connection_.request(method, path, body=body, headers={**headers, **extra})
            return connection_.getresponse().read().decode()
        finally:
            connection_.close()

    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', ask("GET", "/planner/en/")).group(1)
    return ask("POST", "/planner/en/submit/", urllib.parse.urlencode({**VALUES, "form_token": token}))
