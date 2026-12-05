"""Spike-only gunicorn start configuration (T-013, packet route (c)).

gunicorn reads this file only when the copy's app.env adds the switch, that
is when GUNICORN_CMD_ARGS contains ``--config spike004/gunicorn_spike.py``.
It is not named gunicorn.conf.py and does not sit in gunicorn's working
folder (/app), so gunicorn never picks it up by itself (readiness-002). With
the switch absent the copy behaves exactly as main at Base-sha.

The switch is one app.env entry that selects this file and carries the
waiting address's secret, sharing the line with the thread and timeout
values because GUNICORN_CMD_ARGS is the one way to pass values to gunicorn:

    GUNICORN_CMD_ARGS="--threads 8 --timeout 120 --config spike004/gunicorn_spike.py --env SPIKE004_SECRET=<secret>"

The secret is generated on the server with at least 128 random bits (32 hex
characters or more) and is never written in evidence. The worker process
reads the same app.env, does not start gunicorn and ignores the entry.
"""
import os

# The thread and timeout values are not set here: they arrive on the same
# GUNICORN_CMD_ARGS line (--threads 8 --timeout 120), as T-012 confirmed.

# Fail fast, before any worker starts, rather than silently running without
# the waiting address: the switch must carry the secret. The switch line
# itself is checked here because gunicorn applies --env to the process
# environment only later, when the arbiter starts.
_SECRET = ""
for _part in os.environ.get("GUNICORN_CMD_ARGS", "").split():
    if _part.startswith("SPIKE004_SECRET="):
        _SECRET = _part.split("=", 1)[1]
if len(_SECRET) < 32:
    raise RuntimeError(
        "SPIKE-004: the spike start configuration is selected but the switch "
        "carries no secret of at least 128 random bits; add "
        "--env SPIKE004_SECRET=<at least 32 hex characters> to GUNICORN_CMD_ARGS"
    )

# The waiting address is put in front of the platform by the spike worker: a
# gthread worker whose loaded WSGI application is wrapped by spike004.waiting
# so that only the waiting path with the secret is answered. Nothing else
# differs from the normal threaded worker.
worker_class = "spike004.worker.Spike004ThreadWorker"
