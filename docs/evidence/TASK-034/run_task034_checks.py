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
import statistics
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
GREY_DPI = 45          # the greyscale renderings of the printed pages kept for komy (PNG)
MEASURE_DPI = 96       # the same printed pages as greyscale at 1 pixel per CSS pixel: the pixels the printed grey values are read from
MARGIN_PX = 1 / 2.54 * 96   # the 1 cm print margin in CSS px: the drawing's DOM x plus this is its x on the printed page
FIVE = ("roof", "side_wall", "end_wall", "dwarf_wall", "dwarf_wall (far)", "ground")   # the packet's five tones (the dwarf wall's two faces)
REFINE_X, REFINE_Y = 3, 24   # px: how far the offset found from the words may be moved, each way, to where each face's pixels agree best
MIN_FACE_POINTS = 8    # a face with fewer sample points cannot be read
MIN_NON_WHITE = 0.9    # the share of a drawing's sample points that must land on printed ink once aligned (a wrong alignment lands on white paper)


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


def _by_key(faces):
    out = {}
    for f in faces:
        if f["grey"] is not None:
            out.setdefault("dwarf_wall (far)" if "blkd" in (f["cls"] or "").split() else f["face"], set()).add(round(f["grey"], 2))
    return out


def pdf_text(pdf):
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    return [re.sub(r"\s+", " ", p) for p in text.split("\f")]


def read_pgm(path):
    """A binary greyscale PGM (what pdftoppm -gray writes without -png) as (width, height, [rows of grey bytes])."""
    data = Path(path).read_bytes()
    magic, size, top, body = data.split(b"\n", 3)
    assert magic == b"P5" and top == b"255", path
    width, height = map(int, size.split())
    return width, height, [body[y * width:(y + 1) * width] for y in range(height)]


def render_grey_pages(pdf, out_dir, name):
    """Every page of the printed PDF as a greyscale rendering. The PNGs at GREY_DPI are the renderings kept for komy; the same pages
    at MEASURE_DPI (PGM, 1 px = 1 CSS px) are what the printed grey values are read from. Returns {page number: PGM file}."""
    out_dir.mkdir(exist_ok=True)
    for old in list(out_dir.glob(name + "-*.png")) + list(out_dir.glob(name + "-*.pgm")):
        old.unlink()
    subprocess.run(["pdftoppm", "-gray", "-r", str(GREY_DPI), "-png", str(pdf), str(out_dir / name)], check=False, stderr=subprocess.DEVNULL)
    measure_dir = out_dir.parent / "grey_measured"
    measure_dir.mkdir(exist_ok=True)
    for old in measure_dir.glob(name + "-*.pgm"):
        old.unlink()
    subprocess.run(["pdftoppm", "-gray", "-r", str(MEASURE_DPI), str(pdf), str(measure_dir / name)], check=False, stderr=subprocess.DEVNULL)
    pages = {}
    for f in measure_dir.glob(name + "-*.pgm"):
        m = re.fullmatch(re.escape(name) + r"-(\d+)\.pgm", f.name)
        if m:
            pages[int(m.group(1))] = f
    return pages


