"""T-054 (I-002 TASK-034) AC6, the automated page check: `picture.band_not_your_size` is in the wording list for komy's
reading only (made up, unapproved, both languages) and shown on no page: no step 1 and no step 2 page holds it, and no
template or module names it (SLICE-012 shows it later). Made-up data only (CON-004)."""
import html
import re
from pathlib import Path

import pytest
from django.test import Client

from apps.planner import wording
from tests import planner_task029_fixtures as t29
from tests.planner_plan_fixtures import BASE
from tests.test_planner_task029 import _confirmed, _token, at_head, clean  # noqa: F401  (the same two-database set-up and clean-up)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

KEY = "picture.band_not_your_size"
ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "sw")


def _plain(page):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page)))


def test_the_band_line_is_in_the_wording_list_in_both_languages_made_up_and_unapproved():
    assert wording.DATA["approval"]["status"] == "unapproved"
    for lang in LANGS:
        assert wording.text(KEY, lang).strip()
    assert wording.text(KEY, "en") == ("Picture only: not your size or number of birds. "
                                             "Build from the measured drawing below.")


# TASK-052 (the packet's allowed change): the band line is on every step 2 page whose picture 1 is made,
# in the page's language, and on no step 1 page and no step 2 page whose picture 1 is not made.
@pytest.mark.parametrize("lang", LANGS)
def test_the_band_line_is_only_on_a_step_2_page_whose_picture_1_is_made(lang):
    from apps.core import policy
    from apps.planner.models import Picture
    from tests.test_planner_task029 import _open, _row

    lines = {l: re.sub(r"\s+", " ", wording.text(KEY, l)) for l in LANGS}
    start = _token(lang)
    pages = [Client().get(f"/planner/{lang}/").content.decode(),                        # the step 1 form
             Client().post(f"/planner/{lang}/submit/", {**BASE, "form_token": start}).content.decode()]
    for values in (t29.FITTING["three_types"], t29.LAND_SHORT["short_single_metres"]):
        token, page = _confirmed(lang, values)                                           # step 2, picture 1 not made
        assert "<svg" in page
        pages.append(page)
    assert all(line not in _plain(page) and line not in page and KEY not in page
               for page in pages for line in lines.values())
    with policy.system_scope("planner test: a made picture 1"):
        assert Picture.objects.filter(plan_id=_row(token).pk, number=1).update(state=Picture.MADE, data=b"made up") == 1
    page = _open(lang, token)
    assert KEY not in page
    assert [_plain(page).count(lines[other]) for other in LANGS] == [int(other == lang) for other in LANGS]
