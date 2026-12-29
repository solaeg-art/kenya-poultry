"""The AI stand-in (Decisions log, owner answer to Q2; TASK-007).

The fake AI that replaces Claude on every copy. It records every request
it receives (so a request under way is already counted), answers with a
made-up slot-only reply in the fixed layout (ADR-004), and can be told,
for tests and staging drills, to answer with scripted text, to be slow,
to stay silent, to refuse or to fail, or (TASK-058) to give one HTTP
error answer by its status, type, code and `retry-after` presence. It never
contacts a network and
holds no key (VER-205, CON-004): requests are kept in memory only.

Delay by configuration: the environment variable
NAKURU_PLANNER_STANDIN_DELAY holds a number of seconds ("60") or a range
("10-55", a made-up spread; NAKURU_PLANNER_STANDIN_SEED fixes it). The
environment variable NAKURU_PLANNER_STANDIN_MODE can hold "silent",
"refuse" or "error". A copy started with them answers slowly or not at
all in every worker, which the timed runs need (AC6, AC7).
"""
import os
import random
import threading
from decimal import Decimal

from apps.planner import check, fields, step2_wording, wording

GOOD = "good"
TEXT = "text"
SILENT = "silent"
REFUSE = "refuse"
ERROR = "error"
MODES = (GOOD, TEXT, SILENT, REFUSE, ERROR)
# Set by answer() only, never by behave() or the environment.
_ANSWERED = "answered"

# TASK-036: the made-up cost, in US dollars, the stand-in reports for every
# reply (a test copy has no bill); a test sets another with usage().
DEFAULT_USAGE_USD = Decimal("0.01")

# The longest a silent stand-in waits (a stand-in that never answers).
SILENT_LIMIT_SECONDS = 3600.0


class Reply(str):
    """A reply text that also carries the made-up cost of the request in
    US dollars (`usd`); it is an ordinary text everywhere else."""

    usd = DEFAULT_USAGE_USD


class Refused(Exception):
    """The stand-in declined to answer."""


class Failed(Exception):
    """The stand-in broke or stayed silent."""


class Answered(Failed):
    """The stand-in gave an HTTP error answer (TASK-058)."""

    def __init__(self, status, type, code, retry_after):  # noqa: A002 - the API's own field name
        super().__init__("answered")
        self.status = status
        self.type = type
        self.code = code
        self.retry_after = retry_after


_LOCK = threading.Lock()
_requests = []
_delays = []
_delay_seconds = 0.0
_mode = GOOD
_scripted = None
_answer = None
_stop = threading.Event()
_rng = None
_usage_usd = DEFAULT_USAGE_USD


def usage(usd):
    """Make every later reply report this made-up cost in US dollars."""
    global _usage_usd
    with _LOCK:
        _usage_usd = Decimal(str(usd))


def _reply(value, usd):
    if not isinstance(value, str):
        return value
    reply = Reply(value)
    reply.usd = usd
    return reply


def reset():
    global _delay_seconds, _mode, _scripted, _stop, _rng, _usage_usd
    with _LOCK:
        _stop.set()  # lets any call still waiting end
        _stop = threading.Event()
        _requests.clear()
        _delays.clear()
        _delay_seconds = 0.0
        _mode = GOOD
        _scripted = None
        _rng = None
        _usage_usd = DEFAULT_USAGE_USD


def slow(seconds):
    """Make every later request take this long (the simultaneous
    double-submit test, AC6 of TASK-005)."""
    global _delay_seconds
    with _LOCK:
        _delay_seconds = float(seconds)


def script(reply):
    """Answer every later request with this text, or with reply(request)
    when it is callable."""
    global _mode, _scripted
    with _LOCK:
        _mode = TEXT
        _scripted = reply


def behave(mode):
    """Answer every later request in one of MODES (GOOD, SILENT, REFUSE,
    ERROR); TEXT is set by script()."""
    global _mode
    if mode not in MODES or mode == TEXT:
        raise ValueError(mode)
    with _LOCK:
        _mode = mode


def answer(status, type, code=None, retry_after=False):  # noqa: A002 - the API's own field name
    """Answer every later request with this HTTP error answer."""
    global _mode, _answer
    with _LOCK:
        _mode = _ANSWERED
        _answer = (status, type, code, retry_after)


def _kinds_of(inputs):
    """The bird types a request holds (the form's own type flags), in the
    plan's order."""
    return [kind for kind in fields.BIRD_TYPES if fields.type_flag(kind) in inputs]


def text(lang, layout="step1", kinds=None):
    """The stand-in's slot-only reply (ADR-004): a fixed made-up text in
    the fixed layout whose every number is a named slot the platform fills
    from the rule outputs. The fixed page texts — the warning, the
    structure note, the county note and the messages — are never part of
    it. `layout` "step2" answers with step 2's sections (TASK-027, TASK-028):
    what the money means, the comparison and one roadmap section for each of
    the plan's bird types `kinds` (layers only when none are given)."""
    if layout == "step2":
        parts = []
        for name in check.step2_layout(list(kinds or ("layers",))):
            if name == "money_meaning":
                line = wording.text("step2.standin_money_meaning", lang)
            elif name == "comparison":
                line = step2_wording.text("comparison.standin", lang)
            else:
                line = step2_wording.text("roadmap.standin", lang)
            parts += [f"[{name}]", line]
        return "\n".join(parts)
    return "\n".join((
        "[space]",
        wording.text("standin_space", lang),
        "[money]",
        wording.text("standin_money", lang),
    ))


def _configured_delay():
    """The delay from the environment: a number, or a range "low-high"."""
    global _rng
    raw = os.environ.get("NAKURU_PLANNER_STANDIN_DELAY", "").strip()
    if not raw:
        return 0.0
    if "-" in raw:
        low, high = (float(part) for part in raw.split("-", 1))
        with _LOCK:
            if _rng is None:
                seed = os.environ.get("NAKURU_PLANNER_STANDIN_SEED", "").strip()
                _rng = random.Random(seed) if seed else random.Random()
            return _rng.uniform(low, high)
    return float(raw)


def record(inputs, lang, rules=None, layout="step1", kinds=None):
    """One plan request: recorded at once, then held for the configured
    time, then answered as configured. Returns the reply text, or raises
    Refused or Failed. The request keeps its three keys; `layout` only
    chooses which fixed reply the stand-in gives (TASK-027)."""
    request = {"lang": lang, "inputs": dict(inputs), "rules": dict(rules or {})}
    env_delay = _configured_delay()
    with _LOCK:
        _requests.append(request)
        delay = _delay_seconds + env_delay
        mode = _mode
        scripted = _scripted
        error_answer = _answer
        stop = _stop
        usd = _usage_usd
        _delays.append(delay)
    if mode == GOOD:
        mode = os.environ.get("NAKURU_PLANNER_STANDIN_MODE", "").strip() or GOOD
    if mode == SILENT:
        stop.wait(SILENT_LIMIT_SECONDS)
        raise Failed("silent")
    if delay:
        stop.wait(delay)
    if mode == REFUSE:
        raise Refused("refused")
    if mode == ERROR:
        raise Failed("error")
    if mode == _ANSWERED:
        raise Answered(*error_answer)
    if mode == TEXT:
        return _reply(scripted(request) if callable(scripted) else scripted, usd)
    return _reply(text(lang, layout, kinds if kinds else _kinds_of(inputs)), usd)


def requests():
    with _LOCK:
        return list(_requests)


def delays():
    """The delay every request was given, in order (the recorded made-up
    spread of the timed run)."""
    with _LOCK:
        return list(_delays)


def count():
    with _LOCK:
        return len(_requests)