def pdf_words(pdf):
    """{page number: [(word, x px, y px)]}: every word of the printed PDF with the top left of its box in CSS px (pdftotext -bbox, points x 96/72)."""
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True).stdout
    pages = {}
    for number, page in enumerate(xml.split("<page ")[1:], start=1):
        pages[number] = [(m.group(3), float(m.group(1)) * 96 / 72, float(m.group(2)) * 96 / 72)
                         for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">([^<]*)</word>', page)]
    return pages


def align(words, printed_words):
    """Where a house view's words (DOM boxes) sit on the printed pages: the page and the vertical offset most of them agree on
    (the horizontal offset is the 1 cm margin; the words' x must agree to 2 px). Returns (page, dy, votes) or None."""
    votes = {}
    for word in words:
        for number, listed in printed_words.items():
            for text, x, y in listed:
                if text == word["w"] and abs(x - (word["l"] + MARGIN_PX)) <= 2:
                    votes.setdefault((number, round((y - word["t"]) / 2)), []).append(y - word["t"])
    if not votes:
        return None
    (number, _), found = max(votes.items(), key=lambda kv: len(kv[1]))
    return number, statistics.median(found), len(found)


def printed_greys(sampled, pdf_words_by_page, pages):
    """The printed grey value (0 to 100, from the greyscale rendering of the printed page, MEASURE_DPI) of each face of one house view,
    read at the points the browser probed inside each face (measure.js sampleFaces). The page and the vertical offset the view sits at
    come from its words in the printed PDF (align); the check that its points land on printed ink guards the alignment.
    Returns (by face key, share on ink, page, votes) or None."""
    flat = [(f, q) for f in sampled["faces"] for q in f["pts"]]
    where = align(sampled["words"], pdf_words_by_page)
    if not flat or where is None:
        return None
    number, dy, votes = where
    w, h, rows = pages[number]
    # the words fix the page and roughly the offset; the offset is then refined (up to REFINE_X and REFINE_Y px each way) to where each face's pixels are
    # most alike (the least squared deviation from the face's own mean), since a face probed a few pixels off lands on its neighbour's outline
    pool = [(f, q) for f in sampled["faces"] for q in f["pts"][::max(1, len(f["pts"]) // 300)]]

    def spread(shift_x, shift_y):
        groups, total = {}, 0.0
        for index, (face, (x, y)) in enumerate(pool):
            py, px = int((y + dy + shift_y) * MEASURE_DPI / 96), int((x + MARGIN_PX + shift_x) * MEASURE_DPI / 96)
            if 0 <= px < w and 0 <= py < h:
                groups.setdefault(id(face), []).append(rows[py][px])
        for values in groups.values():
            mean = sum(values) / len(values)
            total += sum((v - mean) ** 2 for v in values)
        return total

    shift_x, shift_y = min(((a, b) for a in range(-REFINE_X, REFINE_X + 1) for b in range(-REFINE_Y, REFINE_Y + 1)), key=lambda c: spread(*c))
    dy += shift_y
    by, on_ink, count = {}, 0, 0
    for face, (x, y) in flat:
        px, py = int((x + MARGIN_PX + shift_x) * MEASURE_DPI / 96), int((y + dy) * MEASURE_DPI / 96)
        count += 1
        if not (0 <= px < w and 0 <= py < h):
            continue
        value = rows[py][px]
        on_ink += value < 253
        key = "dwarf_wall (far)" if "blkd" in (face["cls"] or "").split() else face["face"]
        by.setdefault(key, []).append(value / 255 * 100)
    return {k: {"mean": statistics.fmean(v), "median": statistics.median(v), "n": len(v)} for k, v in by.items()}, on_ink / count, number, votes, (shift_x, shift_y)


def check_item(item, m, failures, rows, tiles, symbol_sizes, inks, printed_rows):
    """Every check of one fixture. (xiv)'s width check is a BOX check (the SVG element's box against the content width); the painted
    drawing's width is measured apart as the named ink figure (`inks`, report.txt) and is not gated. The printed grey values (ix)
    are read from the printed greyscale rendering and gated at GREY_GAP; the base-tone values are reported beside them."""
    name, lang = item["name"], item["lang"]
    grey_pages = {n: read_pgm(f) for n, f in render_grey_pages(Path(m["pdf"]), OUT / "grey", name).items()}
    words_by_page = pdf_words(m["pdf"])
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
                fail(f"{tag}: (xiv) box check: the SVG box spans {d['width']:.1f} px of {data['figsWidth']:.1f}")
            inks.append({"name": name, "media": media, "kind": d["kind"], "box": d["width"] / data["figsWidth"],
                         "viewBox": d["viewBoxWidth"] / data["figsWidth"], "ink": d["inkWidth"] / data["figsWidth"]})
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
                printed = None
                if media == "print":
                    index = sum(1 for e in data["drawings"][:n] if e["kind"] == "house-view")
                    got = printed_greys(m["printSamples"][index], words_by_page, grey_pages)
                    if got is None:
                        fail(f"{tag}: no face could be sampled in the printed page")
                    else:
                        printed, share, page_no, votes, shifts = got
                        thin = {k: printed[k]["n"] if k in printed else 0 for k in five if k not in printed or printed[k]["n"] < MIN_FACE_POINTS}
                        if share < MIN_NON_WHITE:
                            fail(f"{tag}: only {share:.2f} of the sample points land on printed ink (page {page_no}): not aligned")
                        if thin:             # the faces this view draws solid (a no-source part has none): each must have printed pixels to read
                            fail(f"{tag}: a face has too few printed pixels to read: {thin}")
                        pk = {k: v["mean"] for k, v in printed.items() if k in FIVE}
                        pn = sorted(pk)
                        for a in range(len(pn)):
                            for b in range(a + 1, len(pn)):
                                if {pn[a], pn[b]} == {"dwarf_wall", "dwarf_wall (far)"}:
                                    continue
                                if abs(pk[pn[a]] - pk[pn[b]]) < GREY_GAP:
                                    fail(f"{tag}: PRINTED grey values of {pn[a]} and {pn[b]} differ by {abs(pk[pn[a]] - pk[pn[b]]):.1f}")
                        printed_rows.append({"name": name, "page": page_no, "alignVotes": votes, "refinedBy": shifts, "onInk": round(share, 3), "base": {k: round(min(v), 1) for k, v in grey.items() if k in FIVE},
                                             "printed": {k: round(v["mean"], 1) for k, v in sorted(printed.items()) if k in FIVE},
                                             "printedMedian": {k: round(v["median"], 1) for k, v in sorted(printed.items()) if k in FIVE},
                                             "points": {k: v["n"] for k, v in sorted(printed.items()) if k in FIVE}})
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
    failures, rows, tiles, symbol_sizes, first_pages, inks, printed_rows = [], [], {}, {}, {}, [], []
    for item, m in zip(listing, measured):
        first_pages[item["name"]] = check_item(item, m, failures, rows, tiles, symbol_sizes, inks, printed_rows)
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
    per = []
    for item, m in zip(listing, measured):
        for media in ("screen", "print"):
            for n, d in enumerate(m[media]["drawings"]):
                per.append({"fixture": item["name"], "media": media, "drawing": n, "kind": d["kind"], "box_width": round(d["width"], 2),
                            "figs_width": round(m[media]["figsWidth"], 2), "scale": round(d["scale"], 4), "min_label_px": round(d["minLabelPx"], 2),
                            "outline_min_px": d["outlineMinPx"] and round(d["outlineMinPx"], 2), "timber_min_px": d["timberMinPx"] and round(d["timberMinPx"], 2),
                            "faces": d["faceCount"], "faces_hidden": sum(1 for f in d["faces"] if f["hidden"]), "control_hidden": d["controlHidden"],
                            "overlaps": len(d["overlaps"]), "clipped": len(d["clipped"]), "leader_in_label": len(d["leaderInText"]),
                            "symbol_clash": len(d["symbolClash"]), "ink_width": round(d["inkWidth"], 2),
                            "ink_over_content_width": round(d["inkWidth"] / m[media]["figsWidth"], 3),
                            "grey_base": {k: round(min(v), 1) for k, v in _by_key(d["faces"]).items()}})
    (OUT / "measurements.json").write_text(json.dumps(per, indent=0))
    (OUT / "results.json").write_text(json.dumps({"failures": failures, "tiles": {k: sorted(v) for k, v in tiles.items()},
                                                  "symbol_sizes": {k: sorted(v) for k, v in symbol_sizes.items()}, "rows": rows,
                                                  "ink": inks, "printed_grey": printed_rows}, default=str))
    lines = [f"fixtures measured: {len(listing)} ({sum(1 for i in listing if i['kind'] == 'page')} pages, "
             f"{sum(1 for i in listing if i['kind'] == 'sample')} drawing samples); drawings in them: {len(fixtures.drawings())}",
             f"house-view rows: {len(rows)}; failures: {len(failures)}", f"pattern tiles: {sorted((k, sorted(v)) for k, v in tiles.items())}",
             f"symbol drawn sizes (drawing units): {sorted((k, sorted(v)) for k, v in symbol_sizes.items())}"]
    # the ink figure: how much of the content width the painted drawing spans (a named figure; (xiv)'s print check above is a BOX check)
    for media in ("screen", "print"):
        for kind in ("house-view", "site-plan"):
            sel = [i for i in inks if i["media"] == media and i["kind"] == kind]
            if sel:
                span = lambda key: f"{min(i[key] for i in sel):.3f} to {max(i[key] for i in sel):.3f}"      # noqa: E731
                lines.append(f"{media} {kind} ({len(sel)}): SVG box / content width {span('box')}; viewBox as drawn / content width {span('viewBox')}; "
                             f"ink width / content width {span('ink')}")
    if printed_rows:
        keys = sorted({k for r in printed_rows for k in r["printed"]})
        for k in keys:
            vals = [r["printed"][k] for r in printed_rows if k in r["printed"]]
            base = [r["base"][k] for r in printed_rows if k in r["base"]]
            lines.append(f"printed grey {k}: {min(vals):.1f} to {max(vals):.1f} (base tone {min(base):.1f} to {max(base):.1f}), {len(vals)} printed views")
        gaps = []
        for r in printed_rows:
            ks = sorted(r["printed"])
            for a in range(len(ks)):
                for b in range(a + 1, len(ks)):
                    if {ks[a], ks[b]} != {"dwarf_wall", "dwarf_wall (far)"}:
                        gaps.append((abs(r["printed"][ks[a]] - r["printed"][ks[b]]), r["name"], ks[a], ks[b]))
        lines.append(f"printed grey, nearest pair over all views: {min(gaps)[0]:.1f} ({min(gaps)[1:]}); threshold {GREY_GAP}")
    lines += ["FAIL " + f for f in failures[:400]]
    (OUT / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4 + 40 + 12]))
    sys.exit(1 if failures else 0)


main()
