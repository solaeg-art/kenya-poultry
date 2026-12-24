"""TASK-052 AC2, AC5 (VER-035, VER-036 browser part), AC6 weights: every planner page of made-up confirmed
plans with 0 to 3 pictures, both languages, in Chromium: no request outside the platform, every picture from
/planner/pic/, placement at 360 px, wide and print, screenshots and weights. Writes screenshots/ and
browser_result.txt; exits 1 on a failed check. Run from the repository root:

    NAKURU_ENV_FILE=... NODE_PATH=/opt/node22/lib/node_modules python docs/evidence/TASK-052/run_browser.py"""
import json
import subprocess
import tempfile
from pathlib import Path

import run_common as run

work = Path(tempfile.mkdtemp())
run.setup()

from apps.core import policy  # noqa: E402
from apps.planner import picture_loop, plans  # noqa: E402
from apps.planner.models import Picture, Plan  # noqa: E402

server, base = run.serve(work / "server.log")
FIXTURES = {"3": ("made", "made", "made"), "2": ("made", "made", "failed"), "1": ("made", "wanted", "running"),
            "0": ("failed", "failed", "failed"), "picture1-missing": ("wanted", "made", "failed")}
listing = []
try:
    picture_loop.ensure()
    for lang in ("en", "sw"):
        for name, states in FIXTURES.items():
            token = run.make_plan(base, lang)
            picture_loop.ensure()
            page = run.fetch(base, f"/planner/{lang}/confirm/", {"form_token": token})[2].decode()
            assert len(run.pictures_in(page)) == 3, "the pictures were not made"
            listing.append({"name": f"{name}-{lang}", "lang": lang, "token": token, "states": states})
    picture_loop.stop()
    with policy.system_scope("planner evidence: made-up picture states"):
        for item in listing:
            plan = Plan.objects.get(token_hash=plans.token_hash(item["token"]))
            for number, state in enumerate(item["states"], start=1):
                Picture.objects.filter(plan_id=plan.pk, number=number).exclude(state=state).update(state=state)
    step1 = [{"name": f"step1-{lang}", "lang": lang, "token": run.make_plan(base, lang), "states": None}
             for lang in ("en", "sw")]
    (work / "list.json").write_text(json.dumps(listing + step1))
    (run.HERE / "screenshots").mkdir(exist_ok=True)
    node = subprocess.run(["node", str(run.HERE / "browser.js"), base, str(work / "list.json"),
                           str(run.HERE / "screenshots"), str(work)], capture_output=True, text=True, timeout=900)
    print(node.stdout, node.stderr[-3000:])
    result = node.stdout
    weights = []
    for item in listing[:1] + listing[5:6]:
        page = run.fetch(base, f"/planner/{item['lang']}/help/", {"form_token": item["token"]})[2]
        sizes = [len(run.fetch(base, a)[2]) for a in run.pictures_in(page.decode())]
        weights.append(f"weights {item['name']}: step 2 page {len(page)} bytes without its pictures; "
                       f"pictures {sizes} bytes")
    # the printed page that carries picture 1, and the band's colour on it (background graphics off)
    for lang in ("en", "sw"):
        pdf = work / f"3-{lang}.pdf"
        pages = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout.split("\f")
        from apps.planner import wording
        start = wording.text("picture.band_not_your_size", lang)[:20]
        number = next(i for i, text in enumerate(pages, start=1) if start in text)
        out = run.HERE / "screenshots" / f"print-{lang}"
        subprocess.run(["pdftoppm", "-r", "60", "-jpeg", "-f", str(number), "-l", str(number + 1), str(pdf), str(out)],
                       check=True)
        first = pages[number - 1].strip().splitlines()[0].strip()
        weights.append(f"print {lang}: {len(pages) - 1} pages; picture 1's page is {number}, its first text: {first!r}")
    (run.HERE / "browser_result.txt").write_text(result + "\n".join(weights) + "\n")
    print("\n".join(weights))
finally:
    picture_loop.stop()
    server.terminate()
    server.wait(10)
raise SystemExit(node.returncode)
