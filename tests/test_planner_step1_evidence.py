"""The sample step 1 pages in docs/evidence/TASK-019-evidence.md are what
the page's layout writes for the made-up fixtures (a changed layout or
wording fails here until the evidence is regenerated)."""
import datetime as dt
from pathlib import Path

from tests import planner_step1_evidence as ev

EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "TASK-019-evidence.md"
TODAY = dt.date(2027, 1, 11)


def test_the_evidence_documents_sample_pages_equal_the_layout():
    text = EVIDENCE.read_text(encoding="utf-8")
    begin = "<!-- BEGIN GENERATED step1-samples -->\n"
    end = "\n<!-- END GENERATED step1-samples -->"
    block = text[text.index(begin) + len(begin):text.index(end)]
    assert block == ev.document(TODAY)
