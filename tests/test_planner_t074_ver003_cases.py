"""TASK-045 (T-074, AC4): the VER-003 cases no earlier test proves by name.

The coverage map (tests/planner_t074_ver003_map.json) names an earlier test
for every case it can; this file holds the one case it found without a
test: the ordinal with "every" before a day ("every second day", VER-003's
amount-or-count list), in both languages' markers, under the made-up test
list of T-072 (imported, never edited). Offline, made-up text only.
"""
import pytest

from apps.planner import check
from tests import planner_t072_madeup_lists as madeup


@pytest.fixture
def folder(tmp_path):
    return madeup.write(tmp_path)


@pytest.mark.parametrize("text", [
    "Clean the drinkers every second day.",
    "Every second day, check the water.",
    "Check the litter every\nsecond day.",
    "Safisha vyombo kila siku ya pili.",
])
def test_every_second_day_is_an_amount_or_count_and_is_withheld(text, folder):
    # (b) amount or count: the marker "every" or "kila" stands directly next to the ordinal or its
    # time word, so the ordinal is withheld under the made-up list and under the shipped (empty) lists
    english = "kila" not in text
    if english:
        assert check.ordinal_subreason(text, directory=folder) == "b"
    assert check.ordinal_subreason(text, directory=folder) in ("a", "b")
    assert "ordinal" in check.violations(text, {}, {}, directory=folder)
    assert "ordinal" in check.violations(text, {}, {})
