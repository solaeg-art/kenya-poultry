"""TASK-034 stand-alone browser measurement driver (AC2, AC3, AC4, AC5). Not a pytest test (CI has no Chromium).
Takes every made-up drawing fixture of tests/planner_task034_fixtures.py (every plan page in English and Swahili, and every
drawing sample), measures each in Chromium through Playwright at 360 px and in print media at A4 with 1 cm margins
(measure.js), prints each to an A4 PDF and reads it back (pdftotext), and evaluates every must-pass check. The run FAILS
(exit 1) if any check fails on any fixture or if the suite holds a fixture it did not measure. Run from the repo root:

    NAKURU_ENV_FILE=... NODE_PATH=/opt/node22/lib/node_modules python docs/evidence/TASK-034/run_task034_checks.py OUTDIR

OUTDIR gets results.json, report.txt, shots/ (a JPEG of each fixture's drawing block at 360 px), pdf/ (each printed A4 PDF)
and grey/ (a greyscale rendering of each printed drawing). Made-up data only (CON-004)."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
import django  # noqa: E402

django.setup()
from apps.planner import house_view, site_plan, step2_wording, wording  # noqa: E402
from tests import planner_task034_fixtures as fixtures  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "run"
STYLE = re.search(r"<style>(.*?)</style>", (ROOT / "templates/planner/step2.html").read_text(encoding="utf-8"), re.S).group(1)
GREY_GAP = 10          # the packet's threshold: five grey values at least 10 apart on a 0 to 100 scale
MIN_LABEL = 13         # px (measured values are compared to within 0.01 px: the scale the drawing is shown at is a float, 12.9999 is 13)
MIN_OUTLINE, MIN_TIMBER = 2, 3


def wrap(drawing):
    """A drawing sample that has no page of its own, laid out by the step 2 page's own stylesheet and drawing block."""
    lang = drawing["lang"]
    cell = (f'<div class="site">{drawing["svg"]}</div>' if drawing["kind"] == "site-plan"
            else f'<div class="view"><h3>{wording.text("drawing.house_title", lang)}</h3>{drawing["svg"]}</div>')
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<style>{STYLE}</style></head><body><main><div class="sheet"><div class="rest"><section class="drawing">'
            f'<h2>{wording.text("drawing.heading", lang)}</h2><p class="build-from">{wording.text("drawing.build_from", lang)}</p>'
            f'<p class="note">{wording.text("warning", lang)}</p><p class="note">{wording.text("structure_note", lang)}</p>'
            f'<p class="note">{wording.text("county_note", lang)}</p><div class="figs">{cell}</div></section></div></div></main></body></html>')


def items():
    out = [{"name": p["name"], "kind": "page", "lang": p["lang"], "html": p["html"], "top": p["top"], "plan": p["plan"]}
           for p in fixtures.pages()]
    for d in fixtures.drawings():
        if d["plan"] is None:                      # a drawing sample of its own (the pages' drawings are measured in their pages)
            out.append({"name": d["name"], "kind": "sample", "lang": d["lang"], "html": wrap(d), "top": [], "plan": None,
                        "drawing_kind": d["kind"], "svg": d["svg"]})
    return out


def run_node(listing, out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "list.json").write_text(json.dumps([{k: v for k, v in i.items() if k in ("name", "html", "kind", "lang")} for i in listing]))
    result = subprocess.run(["node", str(HERE / "measure.js"), str(out / "list.json"), str(out / "measure.json"), str(out / "shots"),
                             str(out / "pdf")], capture_output=True, text=True, timeout=3000)
    if result.returncode:
        sys.exit(result.stderr[-3000:])
    return json.loads((out / "measure.json").read_text())


def pdf_text(pdf):
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    return [re.sub(r"\s+", " ", p) for p in text.split("\f")]


