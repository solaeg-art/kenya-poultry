"""TASK-034 AC1 (iv): record what every made-up drawing fixture says at Base-sha b44fb93, so the restyled drawing can be
compared with it (tests/test_planner_task034.py). Not a pytest test. Method:

    mkdir base && git archive b44fb93 | tar -x -C base
    cp tests/planner_task034_fixtures.py tests/planner_task034_geometry.py tests/planner_task029_fixtures.py \
       tests/planner_house_view_fixtures.py base/tests/       # the fixture lists only (additive; they draw with the code at Base-sha)
    cd base && NAKURU_ENV_FILE=... python ../docs/evidence/TASK-034/record_base_geometry.py OUT.json

The drawing code run is the code at Base-sha (apps/planner/house_view.py and site_plan.py of the archive); the fixture lists
are the head's, so both sides take the same fixtures. Made-up data only."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
import django  # noqa: E402

django.setup()
from tests import planner_task034_fixtures as fixtures  # noqa: E402
from tests import planner_task034_geometry as geometry  # noqa: E402

out = {d["name"]: geometry.record(d["svg"]) for d in fixtures.drawings()}
assert len(out) == len(fixtures.drawings())
json.dump(out, open(sys.argv[1], "w"), indent=0, sort_keys=True)
print(len(out), "drawings recorded")
