"""I-002 TASK-053 (SLICE-012, VER-035): two made-up farmers, one in English and one in Swahili, each go the
whole way through the planner's addresses with the real picture loop: form, step 1, Confirm, step 2 with the
pictures, a failed picture tried again at the next counted visit, "What we keep", delete-now. komy's page
then counts exactly that.

The loop starts before the first Confirm (NFR-002's first showing is counted only where one has started; a
copy with no loop counts none). Threads read committed rows, so the database is not wrapped in a test
transaction. Made-up data only (CON-004); both stand-ins; no network, no key.
"""
import json
import re
import threading
import time

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import picture_loop, picture_request, picture_standin, picture_status, wording
from apps.planner.models import Picture, PictureEntry, Plan
from tests.test_content_backoffice import komy_client
from tests.test_planner_task029 import _plain
from tests.test_planner_task036 import VALUES, shown, token_from
from tests.test_planner_task037 import confirm, exists, is_step2, row
from tests.test_planner_task051_loop import until
from tests.test_planner_task051_money import states, world  # noqa: F401 - `world` is this module's fixture too
from tests.test_planner_task052_page import imgs, post, section

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "audit", "planner"])


class Failing:
    """The stand-in, failing one named picture's request once."""

    def __init__(self):
        self.answer = picture_standin.answer
        self.target = None                  # (token, language, picture number)

    def __call__(self, body):
        real = self.answer(body)
        if self.target:
            token, lang, number = self.target
            if json.loads(body)["prompt"] == picture_request.for_plan(row(token), lang)[number - 1]["prompt"]:
                self.target = None
                return 503, None, b"{}"
        return real


@pytest.fixture
def failing(world, monkeypatch):
    stand_in = Failing()
    monkeypatch.setattr(picture_standin, "answer", stand_in)
    monkeypatch.setattr(picture_loop, "WAKE_SECONDS", 0.2)
    yield stand_in
    picture_loop.stop()
    for thread in [t for t in threading.enumerate() if t.name == "picture-call"]:
        thread.join(30)


def addresses(page):
    return [re.search(r'src="([^"]+)"', img).group(1) for img in imgs(page)]


def bytes_at(address):
    response = Client().get(address)
    assert response.status_code == 200
    return response.content


def seen(page, key, lang):
    return _plain(page).count(_plain(wording.text(key, lang)))


def check_layout(page, lang, above, below):
    """Picture 1 under the band above the drawing; the others below it."""
    body = re.sub(r"<style.*?</style>", "", page, flags=re.S)
    drawing = section(body)
    before, after = body[:drawing.start()], body[drawing.end():]
    assert len(imgs(before)) == above and len(imgs(after)) == below
    assert seen(before, "picture.band_not_your_size", lang) == above
    if above:
        figure = re.search(r'<figure class="pic first"><p class="band">[^<]*</p><img[^>]*><figcaption>[^<]*'
                           r"</figcaption></figure>\s*$", before)
        assert figure, "picture 1 sits under the band, directly above the drawing"


def check_keep(page, lang):
    company = picture_status.load_record()["company"]
    assert seen(page, "keep.heading", lang) >= 1
    assert company and company in picture_status.notice_line(lang)
    assert _plain(picture_status.notice_line(lang)) in _plain(page)


def journey(lang, failing, fail):
    visitor = Client()
    token = token_from(visitor, lang)                         # the form
    step1 = visitor.post(f"/planner/{lang}/submit/", {**VALUES, "form_token": token}).content.decode()
    assert f'action="/planner/{lang}/confirm/"' in step1 and not imgs(step1)
    assert lang != "en" or shown(step1)
    check_keep(step1, lang)

    if fail:
        failing.target = (token, lang, 2)
    page = confirm(token, lang)                               # waits for the pictures
    assert is_step2(token)
    plan_id = row(token).pk
    check_keep(page, lang)
    if fail:
        assert states(token) == [("made", ""), ("failed", "short"), ("made", "")]
        check_layout(page, lang, above=1, below=1)
        assert seen(page, "picture.could_not_make", lang) == 1
        post("help", token, lang)                             # no counted visit: not tried again
        assert states(token)[1] == ("failed", "short")
        post("open", token, lang)                             # the next counted visit
        until(lambda: all(state == "made" for state, _ in states(token)))
        page = post("show", token, lang)
    assert states(token) == [("made", "")] * 3
    check_layout(page, lang, above=1, below=2)
    assert seen(page, "picture.could_not_make", lang) == 0

    pictures = addresses(page)
    assert len(pictures) == 3
    assert all(bytes_at(address) == picture_standin.PICTURE for address in pictures)
    until(lambda: not PictureEntry.objects.filter(state=PictureEntry.OPEN).exists())   # the rest is released

    asked = post("delete", token, lang)                       # delete-now asks, then deletes
    assert f'action="/planner/{lang}/delete/confirm/"' in asked and exists(token)
    gone = post("delete/confirm", token, lang)
    assert not imgs(gone) and not exists(token)
    with policy.system_scope("planner test: nothing of the plan is left"):
        assert not Picture.objects.filter(plan_id=plan_id).exists()
    assert all(bytes_at(address) != picture_standin.PICTURE for address in pictures)


@pytest.mark.parametrize("failed_language", ["en", "sw"])
def test_ac3_two_farmers_go_the_whole_way_and_komys_page_counts_it(failing, komy, failed_language):
    assert picture_loop.ensure()["started"] == 1
    until(lambda: picture_loop.pictures.loop_alive())
    began = time.monotonic()
    for lang in ("en", "sw"):
        journey(lang, failing, fail=lang == failed_language)
    assert time.monotonic() - began < 90, "no Confirm sat out its whole wait"
    with policy.system_scope("planner test: no plan is left"):
        assert not Plan.objects.exists()

    page = _plain(komy_client(Client(), komy).get("/komy/planner/").content.decode())
    counts = ("7 requested, 6 made, 1 not made (1 short); 0 costs estimated. "
              "Step 2 pages after Confirm: 1 with all pictures within 120 seconds, 1 missed.")
    assert f"Pictures in 2027-01: {counts}" in page and f"Pictures on 2027-01-11: {counts}" in page
    # 6 made pictures at KES 3.54; the failed one was not billed
    assert "Picture cost recorded: KES 21.24. Picture set-asides open: KES 0." in page
    # asked for: 2 step 1 and 2 step 2 requests; 2 step 2 plans made
    assert "2027-01-11 4 0 0 0 0 0 2" in page
