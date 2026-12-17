"""T-064 AC1 to AC4: the instruction text the real path sends names the
reply layout and the slot names the check accepts, so the two cannot drift.

Offline: no request is made and no key is used."""
import itertools
import re

import pytest

from apps.planner import check, client, plans, standin

KINDS = ("layers", "broilers", "kienyeji")
MARKER_SHAPE = re.compile(r"\[(\w+)\]")
SLOT_SHAPE = re.compile(r"\{([^{}]*)\}")
KIND_SETS = [list(c) for n in (1, 2, 3) for c in itertools.combinations(KINDS, n)]


def _expected_markers(layout):
    return list(layout)


def _step2_all():
    return list(check.step2_layout(KINDS))


@pytest.mark.parametrize("name, text, layout", [
    ("step1", client.AI_INSTRUCTIONS, list(check.SECTIONS)),
    ("step2", client.STEP2_INSTRUCTIONS, _step2_all()),
])
def test_the_instruction_names_every_marker_once_in_order(name, text, layout):
    found = MARKER_SHAPE.findall(text)
    assert found == _expected_markers(layout)
    positions = [text.index(f"[{marker}]") for marker in layout]
    assert positions == sorted(positions)
    for marker in layout:
        assert text.count(f"[{marker}]") == 1
    lowered = text.lower()
    for phrase in ("alone on its own line", "square brackets", "lower case",
                   "no bold", "no heading mark", "no code fence", "no colon",
                   "no translation", "swahili", "nothing before the first marker",
                   "no greeting", "no opening sentence"):
        assert phrase in lowered, phrase
    assert "bird types the request's inputs choose" in text or name == "step1"


@pytest.mark.parametrize("text", [client.AI_INSTRUCTIONS, client.STEP2_INSTRUCTIONS])
def test_the_instruction_names_exactly_the_slots_the_check_takes(text):
    names = SLOT_SHAPE.findall(text)
    assert set(names) == set(plans._SLOTS)
    assert set(names) <= check._known_slots()
    assert "warmth_method" not in text
    for slot, value in plans._SLOTS.items():
        if slot != value:
            assert f"{{{slot}}} stands for {value}" in text


@pytest.mark.parametrize("lang", ["en", "sw"])
@pytest.mark.parametrize("layout, expected", [
    ("step1", client.AI_INSTRUCTIONS), ("step2", client.STEP2_INSTRUCTIONS)])
def test_both_languages_carry_the_same_marker_and_slot_text(settings, lang, layout, expected):
    settings.PLANNER_MODEL = "made-up-model"
    request = client.build_request({}, lang, {})
    system = client._real_messages_kwargs(request, layout)["system"]
    assert system == expected
    names = list(check.SECTIONS) if layout == "step1" else _step2_all()
    assert MARKER_SHAPE.findall(system) == names
    assert set(SLOT_SHAPE.findall(system)) == set(plans._SLOTS)


def test_the_request_keys_and_instruction_keys_are_unchanged():
    assert client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")
    assert set(client.INSTRUCTIONS) == {"step1", "step2"}
    request = client.build_request({}, "en", {"asked_total": 1})
    assert set(request) == {"lang", "inputs", "rules"}


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_the_stand_in_replies_still_pass_the_check(lang):
    reply = standin.text(lang)
    assert list(check.parse(reply)) == list(check.SECTIONS)
    for kinds in KIND_SETS:
        layout = check.step2_layout(kinds)
        reply = standin.text(lang, "step2", kinds)
        assert list(check.parse(reply, layout)) == list(layout)
