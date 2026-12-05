"""T-011: the sign-in code 5-try limit holds under simultaneous checks
(I-002 Q-093 A precondition). AC1 covers the single-caller behaviour, which
must stay exactly as at base; AC2-AC4 use threads, each on its own real
database connection, released together by a barrier. All data is synthetic."""
import threading

import pytest
from django.db import connections

from apps.core import clock, codes
from apps.core.models import OneTimeCode

PURPOSE = OneTimeCode.PURPOSE_SIGNIN
OWNER_ID = "11111111-1111-4111-8111-111111111111"  # synthetic, not a real id


def _fresh_code():
    """A live code for the synthetic owner; returns the clear code (test
    data only, never logged or stored)."""
    OneTimeCode.objects.filter(purpose=PURPOSE, owner_id=OWNER_ID).delete()
    return codes.issue(PURPOSE, OWNER_ID)


def _wrong_code_for(code):
    """A 6-digit code guaranteed different from the issued one."""
    return "000000" if code != "000000" else "000001"


def _row():
    return OneTimeCode.objects.filter(purpose=PURPOSE, owner_id=OWNER_ID).first()


def _cleanup():
    OneTimeCode.objects.filter(purpose=PURPOSE, owner_id=OWNER_ID).delete()


def _run_simultaneous_checks(n, code):
    """Start n threads; each opens its own real database connection, waits
    at a barrier so they are released together, runs codes.check once,
    records the result and closes its connection. Returns (results, errors);
    errors are collected, never swallowed."""
    barrier = threading.Barrier(n)
    results = [None] * n
    errors = []

    def worker(i):
        conn = connections["default"]  # thread-local: a real, separate connection
        try:
            conn.ensure_connection()
            barrier.wait(timeout=30)
            results[i] = codes.check(PURPOSE, OWNER_ID, code)
        except Exception as exc:  # noqa: BLE001 - recorded and asserted on
            errors.append(exc)
        finally:
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - cleanup must not mask a failure
                pass

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    for thread in threads:
        assert not thread.is_alive(), "a check thread did not finish"
    return results, errors


# --- AC1: behaviour kept, single caller at a time -------------------------


@pytest.mark.django_db
def test_ac1_no_code_returns_none():
    assert codes.check(PURPOSE, OWNER_ID, "123456") == codes.CodeResult.NONE
    assert _row() is None
    _cleanup()


@pytest.mark.django_db
def test_ac1_live_correct_code_returns_ok_and_is_gone():
    code = _fresh_code()
    assert codes.check(PURPOSE, OWNER_ID, code) == codes.CodeResult.OK
    assert _row() is None
    _cleanup()


@pytest.mark.django_db
def test_ac1_expired_code_returns_expired_and_is_gone():
    code = _fresh_code()
    clock.set(clock.eat(2027, 1, 11, 9, 16))  # past the 15-minute life
    assert codes.check(PURPOSE, OWNER_ID, code) == codes.CodeResult.EXPIRED
    assert _row() is None
    _cleanup()


@pytest.mark.django_db
def test_ac1_wrong_code_returns_wrong_and_adds_exactly_one_attempt():
    code = _fresh_code()
    assert codes.check(PURPOSE, OWNER_ID, _wrong_code_for(code)) == codes.CodeResult.WRONG
    assert _row().attempts == 1
    _cleanup()


@pytest.mark.django_db
def test_ac1_fifth_wrong_code_deletes_so_next_try_returns_none():
    code = _fresh_code()
    wrong = _wrong_code_for(code)
    for expected_attempts in (1, 2, 3, 4):
        assert codes.check(PURPOSE, OWNER_ID, wrong) == codes.CodeResult.WRONG
        assert _row().attempts == expected_attempts
    assert codes.check(PURPOSE, OWNER_ID, wrong) == codes.CodeResult.WRONG
    assert _row() is None
    assert codes.check(PURPOSE, OWNER_ID, wrong) == codes.CodeResult.NONE
    _cleanup()


@pytest.mark.django_db
def test_ac1_correct_code_after_fewer_than_five_wrong_ones_still_ok():
    code = _fresh_code()
    wrong = _wrong_code_for(code)
    assert codes.check(PURPOSE, OWNER_ID, wrong) == codes.CodeResult.WRONG
    assert codes.check(PURPOSE, OWNER_ID, wrong) == codes.CodeResult.WRONG
    assert codes.check(PURPOSE, OWNER_ID, code) == codes.CodeResult.OK
    assert _row() is None
    _cleanup()


# --- AC2: the count is exact under simultaneous wrong codes ---------------


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("repeat", range(20))
def test_ac2_four_simultaneous_wrong_codes_count_exactly(repeat):
    code = _fresh_code()
    results, errors = _run_simultaneous_checks(4, _wrong_code_for(code))
    try:
        assert not errors, f"check raised: {errors!r}"
        assert results == [codes.CodeResult.WRONG] * 4
        row = _row()
        assert row is not None, "the code must still be present"
        assert row.attempts == 4
    finally:
        _cleanup()


# --- AC3: the limit cannot be beaten --------------------------------------


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("repeat", range(20))
def test_ac3_twelve_simultaneous_wrong_codes_cannot_beat_the_limit(repeat):
    code = _fresh_code()
    results, errors = _run_simultaneous_checks(12, _wrong_code_for(code))
    try:
        assert not errors, f"check raised: {errors!r}"
        wrong = results.count(codes.CodeResult.WRONG)
        assert wrong <= codes.MAX_ATTEMPTS
        assert results.count(codes.CodeResult.NONE) == len(results) - wrong
        assert set(results) <= {codes.CodeResult.WRONG, codes.CodeResult.NONE}
        assert _row() is None, "the code must be gone afterwards"
    finally:
        _cleanup()


# --- AC4: a correct code cannot be spent twice ----------------------------


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("repeat", range(20))
def test_ac4_simultaneous_correct_codes_spent_once(repeat):
    code = _fresh_code()
    results, errors = _run_simultaneous_checks(3, code)
    try:
        assert not errors, f"check raised: {errors!r}"
        assert results.count(codes.CodeResult.OK) == 1
        assert results.count(codes.CodeResult.NONE) == 2
        assert _row() is None, "the code must be gone afterwards"
    finally:
        _cleanup()
