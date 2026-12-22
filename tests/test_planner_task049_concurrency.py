"""TASK-049 AC4 (VER-207 (4), (5), picture pot): two web processes and the
worker against one platform database never take the picture pot past its
budget, and one token writes one set of picture entries.

The picture admission of the worker is TASK-051's: `competing_admission`
stands in for it, taking a set-aside row under the same month-row lock and room check.
Made-up values only; no network beyond this machine, no key.
"""
import datetime as dt
import urllib.parse
import uuid
from decimal import Decimal

import pytest
from django.db import connections, transaction

from apps.core import clock
from apps.planner import claude_money, jobs, picture_money, wording
from apps.planner.models import ClaudeEntry, PictureEntry, PictureMonth
from tests.test_planner_task036 import VALUES, TwoWorkers, _plain, _run_together, _wipe, plan_rows

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)


@pytest.fixture(autouse=True)
def clean():
    _wipe()
    yield
    _wipe()


def month():
    return clock.now().astimezone(clock.EAT).date().replace(day=1)


def total():
    row = PictureMonth.objects.filter(month=month()).first()
    opened = sum((e.kes for e in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))
    return (row.recorded_kes if row else Decimal(0)) + opened


def competing_admission():
    with transaction.atomic(using="default"):
        now = clock.now()
        claude_money._lock_month(now)
        if picture_money.free_room(now) < picture_money.limit_kes():
            return "refused"
        picture_money.set_aside(uuid.uuid4(), now)
        return "taken"


def test_ac4_a_new_step_1_and_a_picture_admission_race_for_the_last_room(settings):
    settings.PLANNER_CLAUDE_CAP_KES = "100000"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    settings.PLANNER_PICTURE_LIMIT_KES = "30"
    PictureMonth.objects.create(month=month(), budget_kes=300, recorded_kes=Decimal(270))
    results = _run_together([claude_money.admit] * 5 + [competing_admission] * 5 + [jobs.sweep])
    started = [r for r in results[:5] if r[0] == claude_money.OK]
    taken = [r for r in results[5:10] if r == "taken"]
    assert len(started) + len(taken) == 1
    assert total() == 300
    assert PictureEntry.objects.filter(state=PictureEntry.OPEN).count() == 1


def test_ac4_two_web_processes_start_exactly_one_for_the_last_picture_room():
    # the server reads the default budget (KES 10,000) and limit (KES 20)
    clock.reset()
    PictureMonth.objects.create(month=month(), budget_kes=10000, recorded_kes=Decimal(9980))
    with TwoWorkers() as server:
        results = _run_together([server.submit] * 4)
    plain = [_plain(html) for html in results]
    assert sum(wording.text("plan_title", "en") in text for text in plain) == 1, plain
    assert sum(wording.text("message_pause", "en") in text for text in plain) == 3, plain
    assert "Traceback" not in server.errors
    assert plan_rows() == 1 and total() == 10000
    assert PictureEntry.objects.count() == 1


def test_ac4_two_submits_with_one_token_write_one_set_of_picture_entries():
    clock.reset()
    with TwoWorkers() as server:
        token = token_from_server(server)
        body = urllib.parse.urlencode({**VALUES, "form_token": token})
        _run_together([lambda: server.request("POST", "/planner/en/submit/", body)] * 2)
    assert "Traceback" not in server.errors
    assert plan_rows() == 1
    assert PictureEntry.objects.count() == 1
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE).count() == 1
    assert PictureEntry.objects.get().ref == ClaudeEntry.objects.get(kind=ClaudeEntry.SET_ASIDE).ref


def token_from_server(server):
    import re

    return re.search(r'name="form_token" value="([0-9a-f]{64})"',
                     server.request("GET", "/planner/en/")[1]).group(1)
