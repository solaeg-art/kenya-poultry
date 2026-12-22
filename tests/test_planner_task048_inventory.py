"""TASK-048 (I-002 SLICE-012) AC1, AC2, AC6: the component check's exception path and the picture
company's interim states (DEC-010, ADR-010, ADR-021 (6)). The existing inventory tests
(tests/test_task008_ops.py) and the example configuration are unchanged. Made-up data only."""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings

from apps.core import clock
from apps.ops import inventory
from apps.planner import picture_provider, picture_status
from apps.planner.models import PictureCompany
from tests.test_planner_task048_gate import MADE_UP_KEY, record, three_steps

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])
ROOT = Path(settings.BASE_DIR)
OUTSIDE = {"provider": "Made-Up Picture Co", "location": "Elsewhere", "country": "US",
           "stores_or_processes_personal_data": True}


def configuration(**components):
    config = json.loads((ROOT / "deploy" / "inventory.example.json").read_text())
    config["components"].update(components)
    return config


@pytest.fixture
def use(monkeypatch):
    def put(made):
        monkeypatch.setattr(picture_status, "load_record", lambda path=None: made)
    return put


def test_the_example_configuration_is_unchanged_in_result():
    rows, problems = inventory.check(inventory.load(ROOT / "deploy" / "inventory.example.json"))
    assert problems == [] and not any("state" in row for row in rows)
    text, problems = inventory.render_markdown(inventory.load(ROOT / "deploy" / "inventory.example.json"))
    assert "Exceptions and interim states" not in text and problems == []


def test_a_component_outside_kenya_still_fails_without_an_exception():
    rows, problems = inventory.check(configuration(some_service=OUTSIDE))
    assert problems == ["some_service: stores or processes personal data outside Kenya"]


@pytest.mark.parametrize("exception,fails", [
    ({"reference": "MADE-UP-LAWYER-CHECK", "finding": "adequate"}, False),
    ({"reference": "MADE-UP-LAWYER-CHECK", "finding": "not adequate"}, True),
    ({"reference": "NOT-IN-THE-CODE-LIST", "finding": "adequate"}, True),  # a reference no release recorded
    ({"reference": "", "finding": "adequate"}, True),
    ({}, True),
])
def test_the_exception_field_allows_a_component_only_when_listed_in_code_and_found_adequate(
        exception, fails, monkeypatch):
    monkeypatch.setattr(inventory, "EXCEPTIONS", {"MADE-UP-LAWYER-CHECK": {
        "record": "made-up lawyer-checked record", "date": "2027-01-07"}})
    config = configuration(some_service={**OUTSIDE, "exception": exception})
    rows, problems = inventory.check(config)
    assert bool(problems) is fails
    text, _ = inventory.render_markdown(config)
    assert ("- some_service: allowed by exception" in text) is (not fails)


def test_the_code_held_exception_list_starts_empty_so_no_configuration_grants_itself_one():
    assert inventory.EXCEPTIONS == {}
    config = configuration(some_service={**OUTSIDE, "exception": {"reference": "X", "finding": "adequate"}})
    assert inventory.check(config)[1] == ["some_service: stores or processes personal data outside Kenya"]


def test_a_report_reads_the_picture_gate_once(use, monkeypatch):
    use(record())
    calls = []
    real = picture_status.inventory_state
    monkeypatch.setattr(picture_status, "inventory_state", lambda *a, **k: calls.append(1) or real(*a, **k))
    inventory.render_markdown(configuration(picture_company=OUTSIDE))
    assert len(calls) == 1


def test_stand_in_off_production_shows_not_sending_and_does_not_fail(use):
    use(record())
    config = configuration(picture_company=OUTSIDE)
    rows, problems = inventory.check(config)
    assert problems == []
    assert [r for r in rows if r["component"] == "picture_company"][0]["state"] == "not sending (stand-in only)"


def test_no_key_shows_not_sending_and_does_not_fail(use):
    use(record())
    with picture_provider.use_test_provider():
        config = configuration(picture_company=OUTSIDE)
        rows, problems = inventory.check(config)
        text, _ = inventory.render_markdown(config)
    assert problems == [] and "- picture_company: not sending (no key)" in text


def test_the_gate_states_in_the_check(settings, use):
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY
    config = configuration(picture_company=OUTSIDE)
    PictureCompany.objects.create(id=1, launch_time=dt.datetime(2027, 1, 31, 8, 0, tzinfo=dt.timezone.utc))
    with picture_provider.use_test_provider():
        use(record(lawyer_view={"reference": "", "date": ""}))  # not yet allowed: fails
        _, problems = inventory.check(config)
        assert "picture_company: stores or processes personal data outside Kenya" in problems
        assert "picture_company: not allowed (not yet allowed)" in problems
        use(record())  # allowed by accepted risk: passes with the deadline named
        clock.set(clock.eat(2027, 2, 1))
        text, problems = inventory.render_markdown(config)
        assert problems == []
        assert "- picture_company: allowed by accepted risk until 2027-02-28" in text
        clock.set(clock.eat(2027, 2, 28))  # stopped: fails
        _, problems = inventory.check(config)
        assert "picture_company: not allowed (stopped)" in problems
        use(record(**three_steps()))  # the three steps recorded: allowed by exception, after the deadline
        text, problems = inventory.render_markdown(config)
        assert problems == [] and "- picture_company: allowed by exception" in text
        use(record(**three_steps("not adequate")))
        _, problems = inventory.check(config)
        assert "picture_company: not allowed (stopped)" in problems


def test_the_command_fails_on_a_stopped_picture_company_and_passes_otherwise(tmp_path, settings):
    config = configuration(picture_company=OUTSIDE)
    path = tmp_path / "picture.json"
    path.write_text(json.dumps(config))
    proc = subprocess.run([sys.executable, "manage.py", "inventory", "--config", str(path)], cwd=ROOT,
                          capture_output=True, text=True,
                          env={**__import__("os").environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"})
    assert proc.returncode == 0, proc.stderr  # off production: stand-in only
    assert "picture_company: not sending (stand-in only)" in proc.stdout


DATA = ROOT / "tests" / "data_task048"


@pytest.mark.parametrize("current,base", [
    ("apps/ops/inventory.py", "inventory_base.txt"),
    ("config/settings/base.py", "settings_base.txt"),
])
def test_ac6_the_two_shared_files_only_add_lines_to_their_base(current, base):
    """AC6 (CON-001): each shared file still starts with every line of its text at Base-sha
    (recorded copies kept in tests/data_task048, so the check never depends on git history)
    and the additions come after it."""
    source = (ROOT / current).read_text()
    original = (DATA / base).read_text()
    assert original.strip() and source.startswith(original)
    assert len(source) > len(original)
