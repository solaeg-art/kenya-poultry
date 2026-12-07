"""Scored run of the SPIKE-002 number reader over the frozen sentence set.

Plain pytest, no database. English sentences with numbers (AC2), Swahili
sentences with numbers (AC3), every number-free sentence of both languages
(AC4), and the AC5 import checks: the reader imports only standard-library
modules, and nothing outside apps/numreader imports it.

Expected values come from the frozen set alone; the reader never edits them.
Each failing test prints every missed, extra or wrong number.
"""

import ast
import json
import re
import sys
from pathlib import Path

import pytest

from apps.numreader.reader import read_numbers

CLONE = Path(__file__).resolve().parents[1]
SET_DIR = CLONE / "apps" / "numreader" / "sentence_set"


def _load(lang):
    with (SET_DIR / (lang + ".json")).open(encoding="utf-8") as handle:
        return json.load(handle)


EN = _load("en")
SW = _load("sw")


def _mismatches(row):
    """Every missed, extra or wrong number for one with-number sentence."""
    expected = row["numbers"]
    got = read_numbers(row["text"])
    problems = []
    for index in range(max(len(expected), len(got))):
        if index >= len(expected):
            problems.append(
                "extra number %r (position %d)"
                % (got[index]["value"], index + 1))
            continue
        if index >= len(got):
            problems.append(
                "missed %r (position %d)"
                % (expected[index]["value"], index + 1))
            continue
        want, have = expected[index], got[index]
        if have["value"] != want["value"]:
            problems.append(
                "wrong value at position %d: expected %r, reader returned %r"
                % (index + 1, want["value"], have["value"]))
        if have["kind"] != want["kind"]:
            problems.append(
                "wrong kind at position %d: expected %r, reader returned %r"
                % (index + 1, want["kind"], have["kind"]))
    return problems


def _score(data):
    failures = []
    for row in data["with_numbers"]:
        problems = _mismatches(row)
        if problems:
            failures.append(
                row["id"] + ": " + row["text"] + "\n    "
                + "\n    ".join(problems))
    assert not failures, (
        "%d of %d sentences with numbers mismatch\n\n" % (
            len(failures), len(data["with_numbers"]))
        + "\n\n".join(failures))


def test_english_with_numbers():
    """AC2: every English sentence with numbers, exactly, in value."""
    _score(EN)


def test_swahili_with_numbers():
    """AC3: every Swahili sentence with numbers, exactly, in value."""
    _score(SW)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_number_free(lang):
    """AC4: every number-free sentence of both languages finds no number."""
    data = EN if lang == "en" else SW
    offenders = []
    for row in data["number_free"]:
        got = read_numbers(row["text"])
        if got:
            offenders.append(
                row["id"] + ": " + row["text"] + " -> "
                + ", ".join(n["value"] for n in got))
    assert not offenders, (
        "%d number-free sentences returned numbers:\n" % len(offenders)
        + "\n".join(offenders))


# --- AC5 part: import hygiene ---------------------------------------------

STDLIB = set(sys.stdlib_module_names)


def _import_roots(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                roots.add(node.module.split(".")[0])
    return roots


def test_reader_imports_standard_library_only():
    """reader.py and __init__.py import nothing beyond the standard library."""
    package = CLONE / "apps" / "numreader"
    bad = {}
    for path in sorted(package.glob("*.py")):
        non_std = sorted(_import_roots(path) - STDLIB)
        if non_std:
            bad[str(path.relative_to(CLONE))] = non_std
    assert not bad, "non-standard-library imports: %r" % (bad,)


def test_nothing_outside_the_package_imports_the_reader():
    """No file under apps/, config/ or templates/ other than apps/numreader/
    imports apps.numreader, except the planner module: files under
    apps/planner/ may import apps.numreader, and nothing else outside
    apps/numreader may. (apps/planner/ does not exist yet; the check simply
    passes without it.)"""
    offender = re.compile(r"^\s*(?:from|import)\s+apps\.numreader\b", re.M)
    hits = []
    for base in ("apps", "config", "templates"):
        for path in sorted((CLONE / base).rglob("*")):
            if not path.is_file():
                continue
            relative = str(path.relative_to(CLONE)).replace("\\", "/")
            if base == "apps" and (
                relative.startswith("apps/numreader/")
                or relative.startswith("apps/planner/")
            ):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if offender.search(text):
                hits.append(relative)
    assert not hits, "these files import apps.numreader: %r" % (hits,)


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: these scored tests
    need no database."""
    return None
