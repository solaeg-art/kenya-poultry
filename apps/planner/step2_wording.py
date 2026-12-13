"""The wording of step 2's comparison and roadmap (TASK-028, T-049).

The entries live in apps/planner/step2_wording.json, a data file of its own
(the page's wording.json is formatted with a fixed slot set by a kept test,
and these lines carry slots of their own: weeks, a percent, an arrival age).
Every entry is made up and marked unapproved, in both languages; the
approval of the list is SLICE-007. The accessor mirrors wording.text.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent / "step2_wording.json"

with FILE.open(encoding="utf-8") as _handle:
    DATA = json.load(_handle)

ENTRIES = DATA["entries"]


def text(key, lang):
    """One entry in one language (both are non-empty; tested)."""
    return ENTRIES[key][lang]


def has(key):
    return key in ENTRIES
