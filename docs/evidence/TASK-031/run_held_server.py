"""TASK-031 AC5 (VER-202): with the hosted web thread settings (the unchanged compose command,
two workers, GUNICORN_CMD_ARGS="--threads 8 --timeout 120"), 4 Confirm requests are held on a
text stand-in delayed 60 seconds (made-up plans). While they are held:
  - the sign-in page (GET /signin/ and the phone step POST) and the group-buying pages
    (GET /orders/ and GET /orders/<id>/, a made-up helper signed in) are each timed (limit 2 s);
  - a fifth planner request, tried as a Confirm press and as a step 1 submit, gets the busy
    message at once (limit 2 s).
Then the four finish, the slots free, and the server's log is searched.
    NAKURU_ENV_FILE=... python docs/evidence/TASK-031/run_held_server.py
Optional: NAKURU_HELD_DELAY (default 60)."""
import os
import re
import threading
import time

from _harness import boot, emit, finish

config = boot()
try:
    from apps.core import clock, policy
    from apps.parties.models import Account
    from apps.planner import limits, wording
    from apps.planner.models import Plan
    from django.test import Client
    from tests import factories
    from tests.planner_plan_fixtures import case_by_name
    from tests.test_planner_concurrency import Server
    from tests.test_planner_threads import CSRF, Browser, sign_in

    delay = os.environ.get("NAKURU_HELD_DELAY", "60")
    VALUES = case_by_name("fr002_example")
    clock.reset()
    from apps.core.policy import Actor
    from tests.conftest import synthetic_number

    account = Account.objects.create_account(synthetic_number(), is_komy=True)
    world = factories.build_world(Actor(account_id=str(account.id), role="komy"))
    factories.register_farmer(world)
    factories.open_order(world)
    from apps.orders.models import GroupOrder
    with policy.system_scope("planner evidence run: finding the made-up order"):
        order_id = GroupOrder.objects.order_by("created_at").values_list("id", flat=True).first()
    order_path = f"/orders/{order_id}/"
    phone = Account.objects.get(party=world.helper).phone

    def plain(page):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", page))

    def new_plan():
        c = Client()
        t = re.search(r'name="form_token" value="([0-9a-f]{64})"', c.get("/planner/en/").content.decode()).group(1)
        page = c.post("/planner/en/submit/", {**VALUES, "form_token": t}).content.decode()
        assert wording.text("plan_title", "en") in plain(page)
        return t

    tokens = [new_plan() for _ in range(6)]  # four to hold, one for the fifth Confirm, one spare
    busy_text = wording.text("message_busy", "en")
    report = {"stand_in_delay_s": float(delay), "plans_made": len(tokens)}
    held = {}
    with Server(NAKURU_PLANNER_STANDIN_DELAY=delay) as server:
        # the thread setting actually used: what the harness Server put in the environment of the
        # running server process (read back from /proc, not typed here), and its command line
        with open(f"/proc/{server.process.pid}/environ", "rb") as handle:
            process_env = dict(item.split(b"=", 1) for item in handle.read().split(b"\0") if b"=" in item)
        report["gunicorn_cmd_args"] = process_env[b"GUNICORN_CMD_ARGS"].decode()
        assert report["gunicorn_cmd_args"] == server.env["GUNICORN_CMD_ARGS"]
        with open(f"/proc/{server.process.pid}/cmdline", "rb") as handle:
            report["server_command_line"] = [a.decode() for a in handle.read().split(b"\0") if a]
        browser = Browser(server)
        sign_in(browser, phone, lambda *a: None)  # the made-up helper signs in before the load
        status, _ = browser.request("GET", order_path)
        assert status == 200, status

        def hold(t):
            started = time.monotonic()
            status, page = Browser(server).request("POST", "/planner/en/confirm/", {"form_token": t})
            held[t] = (status, plain(page), time.monotonic() - started)

        threads = [threading.Thread(target=hold, args=(t,)) for t in tokens[:4]]
        for th in threads:
            th.start()
        deadline = time.monotonic() + 30
        while limits.in_use() < 4 and time.monotonic() < deadline:
            time.sleep(0.2)
        report["slots_in_use_while_held"] = limits.in_use()
        assert limits.in_use() == 4, "exactly 4 held"

        def timed(label, method, path, fields=None, client=None):
            started = time.monotonic()
            status, page = (client or Browser(server)).request(method, path, fields)
            took = time.monotonic() - started
            return {"label": label, "status": status, "seconds": round(took, 3), "page": page}

        probes, signin_page = [], None
        for round_ in range(5):  # fresh connections reach both workers
            visitor = Browser(server)   # its own cookies: the sign-in form's token goes with its cookie
            probes.append(timed("GET /signin/", "GET", "/signin/", client=visitor))
            signin_page = probes[-1]["page"]
            probes.append(timed("POST /signin/ (phone step)", "POST", "/signin/", {
                "phone": phone, "csrfmiddlewaretoken": CSRF.search(signin_page).group(1)},
                client=visitor))
            probes.append(timed("GET /orders/ (helper signed in)", "GET", "/orders/", client=browser))
            probes.append(timed(f"GET {order_path} (helper signed in)", "GET", order_path, client=browser))
        busy = []
        for round_ in range(4):
            busy.append(timed("fifth Confirm press", "POST", "/planner/en/confirm/", {"form_token": tokens[4]}))
            token = re.search(r'name="form_token" value="([0-9a-f]{64})"',
                              Browser(server).request("GET", "/planner/en/")[1]).group(1)
            busy.append(timed("fifth step 1 submit", "POST", "/planner/en/submit/", {**VALUES, "form_token": token}))
        for row in busy:
            row["busy_message"] = busy_text in plain(row["page"])
        for row in probes + busy:
            row.pop("page")
        report["pages_while_held"] = probes
        report["fifth_requests"] = busy
        report["slowest_page_s"] = max(r["seconds"] for r in probes)
        report["slowest_fifth_s"] = max(r["seconds"] for r in busy)
        report["slots_in_use_after_probes"] = limits.in_use()
        for th in threads:
            th.join(timeout=float(delay) + 60)
        report["held_confirms_shown_step2"] = sum(
            1 for s, p, _ in held.values() if s == 200 and wording.text("step2.title", "en") in p)
        report["held_confirm_seconds"] = sorted(round(v[2], 1) for v in held.values())
        report["slots_in_use_after_finish"] = limits.in_use()
    log = server.errors
    report["log_search"] = {term: len(re.findall(term, log, re.I)) for term in
                            ("Traceback", "WORKER TIMEOUT", "SIGKILL", r"\bCRITICAL\b")}
    report["limits_met"] = (
        report["slots_in_use_while_held"] == 4 and report["slowest_page_s"] <= 2
        and report["slowest_fifth_s"] <= 2 and all(r["busy_message"] for r in busy)
        and all(r["status"] in (200, 302, 303) for r in probes + busy)
        and report["held_confirms_shown_step2"] == 4 and report["slots_in_use_after_finish"] == 0
        and not any(report["log_search"].values()))
    emit("held-server-report.json", report)
finally:
    finish(config)
