"""Shared helpers of TASK-015's tests (I-002's own, new file): made-up
engine-table and answer-limits-copy overrides, and a clean-up fixture.
Made-up data only (CON-004)."""
import re

import pytest

from apps.planner import tables, validator


def raw_table(name):
    """The engine table's current text, as the loader would read it."""
    if name in tables._OVERRIDES:
        return tables._OVERRIDES[name].decode("utf-8")
    return tables._paths()[name].read_text(encoding="utf-8")


def change_table(name, old, new):
    """Override one engine table with one text replacement (it must be
    there exactly once)."""
    text = raw_table(name)
    assert text.count(old) == 1, (name, old)
    tables.set_override(name, text.replace(old, new))


def shipped_copy_text():
    return validator.COPY_FILE.read_text(encoding="utf-8")


def matching_copy(*replacements, unaffected=()):
    """The shipped copy's text with the replacements applied and its
    "checked against" rows brought to the engine tables as they are loaded
    now (overrides included), so a copy and tables changed together match.
    `unaffected` lists engine tables whose current version and fingerprint
    get a "copy unaffected" statement instead of a new check row."""
    text = shipped_copy_text()
    for old, new in replacements:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    for name in validator.ENGINE_TABLES:
        loaded = tables.load_table(name)
        line = f"checked_against,{name},{loaded.version},{loaded.fingerprint}"
        if name in unaffected:
            text += f"unaffected,{name},{loaded.version},{loaded.fingerprint}\n"
        else:
            text = re.sub(rf"^checked_against,{name},.*$", line, text, flags=re.M)
    return text


def use_copy(*replacements, unaffected=()):
    validator.set_copy_override(matching_copy(*replacements, unaffected=unaffected))


def clear_overrides():
    for name in tables.names():
        tables.set_override(name, None)
    validator.set_copy_override(None)


@pytest.fixture
def clean_overrides():
    """No table or copy override leaks out of a test."""
    clear_overrides()
    yield
    clear_overrides()
