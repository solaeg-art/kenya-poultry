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


@pytest.mark.parametrize("lang", LANGS)
def test_no_step_1_or_step_2_page_holds_the_band_line(lang):
    lines = [re.sub(r"\s+", " ", wording.text(KEY, l)) for l in LANGS]
    pages = [Client().get(f"/planner/{lang}/").content.decode()]                     # the step 1 form
    token = _token(lang)
    pages.append(Client().post(f"/planner/{lang}/submit/", {**BASE, "form_token": token}).content.decode())   # the step 1 plan page
    for values in (t29.FITTING["three_types"], t29.LAND_SHORT["short_single_metres"]):
        _, page = _confirmed(lang, values)                                              # the step 2 page, with its drawing block
        assert "<svg" in page
        pages.append(page)
    for page in pages:
        assert KEY not in page
        text = _plain(page)
        for line in lines:
            assert line not in text and line not in page


def test_no_template_or_module_names_the_band_line():
    hits = []
    for folder in ("apps", "templates", "config"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in (".py", ".html", ".txt") and KEY in path.read_text(encoding="utf-8", errors="ignore"):
                hits.append(str(path.relative_to(ROOT)))
    assert hits == []
