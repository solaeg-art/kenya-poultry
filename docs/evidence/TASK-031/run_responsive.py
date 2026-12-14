"""TASK-031, lead-added item under AC6: the planner pages at 360 px and 320 px, no sideways scroll
(scroll width at most the window width), both languages, Chromium. Starts three local servers on the
test databases (switch on; switch on with a stand-in that errors, for the busy page; switch off, for
the not-available page) and runs measure_width.js. Made-up data only.
    NAKURU_ENV_FILE=... python docs/evidence/TASK-031/run_responsive.py"""
import json
import subprocess
import sys
from pathlib import Path

from _harness import ROOT, boot, finish

HERE = Path(__file__).resolve().parent
config = boot()
status = 1
try:
    from tests.planner_task029_fixtures import LAND_SHORT, LARGE_FLOCK, LARGEST_MIX
    from tests.planner_plan_fixtures import case_by_name
    from tests.test_planner_concurrency import Server

    cases = [
        {"name": "largest mix", "values": LARGEST_MIX["largest_mix"], "deep": True},
        {"name": "far too small", "values": LAND_SHORT["short_land_and_money"], "deep": False},
        {"name": "large flock", "values": LARGE_FLOCK["large_flock"], "deep": False},
        {"name": "three types", "values": case_by_name("three_types"), "deep": False},
        {"name": "short mix in feet", "values": LAND_SHORT["short_mix_feet"], "deep": False},
    ]
    with Server() as on, Server(NAKURU_PLANNER_STANDIN_MODE="error") as busy, Server(NAKURU_PLANNER_PUBLIC="off") as off:
        spec = {"base_on": f"http://localhost:{on.port}", "base_busy": f"http://localhost:{busy.port}",
                "base_off": f"http://localhost:{off.port}", "cases": cases}
        cases_file = HERE / "responsive-cases.tmp.json"
        cases_file.write_text(json.dumps(spec))
        try:
            run = subprocess.run(["node", str(HERE / "measure_width.js"), str(cases_file),
                                  str(HERE / "responsive-360-320.json")], capture_output=True, text=True)
        finally:
            cases_file.unlink(missing_ok=True)
        (HERE / "responsive-360-320-output.txt").write_text(run.stdout + run.stderr, encoding="utf-8")
        print(run.stdout[-6000:], run.stderr[-2000:])
        status = run.returncode
finally:
    finish(config)
sys.exit(status)
