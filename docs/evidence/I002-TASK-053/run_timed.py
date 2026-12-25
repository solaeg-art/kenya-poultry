"""I-002 TASK-053 AC2 (VER-202's picture clauses): a timed run on a closed local copy with the hosted copy's
process layout. Local only (not a pytest test; CI does not run it).

Web: `gunicorn config.wsgi --bind 127.0.0.1:<port> --workers 2` with GUNICORN_CMD_ARGS="--threads 8
--timeout 120" and the planner on. Worker: a separate process running `manage.py worker` (worker_launch.py).
Two databases of this run's own, made new each time; test settings; both AI stand-ins; made-up data only;
nothing leaves localhost.

Part 1: one confirmed plan whose 3 pictures run on the delayed stand-in: sign-in and group-buying pages are
timed, and a made-up SMS queued each minute must be sent by the worker's outbox job.
Part 2: 4 Confirm requests waiting for slow pictures: the same pages timed, a fifth planner request, and the
seconds of each Confirm from its press.

From the repository root, with the environment that holds requirements.txt and NAKURU_ENV_FILE naming a local
env file of synthetic credentials:

    python docs/evidence/I002-TASK-053/run_timed.py

Writes run_timed_result.txt beside itself; exits 1 on a failed check."""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
os.environ["NAKURU_DB_NAME"] = "nakuru_i002t053_run"
os.environ["NAKURU_DB_PLANNER_NAME"] = "nakuru_i002t053_run_planner"
os.environ["NAKURU_PLANNER_PUBLIC"] = "on"

PICTURE_DELAY = 140          # seconds: longer than the Confirm wait, and across at least 2 job minutes
CLAUDE_DELAY = 30            # seconds: the Claude stand-in's own delay in the web processes
PAGE_LIMIT = 2.0
CONFIRM_LIMIT = 110.0

from config import envfile  # noqa: E402

envfile.load()


def databases():
    import psycopg

    admin = psycopg.connect(
        host=os.environ.get("NAKURU_DB_HOST", "localhost"), port=os.environ.get("NAKURU_DB_PORT", "5432"),
        dbname="postgres", user=os.environ["NAKURU_DB_OWNER_USER"], password=os.environ["NAKURU_DB_OWNER_PASSWORD"],
        autocommit=True)
    for name in (os.environ["NAKURU_DB_NAME"], os.environ["NAKURU_DB_PLANNER_NAME"]):
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()


databases()

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402

from apps.core import clock, policy  # noqa: E402
from apps.core.models import JobRun  # noqa: E402
from apps.core.policy import Actor  # noqa: E402
from apps.ledger import standin as ledger_standin  # noqa: E402
from apps.orders.models import GroupOrder  # noqa: E402
from apps.parties.models import Account  # noqa: E402
from apps.planner import limits, wording  # noqa: E402
from apps.planner.models import ClaudeRate, Picture, Plan  # noqa: E402
from apps.sms import outbox  # noqa: E402
from apps.sms.models import OutboxMessage  # noqa: E402
from tests import factories  # noqa: E402
from tests.planner_plan_fixtures import case_by_name  # noqa: E402
from tests.test_planner_threads import CSRF, FORM_TOKEN, Browser, helper_phone  # noqa: E402

VALUES = case_by_name("fr002_example")
report, failures = [], []


def say(line=""):
    report.append(line)
    print(line, flush=True)


def check(good, line):
    say(f"{'PASS' if good else 'FAIL'}  {line}")
    if not good:
        failures.append(line)


def plain(page):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", page))


def holds_text(page, key):
    return plain(wording.text(key, "en")) in plain(page)


# ------------------------------------------------------------ the made-up world

call_command("migrate", database="default", verbosity=0)
call_command("migrate", database="planner", verbosity=0)
ledger_standin.reset_for_tests()
account = Account.objects.create_account("+254799100000", is_komy=True)
world = factories.build_world(Actor(account_id=str(account.id), role="komy"))
factories.register_farmer(world)
factories.open_order(world)
with policy.system_scope("planner run: the made-up order"):
    order_id = GroupOrder.objects.order_by("created_at").values_list("id", flat=True).first()
    phone = helper_phone(world)
factories.deliver_outbox()
ClaudeRate.objects.create(kes_per_usd=Decimal("100"), set_at=clock.now())

work = Path(tempfile.mkdtemp())
sms_file = work / "sms.jsonl"
sms_file.touch()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Web:
    port = free_port()


web_env = {**os.environ, "NAKURU_PLANNER_STANDIN_DELAY": str(CLAUDE_DELAY),
           "GUNICORN_CMD_ARGS": "--threads 8 --timeout 120"}
