"""The sample step 1 pages and the reading table in
docs/evidence/TASK-020-evidence.md are what the page's layout and the
wording list write for the made-up fixtures (a changed layout or wording
fails here until the evidence is regenerated). TASK-019's own document is
a record of that task and is no longer compared (its pages had none of
TASK-020's lines)."""
import datetime as dt
from pathlib import Path

from tests import planner_step1_evidence as ev

EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "TASK-020-evidence.md"
TODAY = dt.date(2027, 1, 11)


def _block(name):
    text = EVIDENCE.read_text(encoding="utf-8")
    begin = f"<!-- BEGIN GENERATED {name} -->\n"
    end = f"\n<!-- END GENERATED {name} -->"
    return text[text.index(begin) + len(begin):text.index(end)]


def test_the_evidence_documents_sample_pages_equal_the_layout():
    assert _block("step1-samples") == ev.document(TODAY)


def test_the_evidence_documents_reading_table_equals_the_wording_list():
    assert _block("reading-table") == ev.reading_table()
