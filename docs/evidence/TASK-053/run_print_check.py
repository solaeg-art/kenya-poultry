"""TASK-053 stand-alone print measurement (AC1 to AC3). Renders step 2 pages (made-up data), prints each to
A4 PDF in Chromium with 1 cm margins, and measures: (a) element rectangles in the print layout at the
printable width (19 cm = 718 px, the layout frame's right edge), (b) the PDF itself: rightmost text (pdftotext -bbox) and rightmost ink pixel
(pdftoppm), against the right margin. Not a pytest test (CI has no Chromium). Run from the repo root:
    NAKURU_ENV_FILE=... python docs/evidence/TASK-053/run_print_check.py [outdir]"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
import django
django.setup()
from tests import planner_task029_fixtures as t29
from tests import planner_house_parts_fixtures as hp
from tests.planner_plan_fixtures import BASE
from apps.planner import views

import psycopg
from django.conf import settings
from django.test import Client
from django.test.utils import setup_databases, setup_test_environment, teardown_databases


def boot():
    """Throwaway test databases (as docs/evidence/TASK-031/_harness.py does); made-up data only."""
    for key in ("NAKURU_PLANNER_PUBLIC", "PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY",
                "NAKURU_PLANNER_STANDIN_MODE", "NAKURU_PLANNER_STANDIN_SEED"):
        os.environ.pop(key, None)
    setup_test_environment()
    cfg = settings.LEDGER
    admin = psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=cfg["OWNER_USER"],
                            password=cfg["OWNER_PASSWORD"], autocommit=True)
    for name in (cfg["PRIMARY_DB"], cfg["COPY_DB"]):
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()
    config = setup_databases(verbosity=0, interactive=False)
    settings.PLANNER_PUBLIC = True
    return config


def real_page(lang, values):
    """The step 2 page exactly as Confirm serves it (the test client, the real views, the stand-in reply)."""
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"',
                      Client().get(f"/planner/{lang}/").content.decode()).group(1)
    assert Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token}).status_code == 200
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


HERE = Path(__file__).resolve().parent
CONTROL = os.environ.get("CONTROL_WITHOUT_LINK_RULE") == "1"
control = None
if CONTROL:       # a control: the page's own template with the one rule `a.private{overflow-wrap:anywhere}` taken out
    source = (ROOT / "templates/planner/step2.html").read_text(encoding="utf-8")
    assert "a.private{overflow-wrap:anywhere}\n" in source
    control = ROOT / "templates/planner/step2_control_tmp.html"
    control.write_text(source.replace("a.private{overflow-wrap:anywhere}\n", ""), encoding="utf-8")
    views.STEP2_TEMPLATE = "planner/step2_control_tmp.html"
try:   # the temporary control template is always removed, even if the browser run fails
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "pdf"
    NODE_PATH = "/opt/node22/lib/node_modules"
    tmp = Path(tempfile.mkdtemp())
    tmp.mkdir(exist_ok=True)
    config = boot()
    wide = {**BASE, "length": "80", "width": "40"}
    cases = [("short_single_metres", t29.LAND_SHORT["short_single_metres"], None),
             ("three_types", t29.FITTING["three_types"], None),
             ("fixture_ii_9m", wide, hp.version(tmp / "f9", hp.fixture_two("9", "4.0"), house_width=("layers", "9")))]
    for name in ("fr002_example", "layers_and_broilers", "feet_answer", "wide_house"):
        cases.append((name, t29.FITTING[name], None))
    for name in ("short_single_feet", "short_mix_metres", "short_land_and_money"):
        cases.append((name, t29.LAND_SHORT[name], None))
    cases.append(("large_flock", t29.LARGE_FLOCK["large_flock"], None))
    items = []
    for case in cases:
        name, values = case[0], case[1]
        directory = case[2]
        s2 = t29.outputs(values, directory)
        for lang in ("en", "sw"):
            # the 9 m fixture needs a test-only table folder, so it is shown as the partial page
            page = t29.partial_page(s2, lang) if directory else real_page(lang, values)
            items.append({"name": f"{name}-{lang}", "html": page})
    (tmp / "list.json").write_text(json.dumps(items))
    env = {**os.environ, "NODE_PATH": NODE_PATH}
    run = subprocess.run(["node", str(HERE / "measure_print.js"), str(tmp / "list.json"), str(tmp / "r.json"), str(out)],
                         capture_output=True, text=True, env=env)
    if run.returncode:
        sys.exit(run.stderr[-2000:])
    report = json.loads((tmp / "r.json").read_text())
    PAGE_W, MARGIN = 793.7, 37.8          # CSS px; 1 px = 0.75 pt
    LAYOUT_W = 718                         # print-layout frame: its right edge is the 19 cm printable width
    limit_pt = (PAGE_W - MARGIN) * 0.75    # PDF frame (from the paper's left edge): 566.9 pt
    def ppm_right_ink(pdf, dpi=72):
        subprocess.run(["pdftoppm", "-r", str(dpi), str(pdf), str(tmp / "pg")], check=True)
        best = 0
        for f in sorted(tmp.glob("pg-*.ppm")):
            data = f.read_bytes()
            m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", data)
            w, h = int(m[1]), int(m[2]); px = data[m.end():]
            for y in range(h):
                row = px[y * w * 3:(y + 1) * w * 3]
                for x in range(w - 1, -1, -1):
                    if row[x * 3:x * 3 + 3] != b"\xff\xff\xff":
                        best = max(best, x + 1); break
            f.unlink()
        return best
    lines, bad = [], 0
    for e in report:
        over = [b for b in e["boxes"] if b["right"] > LAYOUT_W + 0.5]
        bbox = subprocess.run(["pdftotext", "-bbox", e["pdf"], "-"], capture_output=True, text=True).stdout
        text_right = max([float(x) for x in re.findall(r'xMax="([\d.]+)"', bbox)] or [0])
        ink = ppm_right_ink(e["pdf"])
        pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", e["pdf"]], capture_output=True, text=True).stdout)[1])
        widest = max(b["right"] for b in e["boxes"])
        alltext = re.sub(r"\s+", " ", subprocess.run(["pdftotext", e["pdf"], "-"], capture_output=True, text=True).stdout)
        boxes = [b for b in e["boxes"] if b["sel"] != ".drawing svg" and b["text"]]
        missing = [b["text"][:50] for b in boxes if b["sel"] in ("p.note", ".flag", ".top") and b["text"] not in alltext]
        labels = e["labels"]
        squashed = re.sub(r"\s+", "", alltext)   # a label's lines are separate tspans: compare with whitespace removed
        missing_labels = [t[:30] for t in labels if re.sub(r"\s+", "", t) not in squashed]
        e["boxes_checked"] = sum(1 for b in boxes if b["sel"] in ("p.note", ".flag", ".top"))
        ok = not missing and not missing_labels and not over and text_right <= limit_pt + 0.5 and ink <= limit_pt + 1.5
        bad += not ok
        lines.append(f'{e["name"]:34} pages={pages} sheet.right={e["sheet"]["right"]:.1f}px widest_box.right={widest:.1f}px '
                     f'(layout limit {LAYOUT_W}) boxes={e["boxes_checked"]} boxes_over={len(over)} text_missing={len(missing)} labels={len(labels)} labels_missing={len(missing_labels)} pdf_text_right={text_right:.1f}pt pdf_ink_right={ink}pt '
                     f'(pdf limit {limit_pt:.1f}) {"OK" if ok else "OVER"}')
    print("\n".join(lines))
    teardown_databases(config, verbosity=0)
    print("RESULT:", "all inside the page" if not bad else f"{bad} page(s) run past the right margin")
finally:
    if control is not None:
        control.unlink(missing_ok=True)