worker_env = {**os.environ, "NAKURU_T053_PICTURE_DELAY": str(PICTURE_DELAY), "NAKURU_T053_SMS_FILE": str(sms_file),
              "PYTHONUNBUFFERED": "1"}
web_command = [str(Path(sys.executable).parent / "gunicorn"), "config.wsgi", "--bind", f"127.0.0.1:{Web.port}",
               "--workers", "2"]
worker_command = [sys.executable, str(HERE / "worker_launch.py")]
web_log, worker_log = open(work / "web.log", "wb"), open(work / "worker.log", "wb")
web = subprocess.Popen(web_command, cwd=ROOT, env=web_env, stdout=web_log, stderr=subprocess.STDOUT)
worker = None

timings = {}                       # (part, request) -> [seconds]
statuses = {}


def timed(part, name, browser, method, path, fields=None, expect=200):
    began = time.monotonic()
    status, page = browser.request(method, path, fields)
    took = time.monotonic() - began
    timings.setdefault((part, name), []).append(took)
    statuses.setdefault((part, name), set()).add(status)
    if status != expect:
        failures.append(f"{part}: {name} answered {status}, expected {expect}")
    return page


def code_from_worker(after):
    """The sign-in code in an SMS the worker sent after line `after`."""
    end = time.monotonic() + 90
    while time.monotonic() < end:
        for line in sms_file.read_text().splitlines()[after:]:
            message = json.loads(line)
            found = re.search(r"(\d{6})", message["body"])
            if message["to"] == phone and found:
                return found.group(1)
        time.sleep(0.5)
    raise SystemExit("the worker sent no sign-in code")


def signed_in(part):
    """A whole helper sign-in, each request timed; the signed-in browser."""
    browser = Browser(Web)
    page = timed(part, "GET /signin/", browser, "GET", "/signin/")
    sent = len(sms_file.read_text().splitlines())
    timed(part, "POST /signin/ (phone)", browser, "POST", "/signin/",
          {"phone": phone, "csrfmiddlewaretoken": CSRF.search(page).group(1)}, expect=302)
    code = code_from_worker(sent)
    page = timed(part, "GET /signin/code/", browser, "GET", "/signin/code/")
    timed(part, "POST /signin/code/", browser, "POST", "/signin/code/",
          {"code": code, "role": "helper", "csrfmiddlewaretoken": CSRF.search(page).group(1)}, expect=302)
    return browser


def pages(part, browser):
    """One round of the sign-in and group-buying pages."""
    timed(part, "GET /signin/", Browser(Web), "GET", "/signin/")
    timed(part, "GET / (front)", Browser(Web), "GET", "/")
    timed(part, "GET /orders/", browser, "GET", "/orders/")
    timed(part, "GET /orders/<id>/", browser, "GET", f"/orders/{order_id}/")


def page_report(part):
    say(f"{part}: page timings in seconds (limit {PAGE_LIMIT:g})")
    for (of, name), seconds in sorted(timings.items()):
        if of == part:
            say(f"    {name:26} n={len(seconds):3}  max {max(seconds):.3f}  statuses {sorted(statuses[(of, name)])}")
    worst = max(s for (of, _), seconds in timings.items() if of == part for s in seconds)
    check(worst <= PAGE_LIMIT, f"{part}: every sign-in and group-buying page within {PAGE_LIMIT:g} s "
                               f"(slowest {worst:.3f} s)")


def new_plan():
    browser = Browser(Web)
    token = FORM_TOKEN.search(browser.request("GET", "/planner/en/")[1]).group(1)
    status, page = browser.request("POST", "/planner/en/submit/", {**VALUES, "form_token": token})
    assert status == 200 and holds_text(page, "plan_title"), "a made-up plan was not made"
    return token


class Confirm(threading.Thread):
    def __init__(self, token):
        super().__init__(daemon=True)
        self.token, self.seconds, self.status, self.page = token, None, None, ""

    def run(self):
        began = time.monotonic()
        self.status, self.page = Browser(Web).request("POST", "/planner/en/confirm/", {"form_token": self.token})
        self.seconds = time.monotonic() - began


def running():
    with policy.system_scope("planner run: pictures being made"):
        return Picture.objects.filter(state=Picture.RUNNING).count()


def until(condition, seconds, what):
    end = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > end:
            raise SystemExit(f"did not happen in {seconds} s: {what}")
        time.sleep(0.2)


