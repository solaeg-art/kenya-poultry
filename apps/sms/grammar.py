"""Farmer SMS reply grammar for SLICE-001 (04 SMS reply grammar, ADR-005).

In scope: code ACCEPT, CANCEL ref, QUIT, QUIT YES ref, HELP, and STOP
handling. Keywords are accepted in English or Swahili, in any letter case.
Out of scope in this slice and treated as unknown: PIN, YES/NO ref,
WITHDRAW, RESUME (SLICE-004, SLICE-008), TIPS OFF/ON (SLICE-003), POST
(SLICE-006), OK (not used, Q-077).

An unknown keyword, a form needing a reference without one, or two actions
in one message records nothing and gets one clarifying SMS.
"""
import re
from dataclasses import dataclass, field

from apps.sms.catalogue import KEYWORDS

ACCEPT = "accept"
CANCEL = "cancel"
QUIT = "quit"
QUIT_YES = "quit_yes"
HELP = "help"
STOP = "stop"
CLARIFY = "clarify"

CODE_RE = re.compile(r"^\d{6}$")
REF_RE = re.compile(r"^[A-Z0-9]{4,8}$")
DIGITS_RE = re.compile(r"\d+")


def _words(name):
    return {v.upper() for v in KEYWORDS[name].values()}


@dataclass
class Parsed:
    action: str
    args: dict = field(default_factory=dict)
    reason: str = ""

    @property
    def carries_code(self):
        return "code" in self.args


def parse(text):
    tokens = (text or "").strip().upper().split()
    accept, cancel, quit_, yes, help_ = (_words(k) for k in ("ACCEPT", "CANCEL", "QUIT", "YES", "HELP"))
    keywords = accept | cancel | quit_ | yes | help_ | {"STOP"}
    action_words = [t for t in tokens if t in (accept | cancel | quit_ | help_ | {"STOP"})]

    if not tokens:
        return Parsed(CLARIFY, reason="empty")
    if len(action_words) > 1:
        return Parsed(CLARIFY, reason="two actions")
    if len(tokens) == 2 and CODE_RE.match(tokens[0]) and tokens[1] in accept:
        return Parsed(ACCEPT, {"code": tokens[0]})
    if tokens[0] in cancel:
        if len(tokens) == 2 and REF_RE.match(tokens[1]) and tokens[1] not in keywords:
            return Parsed(CANCEL, {"ref": tokens[1]})
        return Parsed(CLARIFY, reason="cancel needs one reference")
    if tokens[0] in quit_:
        if len(tokens) == 1:
            return Parsed(QUIT)
        if len(tokens) == 3 and tokens[1] in yes and REF_RE.match(tokens[2]) and tokens[2] not in keywords:
            return Parsed(QUIT_YES, {"ref": tokens[2]})
        return Parsed(CLARIFY, reason="quit yes needs one reference")
    if tokens == ["STOP"]:
        return Parsed(STOP)
    if len(tokens) == 1 and tokens[0] in help_:
        return Parsed(HELP)
    return Parsed(CLARIFY, reason="unknown form")


def mask_digits(text):
    """Unparseable text is kept 7 days with every digit sequence masked."""
    return DIGITS_RE.sub(lambda m: "#" * len(m.group()), text or "")
