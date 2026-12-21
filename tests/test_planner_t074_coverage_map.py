"""TASK-045 (T-074, AC4): the VER-003 coverage map has no unmapped case.

tests/planner_t074_ver003_map.json links every case VER-003's Method names (V01
to V52) and every case ADR-004's NFR-006 and VER-003 paragraph names (A01 to
A41) to the tests that prove it. This test fails if a case from the fixed list
below has no entry, if an entry names no test, or if a named test does not exist
in its file. That each named test passes is shown by the full suite run (the
evidence holds the log). Standard library and pytest only.
"""
import ast
import json
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
ROOT = TESTS.parent
MAP = json.loads((TESTS / "planner_t074_ver003_map.json").read_text(encoding="utf-8"))
SOURCES = {"VER-003 Method", "ADR-004 NFR-006/VER-003 paragraph"}

REQUIRED = (
    [f"V{n:02d}" for n in range(1, 53)] + [f"A{n:02d}" for n in range(1, 42)]
)


@pytest.fixture(scope="session")
def ledger_databases():
    """This test needs no database."""
    return None


def _functions(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


def test_every_required_case_is_in_the_map_once():
    ids = [case["id"] for case in MAP["cases"]]
    assert len(ids) == len(set(ids))
    assert set(REQUIRED) - set(ids) == set(), "unmapped cases"
    assert set(ids) - set(REQUIRED) == set(), "cases outside the fixed list"


def test_every_case_has_a_label_a_source_and_at_least_one_test():
    for case in MAP["cases"]:
        assert case["label"].strip(), case["id"]
        assert case["source"] in SOURCES, case["id"]
        assert case["tests"], f"{case['id']} has no test"
        assert len(case["tests"]) == len(set(case["tests"])), case["id"]


def test_the_two_sources_each_hold_cases():
    assert {case["source"] for case in MAP["cases"]} == SOURCES


def test_every_named_test_exists_in_its_file():
    cache = {}
    for case in MAP["cases"]:
        for name in case["tests"]:
            path, _, function = name.partition("::")
            assert function.startswith("test_"), (case["id"], name)
            file = ROOT / path
            assert file.is_file(), (case["id"], name)
            if file not in cache:
                cache[file] = _functions(file)
            assert function in cache[file], (case["id"], name)