def process_line(pid):
    command = Path(f"/proc/{pid}/cmdline").read_text().split("\0")[:-1]
    environ = dict(item.split("=", 1) for item in Path(f"/proc/{pid}/environ").read_text().split("\0") if "=" in item)
    return command, environ


try:
    worker = subprocess.Popen(worker_command, cwd=ROOT, env=worker_env, stdout=worker_log, stderr=subprocess.STDOUT)
    until(lambda: socket.socket().connect_ex(("127.0.0.1", Web.port)) == 0, 40, "gunicorn listens")
    until(lambda: JobRun.objects.filter(job="planner_pictures", ok=True).exists(), 60, "the picture loop starts")
    say(f"I-002 TASK-053 AC2 timed run, {clock.now().astimezone(clock.EAT):%Y-%m-%d %H:%M} EAT")
    say(f"base commit: {subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()}; "
        f"settings {os.environ['DJANGO_SETTINGS_MODULE']}; databases {os.environ['NAKURU_DB_NAME']}, "
        f"{os.environ['NAKURU_DB_PLANNER_NAME']}; CPUs {os.cpu_count()}")
    say(f"delays: picture stand-in {PICTURE_DELAY} s, Claude stand-in {CLAUDE_DELAY} s")

    command, environ = process_line(web.pid)
    children = subprocess.run(["pgrep", "-P", str(web.pid)], capture_output=True, text=True).stdout.split()
    log = (work / "web.log").read_text(errors="replace")
    say("web command: " + " ".join(["gunicorn"] + command[command.index("config.wsgi"):]))
    say(f"web GUNICORN_CMD_ARGS={environ['GUNICORN_CMD_ARGS']!r} NAKURU_PLANNER_PUBLIC="
        f"{environ['NAKURU_PLANNER_PUBLIC']}; worker processes {len(children)}; worker type "
        f"{(re.search(r'Using worker: (\w+)', log) or [None, None])[1]}")
    worker_cmd, _ = process_line(worker.pid)
    say(f"worker command: python {Path(worker_cmd[1]).name} -> manage.py worker (pid {worker.pid}, "
        "a process of its own)")
    check(len(children) == 2 and "Using worker: gthread" in log, "2 gunicorn workers, threaded")
    say()

    helper = signed_in("before")

    # ---------------------------------------------------- part 1: 3 pictures running
    token = new_plan()
    first = Confirm(token)
    first.start()
    until(lambda: running() == 3, CLAUDE_DELAY + 30, "3 pictures running")
    began, began_at = time.monotonic(), clock.now()
    queued, in_part = [], signed_in("part 1")
    next_sms = time.monotonic()
    fewest = 3
    while time.monotonic() - began < PICTURE_DELAY - 10:
        if time.monotonic() >= next_sms:
            with policy.system_scope("planner run: a made-up message is queued"):
                queued.append(outbox.queue_raw(
                    "+254799100001", f"Made-up run message {len(queued) + 1}", "ops.alert").id)
            next_sms += 60
        pages("part 1", in_part)
        fewest = min(fewest, running())
        time.sleep(1)
    ended_at = clock.now()
    check(fewest == 3, f"part 1: 3 pictures were running throughout the {time.monotonic() - began:.0f} s measured")
    page_report("part 1")
    first.join(60)
    def still_queued():
        with policy.system_scope("planner run: the made-up messages"):
            return OutboxMessage.objects.filter(id__in=queued, status=OutboxMessage.QUEUED).exists()

    until(lambda: not still_queued(), 90, "queued SMS sent")
    with policy.system_scope("planner run: the made-up messages"):
        sent = list(OutboxMessage.objects.filter(id__in=queued).order_by("created_at"))
    waits = [(m.sent_at - m.created_at).total_seconds() for m in sent]
    say("part 1: made-up SMS queued one a minute, seconds until the worker sent each: "
        + ", ".join(f"{w:.1f}" for w in waits))
    check(all(m.status == OutboxMessage.SENT for m in sent) and max(waits) <= 80,
          f"part 1: {len(sent)} of {len(queued)} queued SMS sent, each within a minute plus the worker's 20 s sleep")
    runs = list(JobRun.objects.filter(job="sms_send", scheduled_for__gte=began_at.replace(second=0, microsecond=0),
                                      scheduled_for__lte=ended_at).order_by("scheduled_for"))
    say("part 1: sms_send job runs (slot -> started, ok): " + "; ".join(
        f"{r.scheduled_for.astimezone(clock.EAT):%H:%M} -> {r.started_at.astimezone(clock.EAT):%H:%M:%S} "
        f"{'ok' if r.ok else 'FAILED'}" for r in runs))
    gaps = [(b.scheduled_for - a.scheduled_for).total_seconds() for a, b in zip(runs, runs[1:])]
    check(len(runs) >= 2 and all(g == 60 for g in gaps) and all(r.ok for r in runs),
          f"part 1: the SMS outbox job ran in every minute of the window ({len(runs)} minutes, none missed)")
    say(f"part 1: its own Confirm (one of 1 waiting) answered after {first.seconds:.1f} s")
    check(first.status == 200 and first.seconds <= CONFIRM_LIMIT, "part 1: that Confirm within 110 s")
    say()

    # ---------------------------------------------------- part 2: 4 Confirms waiting
    until(lambda: running() == 0, PICTURE_DELAY + 60, "part 1's pictures end")
    made = []
    builders = [threading.Thread(target=lambda: made.append(new_plan())) for _ in range(4)]
    for builder in builders:
        builder.start()
    for builder in builders:
        builder.join(CLAUDE_DELAY + 60)
    assert len(made) == 4
    fifth_browser = Browser(Web)
    fifth_token = FORM_TOKEN.search(fifth_browser.request("GET", "/planner/en/")[1]).group(1)
    fifth_step1 = new_plan()                 # a fifth plan at step 1, to press Confirm on while four wait
    confirms = [Confirm(one) for one in made]
    pressed = time.monotonic()
    for confirm in confirms:
        confirm.start()

    def step2_count():
        with policy.system_scope("planner run: plans at step 2"):
            return Plan.objects.filter(state=Plan.STATE_STEP2).count()

    until(lambda: step2_count() == 5, CLAUDE_DELAY + 30, "the four Confirms reach their picture wait")
    until(lambda: running() == 3, 15, "3 of their pictures running")
    check(limits.in_use() == 4 and all(c.seconds is None for c in confirms),
          "part 2: 4 Confirm requests hold the 4 planner slots and wait for pictures")
    say(f"part 2: the four were waiting {time.monotonic() - pressed:.1f} s after their press; "
        f"pictures running {running()}, pictures wanted and waiting a call slot "
        f"{Picture.objects.filter(state=Picture.WANTED).count()}")
    for name, path, token in (("new plan (submit)", "/planner/en/submit/", fifth_token),
                              ("Confirm", "/planner/en/confirm/", fifth_step1)):
        began = time.monotonic()
        fields = {"form_token": token, **(VALUES if "submit" in path else {})}
        status, page = fifth_browser.request("POST", path, fields)
        took = time.monotonic() - began
        check(status == 200 and holds_text(page, "message_busy") and took <= PAGE_LIMIT,
              f"part 2: a fifth planner request, {name}, got the busy message (status {status}, {took:.3f} s)")
    in_part = signed_in("part 2")
    while all(c.seconds is None for c in confirms):
        pages("part 2", in_part)
        time.sleep(1)
    page_report("part 2")
    for confirm in confirms:
        confirm.join(130)
    for number, confirm in enumerate(confirms, start=1):
        check(confirm.status == 200 and confirm.seconds is not None and confirm.seconds <= CONFIRM_LIMIT
              and holds_text(confirm.page, "step2.title"),
              f"part 2: waiting Confirm {number} answered step 2 after {confirm.seconds:.1f} s from its press "
              f"(status {confirm.status})")
    check(limits.in_use() == 0, "part 2: all planner slots free afterwards")
    say()
    say("sign-ins before the pictures started, for comparison: " + ", ".join(
        f"{name} {max(seconds):.3f}" for (of, name), seconds in sorted(timings.items()) if of == "before"))
finally:
    for process in (web, worker):
        if process is not None:
            process.terminate()
    for process in (web, worker):
        if process is not None:
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
    web_log.close()
    worker_log.close()
    connections.close_all()

web_text = (work / "web.log").read_text(errors="replace")
worker_text = (work / "worker.log").read_text(errors="replace")
found = {term: len(re.findall(term, web_text + worker_text)) for term in
         ("Traceback", "WORKER TIMEOUT", "SIGKILL", "FAILED")}
say(f"web and worker output searched: {found}")
check(not any(found.values()), "no traceback, worker timeout, kill or failed job in the two processes' output")
say(f"picture requests that reached the stand-in: {worker_text.count('picture stand-in: a request arrived')}")
say(f"result: {'ALL CHECKS PASSED' if not failures else f'{len(failures)} FAILED: {failures}'}")
(HERE / "run_timed_result.txt").write_text("\n".join(report) + "\n")
print(f"process logs: {work}")
raise SystemExit(1 if failures else 0)
