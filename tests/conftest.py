"""Shared fixtures. All data is synthetic (ADR-003): names, numbers and
organisations below are invented and use number ranges chosen for tests."""
import datetime as dt
import itertools

import psycopg
import pytest
from django.conf import settings

from apps.core import clock
from apps.core.policy import Actor
from apps.ledger import standin as ledger_standin
from apps.sms import standin as sms_standin

_numbers = itertools.count(1)


def synthetic_number():
    """Synthetic Kenyan-format numbers from a reserved-looking range."""
    return f"+2547990{next(_numbers):05d}"


@pytest.fixture(scope="session", autouse=True)
def ledger_databases():
    cfg = settings.LEDGER
    admin = psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=cfg["OWNER_USER"],
                            password=cfg["OWNER_PASSWORD"], autocommit=True)
    for name in (cfg["PRIMARY_DB"], cfg["COPY_DB"]):
        exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if not exists:
            admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()
    ledger_standin.reset_for_tests()
    yield


@pytest.fixture(autouse=True)
def reset_world():
    clock.set(clock.eat(2027, 1, 11, 9, 0))  # a Monday
    sms_standin.reset()
    ledger_standin.make_unreachable(False)
    yield
    clock.reset()
    ledger_standin.make_unreachable(False)


@pytest.fixture
def fresh_ledger():
    ledger_standin.reset_for_tests()
    yield


@pytest.fixture
def komy(db):
    from apps.parties.models import Account

    account = Account.objects.create_account(synthetic_number(), is_komy=True)
    return Actor(account_id=str(account.id), role="komy")


@pytest.fixture
def world(db, komy):
    """A small synthetic pilot: 2 groups, 2 pickup agrovets, 2 suppliers,
    a helper, feed and non-prescription products, all terms accepted."""
    from tests import factories

    return factories.build_world(komy)


def at(*args):
    return clock.eat(*args)


def days(n):
    return dt.timedelta(days=n)


@pytest.fixture(autouse=True)
def planner_made_up_exchange_rate(request):
    """TASK-036: komy's Claude limit starts no plan until a rate is set, so
    every test that can reach the database starts with one made-up rate
    (KES 100 for one US dollar); the tests of the unset-rate behaviour delete
    it inside themselves. The fixture sets nothing else, holds no key and
    makes no outbound connection."""
    marker = request.node.get_closest_marker("django_db")
    wants_db = marker is not None or {"db", "transactional_db"} & set(request.fixturenames)
    databases = marker.kwargs.get("databases") if marker is not None else None
    if not wants_db or (databases not in (None, "__all__") and "default" not in databases):
        yield
        return
    from decimal import Decimal

    from apps.planner.models import ClaudeRate

    request.getfixturevalue("db")
    ClaudeRate.objects.create(kes_per_usd=Decimal("100"), set_at=clock.now())
    yield


@pytest.fixture(autouse=True)
def planner_address_counts_emptied():
    """TASK-057: the per-address counts of new plans live in process memory,
    so each test starts with none."""
    from apps.planner import address_limit

    address_limit.reset()
    yield
