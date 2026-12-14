"""TASK-034 AC5: the size in bytes of every made-up drawing fixture, as the code in the current directory draws it. Run at
Base-sha (a `git archive` of b44fb93 with the fixture lists copied in, as record_base_geometry.py) and at the task head:
    python docs/evidence/TASK-034/drawing_weights.py OUT.json"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
import django  # noqa: E402

django.setup()
from tests import planner_task034_fixtures as fixtures  # noqa: E402

json.dump({d["name"]: len(d["svg"].encode("utf-8")) for d in fixtures.drawings()}, open(sys.argv[1], "w"), sort_keys=True)
