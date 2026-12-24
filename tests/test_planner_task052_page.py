"""TASK-052 (I-002 SLICE-012, FR-023, ADR-020 (5), (6)): what the step 2 page shows of a plan's pictures, the
counted visits that want the missing ones again, and "Show pictures" (AC2, AC3).

The loop's wake is run by the test and each call is made in the test's own thread (as in
tests/test_planner_task051_money.py, whose world and helpers these tests use). The Confirm wait itself is in
tests/test_planner_task052_wait.py. Made-up data only (CON-004); the stand-in; no network, no key.
"""
import re
from decimal import Decimal

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import picture_money, picture_status, picture_standin, plans, views, wording
from apps.planner.models import Picture, PictureCount, PictureLoop, PictureMonth, Plan
from tests.test_planner_task029 import _plain
from tests.test_planner_task037 import confirm, row
from tests.test_planner_task051_money import (  # noqa: F401 - `world` and `queue` are this module's fixtures too
    confirmed, counted, queue, rows, states, tick, unconfirmed, work, world,
)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
OTHER = {"en": "sw", "sw": "en"}


def t(key, lang):
    return wording.text(key, lang)


def post(address, token, lang="en"):
    response = Client().post(f"/planner/{lang}/{address}/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def set_states(token, *wanted):
    """Force the three pictures' states (made-up bytes for a made one)."""
    plan = row(token)
    with policy.system_scope("planner test: made-up picture states"):
        for number, state in enumerate(wanted, start=1):
            found = Picture.objects.filter(plan_id=plan.pk, number=number)
            found.update(state=state, data=b"\xff\xd8\xff made up" if state == Picture.MADE else None,
                         image_format="jpeg" if state == Picture.MADE else "")


def imgs(page):
    return re.findall(r"<img\b[^>]*>", page)


def plan_without_drawing_style(page):
    return re.sub(r"<style.*?</style>", "", page, flags=re.S)


def section(page):
    return re.search(r'<section class="drawing">.*?</section>', page, flags=re.S)


MADE, FAILED, WANTED, RUNNING = Picture.MADE, Picture.FAILED, Picture.WANTED, Picture.RUNNING


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("made", [
    (MADE, MADE, MADE), (MADE, FAILED, WANTED), (FAILED, MADE, MADE), (WANTED, MADE, FAILED),
    (RUNNING, WANTED, WANTED), (FAILED, FAILED, FAILED), (MADE, WANTED, RUNNING),
])
def test_ac2_each_picture_is_where_it_belongs(made, lang):
    token = confirmed()
    plain_drawing = section(post("help", token, lang)).group(0)
    set_states(token, *made)
    page = post("help", token, lang)
    body = plan_without_drawing_style(page)
    drawing = section(body)
    before, after = body[:drawing.start()], body[drawing.end():]
    band, line = t("picture.band_not_your_size", lang), t("picture.illustration_only", lang)
    assert section(page).group(0) == plain_drawing          # the drawing block is unchanged in content
    assert len(imgs(page)) == made.count(MADE) <= 3
    for img in imgs(page):
        assert re.search(r'src="/planner/pic/[0-9a-f]{32}/"', img)
        assert 'width="1536"' in img and 'height="1024"' in img and 'alt=""' in img
    if made[0] == MADE:
        # directly above the drawing: band, picture, line, then the drawing with nothing between
        top = re.search(r'<figure class="pic first"><p class="band">([^<]*)</p>(<img[^>]*>)<figcaption>([^<]*)'
                        r"</figcaption></figure>\s*$", before)
        assert top and "lazy" not in top.group(2)
        assert _plain(top.group(1)) == _plain(band) and _plain(top.group(3)) == _plain(line)
        assert _plain(body).count(_plain(band)) == 1
    else:
        assert not imgs(before) and _plain(band) not in _plain(body)
        assert _plain(t("picture.could_not_make", lang)) not in _plain(before)
    lower = [s for s in made[1:] if s == MADE]
    assert len(imgs(after)) == len(lower) and all('loading="lazy"' in img for img in imgs(after))
    assert _plain(body).count(_plain(line)) == made.count(MADE)
    assert _plain(body).count(_plain(t("picture.could_not_make", lang))) == made.count(FAILED)
    pending = WANTED in made or RUNNING in made
    assert _plain(body).count(_plain(t("picture.being_made", lang))) == int(pending)
    assert _plain(after).count(_plain(t("picture.show_button", lang))) == int(pending)
    button = f'<form class="screen" method="post" action="/planner/{lang}/show/">' \
             f'<input type="hidden" name="form_token" value="{token}">'
    assert (button in after) == pending
    # the print rule: the only hidden element stays the link to the other language
    assert [s.strip() for s in re.findall(r"([^{}]+)\{display:none\}", page)] == ["a.screen"]


def test_ac2_no_step_1_page_holds_the_band_line():
    token = unconfirmed()
    for page in (post("open", token), post("help", token), Client().get("/planner/en/").content.decode()):
        assert _plain(t("picture.band_not_your_size", "en")) not in _plain(page) and not imgs(page)


def test_ac3_a_no_pictures_plan_shows_the_fixed_line_once_and_is_never_retried(queue):
    token = unconfirmed()
    plans.mark_no_pictures(row(token))
    pages = [confirm(token), post("open", token), post("show", token), confirm(token)]
    for page in pages:
        assert _plain(page).count(_plain(t("picture.could_not_make", "en"))) == 1
        assert _plain(t("picture.show_button", "en")) not in _plain(page) and not imgs(page)
    work(queue)
    assert rows(token) == [] and picture_standin.requests() == []
    assert not PictureCount.objects.exists()


def test_ac3_a_failed_picture_is_wanted_once_at_each_counted_visit_only(queue, monkeypatch):
    token = confirmed()
    set_states(token, FAILED, FAILED, FAILED)
    attempts = lambda: [p.attempt for p in rows(token)]  # noqa: E731
    visit = lambda: row(token).last_visit  # noqa: E731
    before = visit()
    clock.advance(days=1)
    # "Open for help", the link and a picture fetch are no visits
    post("help", token)
    assert Client().get(f"/planner/en/p/{token}/").status_code == 200
    Client().get("/planner/pic/" + "0" * 32 + "/")
    assert states(token) == [("failed", "")] * 3 and visit() == before
    for number, press in enumerate((lambda: post("open", token), lambda: post("show", token),
                                    lambda: confirm(token)), start=2):
        clock.advance(days=1)
        page = press()
        assert states(token) == [("wanted", "")] * 3 and attempts() == [number] * 3
        assert visit() == clock.now()
        assert _plain(t("picture.being_made", "en")) in _plain(page)
        set_states(token, FAILED, FAILED, FAILED)
    assert len(rows(token)) == 3


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_a_visit_keeps_the_stored_language_and_gives_one_only_to_a_plan_without_rows(lang):
    token = unconfirmed()
    confirm(token, lang=lang)
    set_states(token, FAILED, FAILED, FAILED)
    post("open", token, OTHER[lang])
    assert [p.lang for p in rows(token)] == [lang] * 3
    Picture.objects.all().delete()                       # a lost "wanted" write
    page = post("help", token, OTHER[lang])
    assert rows(token) == [] and _plain(t("picture.could_not_make", OTHER[lang])) in _plain(page)
    post("show", token, OTHER[lang])
    assert [(p.lang, p.state) for p in rows(token)] == [(OTHER[lang], "wanted")] * 3


def test_ac3_a_failure_wanting_pictures_never_fails_the_visit(monkeypatch):
    token = confirmed()
    set_states(token, FAILED, FAILED, FAILED)

    def broken(*args, **kwargs):
        raise RuntimeError("made up")

    monkeypatch.setattr(views.pictures, "want_missing", broken)
    for page in (post("open", token), post("show", token), confirm(token)):
        assert _plain(page).count(_plain(t("picture.could_not_make", "en"))) == 3


def test_ac3_over_budget_shows_the_fixed_line_and_a_visit_starts_no_request(queue):
    token = unconfirmed()
    PictureMonth.objects.update(budget_kes=Decimal("0"))  # the budget is passed
    assert picture_money.free_room(clock.now()) < 0
    confirm(token)
    work(queue)
    assert states(token) == [("failed", "over budget")] * 3
    assert _plain(post("help", token)).count(_plain(t("picture.could_not_make", "en"))) == 3
    post("open", token)
    work(queue)
    assert states(token) == [("failed", "over budget")] * 3 and picture_standin.requests() == []


def test_ac3_a_stopped_picture_shows_the_fixed_line_without_the_button(monkeypatch, queue):
    token = unconfirmed()
    monkeypatch.setattr(picture_money, "gate_open", lambda gate: False)
    page = confirm(token)
    assert _plain(page).count(_plain(t("picture.could_not_make", "en"))) == 3
    assert _plain(t("picture.show_button", "en")) not in _plain(page)
    post("open", token)
    work(queue)
    assert picture_standin.requests() == [] and picture_status.gate()


def test_ac3_show_pictures_has_the_guards_of_open_my_plan(settings):
    assert Client().get("/planner/en/show/").status_code == 200
    assert "expired" in _plain(post("show", "0" * 64)).lower()
    token = unconfirmed()
    assert post("show", token) == post("open", token)
    settings.PLANNER_PUBLIC = False
    assert post("show", token) == post("open", token)


def test_ac1_a_repeated_confirm_is_counted_once_and_a_copy_with_no_loop_is_not_measured():
    token = confirmed()
    assert "page miss" not in counted()
    PictureLoop.objects.create(id=1, heartbeat_at=clock.now(), generation=1)
    confirm(token)                                        # already step 2: no first showing
    assert "page miss" not in counted()


def test_ac1_a_stale_heartbeat_means_no_wait_and_a_miss(monkeypatch, komy):
    from tests.test_content_backoffice import komy_client

    monkeypatch.setattr(views.time, "sleep", lambda seconds: pytest.fail("waited with no loop"))
    PictureLoop.objects.create(id=1, heartbeat_at=clock.now(), generation=1)
    clock.advance(minutes=2)
    confirmed()
    assert counted() == {"page miss": 1}
    page = _plain(komy_client(Client(), komy).get("/komy/planner/").content.decode())
    assert "Step 2 pages after Confirm: 0 with all pictures within 120 seconds, 1 missed." in page
    assert "0 requested, 0 made, 0 not made" in page


def test_ac3_a_confirm_after_a_failed_attempt_wants_the_earlier_failed_pictures_once(monkeypatch):
    from apps.planner import standin

    token = unconfirmed()
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_MODE", "error")
    standin.reset()
    confirm(token)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE")
    assert row(token).state == Plan.STATE_PRELIMINARY
    set_states(token, FAILED, FAILED, FAILED)
    standin.reset()
    standin.usage("0.03")
    clock.advance(minutes=1)
    confirm(token)
    assert row(token).state == Plan.STATE_STEP2 and states(token) == [("wanted", "")] * 3
    assert [p.attempt for p in rows(token)] == [2] * 3
