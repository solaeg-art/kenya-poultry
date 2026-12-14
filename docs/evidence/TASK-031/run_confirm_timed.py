"""TASK-031 AC4 (VER-011), the Confirm half: 100 Confirm presses timed with the stand-in delayed
like the real service. The 100 made-up plans are made first with no delay (step 1 submits); the
presses then run four at a time (the web limit) with the stand-in delayed 10 to 55 seconds
(uniform, seed 20261212, the same made-up spread as the step 1 run; a made-up spread, not a
measurement of the real service). Reported, not a stop (Q-025).
    NAKURU_ENV_FILE=... python docs/evidence/TASK-031/run_confirm_timed.py
Optional (rehearsal): NAKURU_CONFIRM_PRESSES (default 100), NAKURU_CONFIRM_DELAY (default "10-55")."""
import os
import re
import threading
import time

from _harness import boot, emit, finish, summary

config = boot()
try:
    from django.db import connections
    from django.test import Client

    from apps.planner import limits, plans, standin, wording
    from apps.planner.models import Plan
    from apps.core import policy
    from tests.planner_plan_fixtures import BASE, case_by_name
    from tests.planner_task029_fixtures import LAND_SHORT

    count = int(os.environ.get("NAKURU_CONFIRM_PRESSES", "100"))
    KINDS = [  # name, answers; 8 kinds in turn: single types, mixes, and three cut plans
        ("layers", case_by_name("fr002_example")),
        ("broilers", case_by_name("broilers_only")),
        ("kienyeji", case_by_name("kienyeji_only")),
        ("layers_and_broilers", case_by_name("layers_and_broilers")),
        ("three_types", case_by_name("three_types")),
        ("cut_land", {**BASE, "length": "20", "width": "10"}),
        ("cut_money", {**BASE, "budget": "200000"}),
        ("far_too_small", LAND_SHORT["short_land_and_money"]),
    ]
    LANG = "en"

    def token():
        page = Client().get(f"/planner/{LANG}/").content.decode()
        return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)

    def plain(page):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", page))

    made = []  # (kind, token), no delay yet
    for i in range(count):
        kind, answers = KINDS[i % len(KINDS)]
        t = token()
        page = Client().post(f"/planner/{LANG}/submit/", {**answers, "form_token": t}).content.decode()
        assert wording.text("plan_title", LANG) in plain(page), kind
        made.append((kind, t))
    kinds_made = {k: sum(1 for kk, _ in made if kk == k) for k, _ in KINDS}

    delay = os.environ.get("NAKURU_CONFIRM_DELAY", "10-55")
    os.environ["NAKURU_PLANNER_STANDIN_DELAY"] = delay
    os.environ["NAKURU_PLANNER_STANDIN_SEED"] = "20261212"
    standin.reset()
    queue = list(made)
    lock = threading.Lock()
    results = []  # (kind, seconds, shown)

    def worker():
        try:
            while True:
                with lock:
                    if not queue:
                        return
                    kind, t = queue.pop()
                started = time.monotonic()
                page = Client().post(f"/planner/{LANG}/confirm/", {"form_token": t}).content.decode()
                took = time.monotonic() - started
                shown = wording.text("step2.title", LANG) in plain(page)
                with lock:
                    results.append((kind, took, shown))
        finally:
            connections.close_all()

    began = time.monotonic()
    threads = [threading.Thread(target=worker) for _ in range(limits.MAX_CALLS)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=count * 70)
    wall = time.monotonic() - began
    delays = standin.delays()
    report = {"presses": len(results), "plans_made_by_kind": kinds_made, "delay_setting": delay,
              "seed": "20261212", "workers_at_a_time": limits.MAX_CALLS,
              "stand_in_delays_min_max_s": [round(min(delays), 1), round(max(delays), 1)],
              "stand_in_calls": len(delays), "step2_page_shown": sum(1 for r in results if r[2]),
              "wall_clock_s": round(wall), "by_kind": {}}
    for kind, _ in KINDS:
        report["by_kind"][kind] = summary([t for k, t, _ in results if k == kind])
    report["all"] = summary([t for _, t, _ in results])
    with policy.system_scope("planner evidence run: counting step 2 rows"):
        report["plans_in_step2_state"] = Plan.objects.filter(state=Plan.STATE_STEP2).count()
    report["slots_in_use_after"] = limits.in_use()
    emit("confirm-timed-report.json", report)
    assert len(results) == count
finally:
    finish(config)
