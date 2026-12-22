"""The picture stand-in (TASK-050, ADR-022 (3)): the answer on every test
copy. It records each request and returns a fixed made-up "test picture" with
a made-up `model` and `usage` that a test can set or leave out. It holds no
key and opens no connection. Only the automated test runner may set or reset
it (the same marker as TASK-048's seam).
"""
import base64
import json
import threading

from apps.planner import picture_provider

# A small JPEG that reads "test picture" (made up, drawn once for this task).
PICTURE = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABQODxIPDRQSEBIXFRQYHjIhHhwcHj0sLiQySUBMS0dARkVQWnNiUFVt"
    "VkVGZIhlbXd7gYKBTmCNl4x9lnN+gXz/wAALCAEAAYABAREA/8QAGgABAAIDAQAAAAAAAAAAAAAAAAUGAgMEAf/E"
    "ADoQAQABAQMGCwcDBQEAAAAAAAAREgYTFAMEBSOCwgECFSEiQUJEUWFiJDGRwdHh8UOBoxZjZHFyg//aAAgBAQAA"
    "PwCzgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACDtJneFw3Qrqq64j3JwAEHZvO8ViehRTT"
    "1zPvTgDky2Y3sayI9LrBB2kzvC4boV1VdcR7k4AAAAAAAAAAp9pMywuG1lVVXZiPclODJ8idd/feVMR8fFhxNCX8"
    "+0Ux6J+bTlODkSP177ZiPj4uu0WeYTD9CuqrriIhy8ez1Me1TP8Ab+7ozXJ8p1891dx5zP4Q+gdG4+/1t3RT2ZmZ"
    "8/JdFathwxg9vdbeJojGTr6KPRMz+/k05vlOS6ua9vI9MR8fF7bDue3upfSWe4O71ddc9qIiPqishoXE1a+mn0T8"
    "zNMpybXzXt5HlEflxWkzLC4bWVVVdmI9yxaN0dyfe628rjsxET5+aIsf3zY3llVqx/fNjeLYcMYPb3XXmejaq9b4"
    "dn7teV4/Ksc11dbUz8PBjx7PUx7VP/n93ZoXPsbfauiintTMz9EoAAAAAAArVsO57e6ytb3Tb3W3gs5Pev4/u05x"
    "Z+in2mZn9P7pfSGYY271lFE9mZmPoh+Hg5N/u3n7RH5TOj8/xt5q6KI7UzM/RDWP75sbyyqzbHue3urLwK5azgnC"
    "be68th3Pb3WVre6be6sXAcPFlW7Ydz291ZVasf3zY3lk43DCtWO4ZxmxvPbYdz291ZVM0Lo7lC+1t3RT2ZmZ8/JK"
    "/wBOf5X8f3dGhMwwV/rK66ezERP1SwAAAAAACv2qyN7helEV9X/LLjcflvquLnamfh4NOb6bw9Xs9VUduPk8yXE5"
    "Wnnubramfh4OzTub3tx0oirq/wBOfhtL/ifyfZvs7mmFxHTrqp6oiJRWh875Lvuhe3lPXTET/vxW9WbYcE4Pb3W3"
    "J6Zw06iqr1x8mObZLlOrnuruOqqZ/DG2Hc9vdSulcyxl1rKKJ7MzMfRF5vpy4q9nqqjtx8meZZPlGvnu7uPOZ/D2"
    "1WRvcL0oivq/5SWjdIY+81V3RHamZny8kFkuNyLPNf32zEfHxdWV0pjY1NFHqmZ/bya7H8EYzY3i2Hc9vdWVW8vk"
    "uS6ee9vPKmI+Pi9y+nb+n2emPXPySWisxwd7rK647MRE/VIgAAAAAAAAAK1bDue3urKAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAD/9k=")

# Made-up token counts.
USAGE = {"input_tokens": 300, "output_tokens": 1100, "total_tokens": 1400}

_DEFAULT = object()
_LOCK = threading.Lock()
_requests = []
_model = _DEFAULT
_usage = _DEFAULT


def _runner_only():
    if not picture_provider.runner_marker():
        raise picture_provider.SeamRefused("only the automated test runner can change the picture stand-in")


def reset():
    """Forget the recorded requests and any set `model` and `usage`."""
    global _model, _usage
    _runner_only()
    with _LOCK:
        _requests.clear()
        _model = _DEFAULT
        _usage = _DEFAULT


def configure(*, model=_DEFAULT, usage=_DEFAULT):
    """Set the `model` or `usage` of later answers; None leaves it out."""
    global _model, _usage
    _runner_only()
    with _LOCK:
        if model is not _DEFAULT:
            _model = model
        if usage is not _DEFAULT:
            _usage = usage


def requests():
    with _LOCK:
        return list(_requests)


def answer(body):
    """One posted request body (bytes) to (status, retry-after, answer bytes).
    Unless set, `model` is the version held in the money settings."""
    from apps.planner import picture_money

    with _LOCK:
        _requests.append(json.loads(body))
        model = picture_money.model_version() if _model is _DEFAULT else _model
        usage = USAGE if _usage is _DEFAULT else _usage
    reply = {"data": [{"b64_json": base64.b64encode(PICTURE).decode("ascii")}]}
    if model is not None:
        reply["model"] = model
    if usage is not None:
        reply["usage"] = usage
    return 200, None, json.dumps(reply).encode("utf-8")
