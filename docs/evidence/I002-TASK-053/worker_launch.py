"""The closed copy's worker process (I-002 TASK-053 AC2): `manage.py worker` unchanged, after two wraps that
the stand-ins have no setting for outside the test runner: the picture stand-in's answer waits
NAKURU_T053_PICTURE_DELAY seconds, and each SMS the stand-in "network" receives is appended to the file
NAKURU_T053_SMS_FILE, so that the run can read a made-up sign-in code. Made-up data only; no network, no key."""
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django  # noqa: E402

django.setup()

from django.core.management import execute_from_command_line  # noqa: E402

from apps.planner import picture_standin  # noqa: E402
from apps.sms import standin as sms_standin  # noqa: E402

DELAY = float(os.environ["NAKURU_T053_PICTURE_DELAY"])
real_answer, real_send = picture_standin.answer, sms_standin.StandInAdapter.send


def answer(body):
    print(f"picture stand-in: a request arrived, answering in {DELAY:.0f} s", flush=True)
    time.sleep(DELAY)
    return real_answer(body)


def send(self, to, body, idempotency_key):
    result = real_send(self, to, body, idempotency_key)
    with open(os.environ["NAKURU_T053_SMS_FILE"], "a", encoding="utf-8") as out:
        out.write(json.dumps({"to": to, "body": body}) + "\n")
    return result


picture_standin.answer = answer
sms_standin.StandInAdapter.send = send
execute_from_command_line(["manage.py", "worker"])