def check_item(item, m, failures, rows, tiles, symbol_sizes):
    name, lang = item["name"], item["lang"]
    fail = lambda why: failures.append(f"{name}: {why}")    # noqa: E731
    for media in ("screen", "print"):
        data = m[media]
        if not data["drawings"]:
            fail(f"{media}: no drawing found")
        if media == "screen" and data["scrollWidth"] > 360:
            fail(f"screen: sideways scroll ({data['scrollWidth']} px)")
        for n, d in enumerate(data["drawings"]):
            tag = f"{media} drawing {n} ({d['kind']})"
            if d["overlaps"] or d["clipped"] or d["leaderInText"]:
                fail(f"{tag}: overlaps {d['overlaps']} clipped {d['clipped']} leader ends in a label {d['leaderInText']}")
            if d["minLabelPx"] < MIN_LABEL - 0.01:
                fail(f"{tag}: a label is {d['minLabelPx']:.2f} px high (< {MIN_LABEL})")
            if d["width"] < data["figsWidth"] - 0.5 and d["kind"] == "house-view":
                fail(f"{tag}: the drawing spans {d['width']:.1f} px of {data['figsWidth']:.1f}")
            if d["faceCount"] == 0:
                fail(f"{tag}: no solid face found")
            if any(f["hidden"] or f["tone"] is None for f in d["faces"]):
                fail(f"{tag}: a face fill is none or transparent: {[f for f in d['faces'] if f['hidden'] or f['tone'] is None]}")
            if d["kind"] == "house-view":
                ol_faces = d["controlHidden"]
                if ol_faces == 0:
                    fail(f"{tag}: the control run (.ol fill none) hid no face, so the fill check is not proven")
                if any(p["weights"] and min(p["weights"]) < 700 for p in d["partNames"]):
                    fail(f"{tag}: a part name is not bold")
                if d["outlineMinPx"] is not None and d["outlineMinPx"] < MIN_OUTLINE - 0.01:
                    fail(f"{tag}: a face outline is {d['outlineMinPx']:.2f} px")
                if d["timberMinPx"] is not None and d["timberMinPx"] < MIN_TIMBER - 0.01:
                    fail(f"{tag}: a timber line is {d['timberMinPx']:.2f} px")
                if d["symbolClash"]:
                    fail(f"{tag}: symbols overlap {d['symbolClash']}")
                if len(d["symbols"]) != 2 or any(s["hasText"] or s["hasLine"] for s in d["symbols"]):
                    fail(f"{tag}: symbols wrong {[(s['symbol'], s['hasText'], s['hasLine']) for s in d['symbols']]}")
                for s in d["symbols"]:
                    symbol_sizes.setdefault(s["symbol"], set()).add((round(s["w"] / d["scale"], 2), round(s["h"] / d["scale"], 2)))
                grey = {}
                for f in d["faces"]:
                    key = "dwarf_wall (far)" if "blkd" in (f["cls"] or "").split() else f["face"]
                    grey.setdefault(key, set()).add(round(f["grey"], 2))
                five = {k: min(v) for k, v in grey.items() if k in ("roof", "side_wall", "end_wall", "dwarf_wall", "dwarf_wall (far)", "ground")}
                names = sorted(five)
                for a in range(len(names)):
                    for b in range(a + 1, len(names)):
                        if {names[a], names[b]} == {"dwarf_wall", "dwarf_wall (far)"}:
                            continue            # the lit and the far face of one wall
                        if abs(five[names[a]] - five[names[b]]) < GREY_GAP:
                            fail(f"{tag}: grey values of {names[a]} and {names[b]} differ by {abs(five[names[a]] - five[names[b]]):.1f}")
                rows.append((name, media, d["kind"], round(d["width"], 1), round(d["scale"], 3), round(d["minLabelPx"], 2),
                             round(d["outlineMinPx"], 2) if d["outlineMinPx"] else None, round(d["timberMinPx"], 2) if d["timberMinPx"] else None,
                             d["controlHidden"], {k: round(min(v), 1) for k, v in sorted(grey.items())}))
            for t in d["patternTiles"]:
                tiles.setdefault(t[0], set()).add((t[1], t[2]))
            if any(c != "rgb(0, 0, 0)|rgb(255, 255, 255)" for c in d["labelColour"]) and media == "print":
                fail(f"{tag}: a label is not black on a white halo: {d['labelColour']}")
            for s in d["setters"]:
                if s["onLabels"] or ".ol" in s["selector"].split(","):
                    fail(f"{tag}: a style rule sets a fill on a label or outline: {s}")
    pp = m["printPage"]
    if pp["scrollWidth"] > 719:
        fail(f"print: scroll width {pp['scrollWidth']}")
    for b in pp["boxes"]:
        if b["right"] > pp["sheetRight"] + 0.5:
            fail(f"print: {b['sel']} reaches {b['right']:.1f} past the printable width {pp['sheetRight']:.1f}")
    if pp["ink"] != "rgb(0, 0, 0)" or not pp["svgText"].startswith("rgb(0, 0, 0)") or pp["dim"] != "rgb(0, 0, 0)" or not pp["dashed"]:
        fail(f"print: not black on white or a dashed part not dashed: {pp}")
    if item["kind"] == "page" and "fixture" in item["name"] and pp["dashCount"] == 0:
        fail("print: a no-source page has no dashed part")
    # the printed PDF: the drawing starts its own page with its fixed texts (and the top line in case 3)
    pages = pdf_text(m["pdf"])
    mine = [p for p in pages if wording.text("drawing.build_from", lang) in p]
    if len(mine) != 1:
        fail(f"pdf: {len(mine)} pages carry the build-from line")
    else:
        for key in ("warning", "structure_note", "county_note"):
            if re.sub(r"\s+", " ", wording.text(key, lang)) not in mine[0]:
                fail(f"pdf: the drawing page lacks {key}")
        if wording.text("step2.materials_heading", lang) in mine[0] or wording.text("step2.setup_heading", lang) in mine[0]:
            fail("pdf: the drawing page carries another section")
        if item.get("top") and not any(re.sub(r"\s+", " ", t) in mine[0] for t in item["top"]):
            fail("pdf: the case 3 top line is not on the drawing page")
        if item["kind"] == "page" and "short_single" in item["name"] and wording.text("drawing.land_short", lang) not in mine[0]:
            fail("pdf: the land-short drawing line is not on the drawing page")
    return mine and pages.index(mine[0]) + 1


