"""T-052 (I-002 TASK-031, SLICE-010): the proofs of the whole slice that need no browser and no
long wait. Measurement and proof only: nothing here changes behaviour, and no existing test is
touched. Made-up data only (CON-004); no network, no key.

AC7 (VER-205): a Confirm, like a step 1 submit, makes no outbound connection (one fixture per
type, both languages). AC3 (VER-010): the weights of the form, a step 1 result and a step 2 page
at the final head, with the drawing counted apart, printed as a table (run with -s to see it).
The slice's combined reading table (docs/evidence/TASK-031/slice-010-reading-table.md) is checked
against the shipped wording files, so it cannot drift from what ships.

The long timed runs (100 Confirm presses, the four held Confirm requests) and the browser
measurements are stand-alone scripts under docs/evidence/TASK-031/, not tests."""
import html
import json
import re
import socket
from pathlib import Path

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import limits, standin, wording
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests import planner_task029_fixtures as t29
from tests.planner_plan_fixtures import BASE, case_by_name
from tests.planner_step1_evidence import CASE3_LAND

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "sw")
TYPE_FIXTURES = ("fr002_example", "broilers_only", "kienyeji_only", "three_types")
TABLE = ROOT / "docs/evidence/TASK-031/slice-010-reading-table.md"


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    _wipe()
    yield
    clock.reset()
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    Step2Count.objects.all().delete()


def _token(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _confirmed(lang, values):
    token = _token(lang)
    first = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token})
    assert first.status_code == 200
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return first.content, response.content.decode()


# ------------------------------------------------------------ AC7: Confirm makes no outbound call

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", TYPE_FIXTURES)
def test_ac7_a_confirm_makes_no_outbound_connection(monkeypatch, lang, name):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append(args)
        raise OSError("outbound connection blocked by the test")

    for fn in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, fn, blocked)
    for fn in ("create_connection", "getaddrinfo", "gethostbyname"):
        monkeypatch.setattr(socket, fn, blocked)
    before = limits.totals()
    _, page = _confirmed(lang, case_by_name(name))
    assert wording.text("step2.title", lang) in _plain(page)
    assert standin.count() == 2          # one stand-in call for the step 1 submit, one for the Confirm
    assert attempts == []
    after = limits.totals()
    assert after["requested"] - before["requested"] == 2 and after["not_made"] == before["not_made"]


# ------------------------------------------------------------ AC3: the weights, printed

def _without_drawing(page):
    start = page.find('<section class="drawing">')
    if start < 0:
        return page, ""
    end = page.index("</section>", start) + len("</section>")
    return page[:start] + page[end:], page[start:end]


STEP2_FIXTURES = {**t29.LARGEST_MIX, **t29.LARGE_FLOCK,
                  "short_land_and_money": t29.LAND_SHORT["short_land_and_money"],
                  "short_mix_feet": t29.LAND_SHORT["short_mix_feet"],
                  "three_types": t29.FITTING["three_types"]}


FIXTURE_SOURCE = {"largest_mix": "t29.LARGEST_MIX", "large_flock": "t29.LARGE_FLOCK",
                  "short_land_and_money": "t29.LAND_SHORT", "short_mix_feet": "t29.LAND_SHORT",
                  "three_types": "t29.FITTING"}


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_weights_at_the_final_head_are_within_the_limits(lang, capsys):
    rows = []
    form = len(Client().get(f"/planner/{lang}/").content)
    assert form <= 100_000
    rows.append((lang, "form [no fixture: the empty form]", form, None))
    for name, values in (("step 1, largest mix [fixture t29.LARGEST_MIX largest_mix]", t29.LARGEST_MIX["largest_mix"]),
                         ("step 1, far too small [fixture planner_step1_evidence.CASE3_LAND on BASE]", {**BASE, **CASE3_LAND})):
        page = Client(REMOTE_ADDR="192.0.2.1").post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)}).content
        assert wording.text("plan_title", lang) in _plain(page.decode())
        assert len(page) <= 100_000, (lang, name, len(page))
        rows.append((lang, name, len(page), None))
    for name, values in STEP2_FIXTURES.items():
        _, page = _confirmed(lang, values)
        rest, drawing = _without_drawing(page)
        assert drawing, (lang, name)
        assert "<svg" in drawing and "<svg" not in rest, (lang, name)
        rest_bytes, drawing_bytes = len(rest.encode()), len(drawing.encode())
        assert rest_bytes <= 100_000 and drawing_bytes <= 300_000, (lang, name, rest_bytes, drawing_bytes)
        rows.append((lang, f"step 2, {name} [fixture {FIXTURE_SOURCE[name]}]", rest_bytes, drawing_bytes))
    with capsys.disabled():
        print()
        for lang_, name, size, drawing in rows:
            extra = "" if drawing is None else f"; drawing {drawing:,} bytes ({drawing / 1000:.1f} KB)"
            print(f"WEIGHT {lang_} {name}: {size:,} bytes ({size / 1000:.1f} KB){extra}")


# ------------------------------------------------------------ the reading table matches what ships

def _cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def test_the_combined_reading_table_holds_every_new_line_as_shipped():
    entries = {}
    for name in ("wording.json", "step2_wording.json"):
        entries.update(json.loads((ROOT / "apps/planner" / name).read_text(encoding="utf-8"))["entries"])
    rows = [_cells(line) for line in TABLE.read_text(encoding="utf-8").splitlines()
            if re.match(r"\| \d+ \| `", line)]
    assert len(rows) == 118
    keys = [row[1].strip("`") for row in rows]
    assert len(set(keys)) == 118
    for row in rows:
        key = row[1].strip("`")
        assert row[2] == entries[key]["en"].replace("\n", " ").strip(), key
        assert row[3] == entries[key]["sw"].replace("\n", " ").strip(), key
    by_prefix = {}
    for key in keys:
        by_prefix[key.split(".")[0]] = by_prefix.get(key.split(".")[0], 0) + 1
    assert by_prefix == {"drawing": 30, "step2": 30, "keep": 9, "roadmap": 28, "comparison": 19,
                         "choice_none_water": 1, "choice_none_power": 1}
    assert "choice_none" not in entries    # the one removed line stays removed
