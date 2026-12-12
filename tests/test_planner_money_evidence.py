"""T-037 (I-002 TASK-018): docs/evidence/TASK-018-evidence.md holds each
fixture's month table, the money-needed run and the case-order run summary as
generated blocks; they must equal what the count prints now, so the evidence
cannot drift from the code (ADR-017 (16), VER-214 (5))."""
import re
from pathlib import Path

import pytest

from tests import planner_money_evidence as ev

EVIDENCE = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "TASK-018-evidence.md"


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    return ev.render_all(tmp_path_factory.mktemp("evidence"))


def test_the_evidence_file_holds_every_generated_block_exactly(rendered):
    text = EVIDENCE.read_text()
    found = dict(re.findall(r"<!-- BEGIN GENERATED (\S+) -->\n(.*?)\n<!-- END GENERATED \1 -->", text, re.S))
    assert sorted(found) == sorted(rendered)
    for name, block in rendered.items():
        assert found[name] == block, name


def test_the_evidence_file_names_the_pinned_lines_and_the_fixtures():
    text = EVIDENCE.read_text()
    for needle in ("Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back "
                   "around month 18", "In a bad case, it may come back around month 30",
                   "It may come back around month 17 but drop below again", "By about month X (counted from when "
                   "your first birds arrive)", "Case-order run summary", "1,660.27 / 1,826.30 / 1,992.33"):
        assert needle in text, needle
