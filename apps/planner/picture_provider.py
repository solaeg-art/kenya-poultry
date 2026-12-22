"""The picture gate's small provider and its test seam (TASK-048, ADR-021 (9)).

The gate asks two things of one provider: "is this production?" and "which
connector sends a picture?". In a running site the provider is fixed: the
real one answers "production" only when the settings say so and then names
the picture company's connector; every other copy answers no and the
stand-in. Nothing here reads an environment variable, a setting, a database
value or a URL to choose the provider.

The automated test runner, and only it, may put a test provider in place for
the length of a block: it answers "production" while every picture still goes
to the stand-in, so a test can reach the gate's production states with made-up
records, a moved clock and no outbound request. `use_test_provider` refuses
unless the test runner's own marker is set in the process; production
startup checks that the real provider is the one in place (ADR-014).
"""
import os
import sys
from contextlib import contextmanager

from django.conf import settings

STAND_IN = "standin"
REAL_CONNECTOR = "picture_company"


class SeamRefused(Exception):
    """The test provider was asked for outside the test runner."""


class RealProvider:
    """The provider of every running site."""

    name = "real"

    def is_production(self):
        return getattr(settings, "ENVIRONMENT", "") == "production"

    def connector(self):
        return REAL_CONNECTOR if self.is_production() else STAND_IN


class TestProvider:
    """The test runner's provider: "production", every picture to the stand-in."""

    __test__ = False  # not a test class for pytest
    name = "test"

    def is_production(self):
        return True

    def connector(self):
        return STAND_IN


REAL = RealProvider()
_current = {"provider": REAL}


def current():
    """The provider in place. A provider other than the real one counts only
    while the test runner's marker holds, checked on every read: a slot
    filled from anywhere else is ignored and the real provider answers."""
    provider = _current["provider"]
    if provider is not REAL and not runner_marker():
        return REAL
    return provider


def is_real():
    return current() is REAL


def is_production():
    return current().is_production()


def connector():
    return current().connector()


def runner_marker():
    """True only inside the automated test runner: the test settings, the
    test runner loaded in this process and a test running right now. This is
    a permission to replace the provider, never a way to choose one."""
    return (getattr(settings, "ENVIRONMENT", "") == "test"
            and "pytest" in sys.modules
            and "PYTEST_CURRENT_TEST" in os.environ)


@contextmanager
def use_test_provider():
    """Put the test provider in place inside the block, then restore the
    real one. Refused outside the test runner."""
    if not runner_marker():
        raise SeamRefused("the test provider can be used only by the automated test runner")
    previous = _current["provider"]
    _current["provider"] = TestProvider()
    try:
        yield _current["provider"]
    finally:
        _current["provider"] = previous
