"""TASK-034 (I-002, the drawing restyle): what a drawing says, read back from its SVG with no
dependency on the planner's code, so the same reading can be taken from the drawing at Base-sha
b44fb93 (recorded in `tests/fixtures/task034_base_geometry.json`) and from the drawing at the task
head. Every length is divided by the drawing's stated scale (`data-scale`, drawing units per
metre), so the restyle's bigger scale changes nothing it records. Made-up data only (CON-004)."""
import math
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
LAYOUT_CLASSES = ("ol", "dash")          # the outlines of the faces the delivered drawing draws


def _points(poly):
    return [tuple(map(float, p.split(","))) for p in poly.get("points").split()]


def _edges(points):
    return [math.dist(points[i], points[(i + 1) % len(points)]) for i in range(len(points))]


def _texts(root, drawn_only=True):
    """Every label's words as the page shows them (the fixed lines the restyle adds are not here)."""
    out = []
    for e in root.iter(f"{SVG}text"):
        if e.get("data-symbol") or e.get("data-fixed"):
            continue
        out.append(" ".join(t.strip() for t in e.itertext() if t.strip()))
    return sorted(out)


def record(svg):
    """The measured content of one drawing (a house view or a site plan) as plain data."""
    root = ET.fromstring(svg)
    scale = float(root.get("data-scale"))
    cls = lambda e: set(e.get("class", "").split())          # noqa: E731
    out = {"kind": root.get("class").split()[0], "scale": scale, "texts": _texts(root)}
    dims = {}
    for g in root.iter(f"{SVG}g"):
        if g.get("class") == "dimension":
            first = g.find(f"{SVG}line")
            length = math.dist((float(first.get("x1")), float(first.get("y1"))),
                               (float(first.get("x2")), float(first.get("y2"))))
            key = g.get("data-item") or g.get("data-side")
            dims[key] = [g.get("data-value"), length / scale]
    out["dimensions"] = dims
    if out["kind"] == "house-view":
        out["attrs"] = {k: root.get(k) for k in ("data-unit", "data-not-to-scale", "data-length-shortened",
                                                  "data-drawn-length-m", "data-door-width-m",
                                                  "data-footbath-width-m", "data-footbath-length-m")}
        if root.get("data-ridge-drawn"):          # the fallback form carries no drawn heights
            out["ridge_drawn"], out["eave_drawn"] = float(root.get("data-ridge-drawn")) / scale, float(root.get("data-eave-drawn")) / scale
        polys = {}                    # a shape drawn twice (the delivered door) is one shape: keyed by its corners
        for p in root.iter(f"{SVG}polygon"):
            if cls(p) & set(LAYOUT_CLASSES):
                polys[p.get("points")] = [round(v / scale, 3) for v in _edges(_points(p))] + (["dash"] if "dash" in cls(p) else [])
        out["polygons"] = sorted(polys.values(), key=str)
        lines = []
        for l in root.iter(f"{SVG}line"):
            if cls(l) & {"fr", "dash"}:
                length = math.dist((float(l.get("x1")), float(l.get("y1"))), (float(l.get("x2")), float(l.get("y2"))))
                lines.append([round(length / scale, 3), "dash" if "dash" in cls(l) else "fr"])
        out["lines"] = sorted(lines, key=str)
    else:
        out["attrs"] = {k: root.get(k) for k in ("data-unit", "data-overrun", "data-turned", "data-houses",
                                                  "data-extent-h-m", "data-extent-v-m")}
        rects = []
        for r in root.iter(f"{SVG}rect"):
            if r.get("class") in ("land", "house", "place", "strip"):
                rects.append([r.get("class"), r.get("data-kind"), r.get("data-x-m"), r.get("data-y-m"),
                              round(float(r.get("width")) / scale, 3), round(float(r.get("height")) / scale, 3)])
        out["rects"] = sorted(rects, key=lambda r: [str(v) for v in r])
        for g in root.iter(f"{SVG}g"):
            if g.get("class") == "scale-bar":
                line = g.find(f"{SVG}line")
                out["scale_bar"] = [g.get("data-length-m"), g.get("data-label"),
                                    round((float(line.get("x2")) - float(line.get("x1"))) / scale, 3)]
    return out


def close(a, b, tol):
    """Two recorded values equal: numbers within `tol`, lists and dicts item by item, anything else exactly."""
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) <= tol
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    return a == b
