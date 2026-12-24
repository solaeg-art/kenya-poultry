"""TASK-052 (I-002 SLICE-012, ADR-005, VER-218, VER-201): the picture address and its placeholder, deletion with
the plan, the weights, and no picture key, token or answer in any log (AC4, AC6 in-process part; the gunicorn
part is docs/evidence/TASK-052/gunicorn_log_run.py).

Made-up data only (CON-004): the stand-in's made-up picture and made-up markers; no network, no key.
"""
import io
import logging
import re
import secrets

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import logs, picture_loop, picture_standin, pictures, plans, views
from apps.planner.models import Picture
from tests.test_planner_task037 import confirm, row
from tests.test_planner_task051_money import (  # noqa: F401 - `world` and `queue` are this module's fixtures too
    confirmed, queue, rows, unconfirmed, work, world,
)
from tests.test_planner_task052_page import imgs, post

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])


def made_plan(queue):
    """A made-up confirmed plan with its 3 pictures made: (token, addresses)."""
    token = confirmed()
    work(queue)
    found = [re.search(r'src="([^"]*)"', img).group(1) for img in imgs(post("help", token))]
    assert len(found) == 3
    return token, found


def get(address, client=None):
    response = (client or Client()).get(address)
    assert response.status_code == 200
    return response


def is_placeholder(response):
    return (response.content == views.PLACEHOLDER and response["Content-Type"] == "image/png"
            and response["X-Content-Type-Options"] == "nosniff" and "private" in response["Cache-Control"])


def test_ac4_an_address_answers_its_own_picture_and_is_no_visit(queue):
    token, addresses = made_plan(queue)
    visit = row(token).last_visit
    clock.advance(days=3)
    for address in addresses:
        client = Client()
        response = get(address, client)
        assert response.content == picture_standin.PICTURE and response["Content-Type"] == "image/jpeg"
        assert response["X-Content-Type-Options"] == "nosniff"
        assert response["Cache-Control"] == "private, max-age=604800"
        assert not response.cookies and not client.cookies
        assert len(response.content) <= 300 * 1024
    assert row(token).last_visit == visit and len(picture_standin.requests()) == 3


@pytest.mark.parametrize("tail", [
    "", "/", "0" * 32 + "/", "0" * 31 + "/", "g" * 32, "A" * 32 + "/", "x/y/z", "%00", "%0A", "..%2F..", "0" * 5000,
])
def test_ac4_any_other_text_answers_the_placeholder(tail):
    assert is_placeholder(get("/planner/pic/" + tail))
    assert is_placeholder(Client().post("/planner/pic/" + tail))


def test_ac4_the_placeholder_is_one_small_png_with_no_words():
    assert views.PLACEHOLDER.startswith(b"\x89PNG") and len(views.PLACEHOLDER) < 200
    assert b"tEXt" not in views.PLACEHOLDER and b"iTXt" not in views.PLACEHOLDER


@pytest.mark.parametrize("how", ["delete now", "the 30-day sweep"])
def test_ac4_pictures_go_with_the_plan(queue, how):
    token, addresses = made_plan(queue)
    if how == "delete now":
        post("delete/confirm", token)
    else:
        clock.advance(days=31)
        plans.delete_expired()
    assert not Picture.objects.exists()
    assert all(is_placeholder(get(address)) for address in addresses)


def test_ac4_100000_made_up_keys_find_no_picture(queue):
    made_plan(queue)
    keys = [secrets.token_hex(16) for _ in range(100_000)]
    hashes = [pictures.key_hash(key) for key in keys]
    with policy.system_scope("planner test: made-up keys"):
        for start in range(0, len(hashes), 5000):
            assert not Picture.objects.filter(key_hash__in=hashes[start:start + 5000]).exists()
    assert all(is_placeholder(get(f"/planner/pic/{key}/")) for key in keys[:500])


def test_ac4_switched_off_the_address_is_the_not_available_page(queue, settings):
    _, addresses = made_plan(queue)
    settings.PLANNER_PUBLIC = False
    assert get(addresses[0]).content == get("/planner/en/").content


@pytest.fixture
def captured():
    """Everything the django, gunicorn and root handlers would write, through
    the planner's own filter as installed."""
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(logging.Formatter("%(name)s %(message)s %(request)s", defaults={"request": ""}))
    handler.addFilter(logs.FILTER)
    attached = [logging.getLogger(name) for name in ("", "django", "django.request", "django.security",
                                                     "gunicorn.error")]
    levels = [logger.level for logger in attached]
    for logger in attached:
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
    yield out
    for logger, level in zip(attached, levels):
        logger.removeHandler(handler)
        logger.setLevel(level)


@pytest.mark.parametrize("switch", [True, False])
def test_ac6_no_picture_key_token_or_answer_reaches_a_log(queue, settings, monkeypatch, captured, switch):
    token, addresses = made_plan(queue)
    keys = [address.split("/")[3] for address in addresses]
    settings.PLANNER_PUBLIC = switch
    markers = [secrets.token_hex(16), "MADEUPMARK" + secrets.token_urlsafe(16)]
    for address in addresses + [f"/planner/pic/{marker}/" for marker in markers] + [
            f"/planner/pic/{keys[0]}extra/{markers[1]}?q={markers[1]}", f"/planner/pics/{keys[0]}/"]:
        get(address)
    post("delete/confirm", token)
    for address in addresses:
        get(address)

    def broken(*args, **kwargs):
        raise RuntimeError(f"made-up failure {keys[0]} {markers[1]} {token}")

    monkeypatch.setattr(views.pictures, "stored", broken)
    assert get(addresses[0]).content != picture_standin.PICTURE
    for name in ("django.request", "django.server", "gunicorn.error", "apps.planner.views"):
        logging.getLogger(name).error("Error handling request /planner/pic/%s/ of %s", keys[1], token)
        logging.getLogger(name).error("a key on its own: %s", keys[2])
    written = captured.getvalue()
    assert "made-up failure" not in written
    if switch:
        assert "error class RuntimeError" in written
    for secret in keys + markers + [token]:
        assert secret not in written


def test_ac6_the_filter_covers_picture_keys_and_addresses():
    key = "0123456789abcdef" * 2
    assert logs.redact(f"GET /planner/pic/{key}/ HTTP/1.1") == "GET /planner/pic/[REDACTED] HTTP/1.1"
    assert logs.redact("/planner/pic/a-mistyped-key-made-up?x=1") == "/planner/pic/[REDACTED]"
    assert key not in logs.redact(f"key {key}.")
    assert logs.redact("id 12345678-1234-1234-1234-123456789012") == "id 12345678-1234-1234-1234-123456789012"
    assert logging.getLogger("gunicorn.error").filters == [logs.FILTER]


def test_ac6_the_page_without_its_pictures_stays_within_its_limit(queue):
    token, _ = made_plan(queue)
    page = post("help", token)
    without_drawing = re.sub(r'<section class="drawing">.*?</section>', "", page, flags=re.S)
    assert len(without_drawing.encode()) <= 100 * 1024
    assert all('width="1536"' in img and 'height="1024"' in img for img in imgs(page))
