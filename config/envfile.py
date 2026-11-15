"""Load KEY=VALUE lines from a file outside the repository into os.environ.

Used only by local, staging-on-komy's-PC and test settings. Real environment
variables always win. The file holds local synthetic-data credentials only.
"""
import os
from pathlib import Path

DEFAULT = "~/.nakuru-local/app.env"


def load(path=None):
    path = Path(os.path.expanduser(path or os.environ.get("NAKURU_ENV_FILE", DEFAULT)))
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
