"""The platform's WSGI application with one local fault for the log run: while the file named by
TASK052_FAULT exists, looking a picture up raises an error that repeats made-up secrets."""
import os
from pathlib import Path

from config.wsgi import application  # noqa: F401
from apps.planner import pictures

_real = pictures.stored


def stored(key):
    fault = Path(os.environ["TASK052_FAULT"])
    if fault.exists():
        raise RuntimeError(f"made-up failure repeating {key} {fault.read_text()}")
    return _real(key)


pictures.stored = stored