def main():
    listing = items()
    measured = run_node(listing, OUT)
    assert [e["name"] for e in measured] == [i["name"] for i in listing]
    failures, rows, tiles, symbol_sizes, first_pages = [], [], {}, {}, {}
    for item, m in zip(listing, measured):
        first_pages[item["name"]] = check_item(item, m, failures, rows, tiles, symbol_sizes)
    # the closing guards: every drawing the suite holds was measured; one tile size and one symbol size everywhere
    measured_names = {i["name"] for i in listing}
    for d in fixtures.drawings():
        mine = d["name"] if d["plan"] is None else next(i["name"] for i in listing if d["name"].startswith(i["name"] + "-"))
        if mine not in measured_names:
            failures.append(f"UNMEASURED fixture: {d['name']}")
    for kind, sizes in tiles.items():
        if len(sizes) != 1:
            failures.append(f"pattern {kind} has {len(sizes)} tile sizes: {sorted(sizes)}")
    for symbol, sizes in symbol_sizes.items():
        if len(sizes) != 1:
            failures.append(f"symbol {symbol} has {len(sizes)} drawn sizes: {sorted(sizes)}")
    # greyscale renderings of each printed drawing page
    (OUT / "grey").mkdir(exist_ok=True)
    for item in listing:
        page = first_pages[item["name"]]
        if page:
            subprocess.run(["pdftoppm", "-gray", "-r", "45", "-png", "-f", str(page), "-l", str(page), str(OUT / "pdf" / (item["name"] + ".pdf")),
                            str(OUT / "grey" / item["name"])], check=False)
    (OUT / "results.json").write_text(json.dumps({"failures": failures, "tiles": {k: sorted(v) for k, v in tiles.items()},
                                                  "symbol_sizes": {k: sorted(v) for k, v in symbol_sizes.items()}, "rows": rows}, default=str))
    lines = [f"fixtures measured: {len(listing)} ({sum(1 for i in listing if i['kind'] == 'page')} pages, "
             f"{sum(1 for i in listing if i['kind'] == 'sample')} drawing samples); drawings in them: {len(fixtures.drawings())}",
             f"house-view rows: {len(rows)}; failures: {len(failures)}", f"pattern tiles: {sorted((k, sorted(v)) for k, v in tiles.items())}",
             f"symbol drawn sizes (drawing units): {sorted((k, sorted(v)) for k, v in symbol_sizes.items())}"]
    lines += ["FAIL " + f for f in failures[:400]]
    (OUT / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4 + 40]))
    sys.exit(1 if failures else 0)


main()
