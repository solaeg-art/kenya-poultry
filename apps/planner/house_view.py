"""The labelled 3D-style house drawing (I-002 TASK-025, SPIKE-010, ADR-011).

One isometric inline SVG of one house design, drawn from the plan's stored
engine outputs only: the type's `house_parts` entry (the seven overall part
sizes, in metres, or the text "no source") and the length and width of the
house being drawn. The drawing reads no table, takes no example size and has
no input for a beam or post size, post spacing, foundation depth or roof
strength (ADR-011 (1), Q-122): nothing structural can be drawn or labelled
(BR-003). Nothing is copied from any reference image (CON-005). Inline SVG
with no outside resource, no image and no font file (ADR-011 (5)); light
for phone data (NFR-001). It is reached only from the step 2 page's drawing
block (TASK-029), never from an address of its own. Its style is scoped to
its own svg (`svg.house-view`) and its pattern id can be made unique
(`uid`), so several views sit in one HTML page without restyling it.

What is drawn: the roof, ridge, frame, mesh walls, dwarf wall (the low wall
under the mesh), mesh door and footbath, each named with a leader line, and
seven size labels with a dimension line each: eave height, ridge height,
dwarf-wall height, door width, door height, footbath length and footbath
width. Every drawn height is its stored value times the one drawing scale
(the root's `data-scale`, drawing units per metre); every size label is the
stored value in the farmer's unit (metres, or feet with one decimal). The
house length is not a labelled size, so a long house is drawn no longer than
`MAX_LENGTH_RATIO` times its width to keep the sizes legible at 360 pixels,
and a note beside the length axis then gives the real length.

A part stored as "no source" follows ADR-011 (3a): a plain dashed outline,
no fill, every dependent edge dashed, no dimension line, no number, labelled
with the part's name and the wording entry `drawing.part_not_to_scale`; its
drawn extent is the fixed placeholder (`fit_tables.placeholders` for the
four heights; door width 0.25 W, footbath width 0.25 W and footbath
length 0.15 W for the rest). Any of the seven parts may be "no
source": a ridge (the roof and the gable's edges depend on it); an eave (the
roof, the mesh walls, the gable and every edge at or above the eave line, the
upper part of each corner upright and the eave rails); a dwarf wall (itself
and the mesh walls above it); a door height or width (the door); a footbath
length or width (the footbath). Each is labelled with its part name and the
not-to-scale line, and has no dimension line and no size.

`fallback=True` draws the fallback of ADR-011 (6): fewer labels on the view
(a numbered marker for each part) and a callout list of the parts and their
sizes under it.
"""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from xml.sax.saxutils import escape

from apps.planner import wording
from apps.planner.fit_tables import NO_SOURCE, PART_ITEMS, placeholders

WIDTH = 360                    # the viewBox width (drawing units = CSS pixels at 360)
COLUMN = 84                    # a label column's width
FONT = 10                      # label font size
LINE = 12                      # label line height
CHAR = 0.6 * FONT              # estimated width of one label character
GAP = 7                        # space between two labels in a column
PAD = 12                       # space around the house
MAX_LENGTH_RATIO = Decimal("1.5")   # a drawn house is at most this many widths long
FOOT_GAP = Decimal("0.3")      # metres between the door and the footbath
DIM_STEP = 9                   # drawing units between the stacked height dimension lines
C = 0.8660254037844386         # isometric: cos 30 degrees
S = 0.5                        # isometric: sin 30 degrees

# Wording keys: the part names, then the size labels (and the not-to-scale line).
EAVE_PART_KEY = "drawing.part_eave"   # the name of a "no source" eave (it has no size label)
PART_KEYS = {"roof": "drawing.part_roof", "ridge": "drawing.part_ridge",
             "frame": "drawing.part_frame", "mesh_walls": "drawing.part_mesh_walls",
             "dwarf_wall": "drawing.part_dwarf_wall", "mesh_door": "drawing.part_mesh_door",
             "footbath": "drawing.part_footbath"}
SIZE_KEYS = {"eave_height_m": "drawing.size_eave_height", "ridge_height_m": "drawing.size_ridge_height",
             "dwarfwall_height_m": "drawing.size_dwarf_wall_height",
             "door_width_m": "drawing.size_door_width", "door_height_m": "drawing.size_door_height",
             "footbath_length_m": "drawing.size_footbath_length",
             "footbath_width_m": "drawing.size_footbath_width"}
NOT_TO_SCALE_KEY = "drawing.part_not_to_scale"
TITLE_KEY = "drawing.house_title"
LIST_HEADING_KEY = "drawing.callout_heading"
SHORTENED_KEY = "drawing.length_shortened"   # slot [length]: the real length in the farmer's unit
METRE_PER_FOOT = Fraction(3048, 10000)

SCOPE = "svg.house-view "    # every rule below is scoped to this drawing's own svg
STYLE = (
    "text{font:%dpx sans-serif;fill:#1d2b24}.nm{font-weight:bold}.nts{font-style:italic}"
    ".ol{fill:none;stroke:#26352c;stroke-width:1.2;stroke-linejoin:round}"
    ".fr{fill:none;stroke:#26352c;stroke-width:2.4;stroke-linecap:round}"
    ".dim{fill:none;stroke:#a23a12;stroke-width:1}.ext{fill:none;stroke:#a23a12;"
    "stroke-width:.6;stroke-dasharray:1.5 2}.ld,.ln{fill:none;stroke:#6b7a72;stroke-width:.6}.note{font-style:italic}"
    ".dash{fill:none;stroke:#26352c;stroke-width:1.4;stroke-dasharray:5 3}"
    ".mk{fill:#fff;stroke:#26352c;stroke-width:.8}.mkt{text-anchor:middle;font-weight:bold}"
    % FONT)


def scoped(css, scope):
    """Every selector of `css` (rules like `a,b{...}`) prefixed with `scope`, so the
    rules reach only the drawing's own svg when it sits inside an HTML page."""
    out = []
    for rule in css.split("}"):
        if rule:
            selectors, body = rule.split("{", 1)
            out.append(",".join(scope + sel for sel in selectors.split(",")) + "{" + body + "}")
    return "".join(out)


STYLE = scoped(STYLE, SCOPE)


def _part_key(item):
    return EAVE_PART_KEY if item == "eave" else PART_KEYS[item]


def _text(key, lang):
    return wording.text(key, lang)


def display(metres, unit):
    """One stored size in the farmer's unit: feet with one decimal; metres
    with one decimal (ADR-017 (12): one decimal for metres and feet)."""
    if unit == "feet":
        feet = (Fraction(metres) / METRE_PER_FOOT)
        value = Decimal(feet.numerator) / Decimal(feet.denominator)
        return f"{value.quantize(Decimal('0.1'), ROUND_HALF_UP)} ft"
    exact = Fraction(metres)
    return f"{(Decimal(exact.numerator) / Decimal(exact.denominator)).quantize(Decimal('0.1'), ROUND_HALF_UP)} m"


def _num(value):
    """A drawing coordinate: two decimals at most, no trailing zeros."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _wrap(words, width):
    """Lines of at most `width` units (estimated), breaking at spaces."""
    lines, line = [], ""
    for word in words.split():
        trial = f"{line} {word}".strip()
        if line and len(trial) * CHAR > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def _read_parts(house_parts):
    """The stored part sizes as exact numbers, any of them possibly None
    ("no source": drawn by the fixed placeholder rule of ADR-011 (3a)). An
    item outside the seven is refused: the drawing never guesses a size."""
    if set(house_parts) != set(PART_ITEMS):
        raise ValueError("the drawing takes the seven stored part sizes and nothing else")
    parts = {}
    for item in PART_ITEMS:
        value = house_parts[item]
        if value == NO_SOURCE:
            parts[item] = None
        else:
            parts[item] = Fraction(value)
    return parts


class _Label:
    """One text label in a side column: its lines, its anchor on the house
    (drawing units) and the leader's end there."""

    def __init__(self, kind, item, lines, anchor, side, bold_first=False, nts_from=None, value=None):
        self.kind, self.item, self.lines, self.anchor, self.side = kind, item, lines, anchor, side
        self.bold_first, self.nts_from, self.value = bold_first, nts_from, value
        self.height = len(lines) * LINE
        self.top = 0


def render(house_parts, length_m, width_m, lang, unit, fallback=False, *, uid=""):
    """The house view as one `<svg>` string. `house_parts` is the type's
    stored `house_parts` entry (Decimals, or "no source" for the ridge or
    the eave); `length_m` and `width_m` are the house's stored sizes; `lang`
    is "en" or "sw"; `unit` is "metres" or "feet". `uid` makes the pattern
    id unique when several views sit in one page (it changes no label, size
    or drawn length)."""
    if unit not in ("metres", "feet") or lang not in ("en", "sw"):
        raise ValueError("unit metres or feet, language en or sw")
    parts = _read_parts(house_parts)
    width = Fraction(width_m)
    real_length = Fraction(length_m)
    length = min(real_length, width * Fraction(MAX_LENGTH_RATIO))
    shortened = length < real_length      # then a note beside the length axis says so (T-045 F-1)
    no_ridge = parts["ridge_height_m"] is None
    no_eave = parts["eave_height_m"] is None
    no_dwarf = parts["dwarfwall_height_m"] is None
    no_door_h = parts["door_height_m"] is None
    no_door_w = parts["door_width_m"] is None
    no_foot_l = parts["footbath_length_m"] is None
    no_foot_w = parts["footbath_width_m"] is None
    # the highest stored height below the eave: a no-source eave's uprights stay solid up to it
    solid_top = parts["door_height_m"] if not no_door_h else (parts["dwarfwall_height_m"] or Fraction(0))
    stored = {k: parts[k] for k in ("dwarfwall_height_m", "door_height_m", "eave_height_m", "ridge_height_m")}
    drawn, reasons = placeholders(width, stored)
    if reasons:
        raise ValueError("; ".join(reasons))
    ridge, eave = drawn["ridge_height_m"], drawn["eave_height_m"]    # a "no source" height: its fixed placeholder
    dwarf, door_h = drawn["dwarfwall_height_m"], drawn["door_height_m"]
    # widths (ADR-011 (3a)): door width 0.25 W; footbath width 0.25 W and length 0.15 W, whatever the door width
    door_w = Fraction(width) / 4 if no_door_w else parts["door_width_m"]
    foot_w = Fraction(width) / 4 if no_foot_w else parts["footbath_width_m"]
    foot_l = Fraction(width) * Fraction(15, 100) if no_foot_l else parts["footbath_length_m"]
    nots = [name for name, flag in (("eave", no_eave), ("ridge", no_ridge), ("dwarf_wall", no_dwarf),
                                    ("door_height", no_door_h), ("door_width", no_door_w),
                                    ("footbath_length", no_foot_l), ("footbath_width", no_foot_w)) if flag]
    gap = Fraction(FOOT_GAP)
    mesh_id = f"hv-mesh-{uid}" if uid else "hv-mesh"
    mesh = f"url(#{mesh_id})"

    def iso(x, y, z):
        """Metres to unscaled isometric units (y down the page)."""
        return ((float(x) - float(y)) * C, (float(x) + float(y)) * S - float(z))

    half = width / 2
    y_door_lo, y_door_hi = half - door_w / 2, half + door_w / 2
    foot_x0, foot_x1 = length + gap, length + gap + foot_l
    y_foot_lo, y_foot_hi = half - foot_w / 2, half + foot_w / 2
    # every point the picture spans, in unscaled units, to choose the one scale
    spans = [iso(0, width, 0), iso(0, 0, 0), iso(length, 0, 0), iso(length, width, 0),
             iso(0, half, ridge), iso(length, half, ridge), iso(foot_x1 + Fraction(1, 3), y_foot_lo - Fraction(1, 3), 0),
             iso(foot_x1 + Fraction(1, 3), y_foot_hi, 0), iso(length, width, ridge)]
    dims_left = 3 * DIM_STEP
    zone_left, zone_right = COLUMN + 4 + dims_left, WIDTH - COLUMN - 4
    min_x, max_x = min(p[0] for p in spans), max(p[0] for p in spans)
    scale = (zone_right - zone_left) / (max_x - min_x)
    # the house sits in the zone; its top and bottom set the height
    ox = zone_left - min_x * scale
    min_y = min(p[1] for p in spans) * scale
    top_pad = PAD + 6
    oy = top_pad - min_y

    def at(x, y, z):
        px, py = iso(x, y, z)
        return (ox + px * scale, oy + py * scale)

    def pt(point):
        return f"{_num(point[0])},{_num(point[1])}"

    def poly(points, css, extra=""):
        return f'<polygon class="{css}" points="{" ".join(pt(p) for p in points)}"{extra}/>'

    def line(a, b, css):
        return f'<line class="{css}" x1="{_num(a[0])}" y1="{_num(a[1])}" x2="{_num(b[0])}" y2="{_num(b[1])}"/>'

    out, labels = [], []
    out.append(f'<defs><pattern id="{mesh_id}" width="5" height="5" patternUnits="userSpaceOnUse">'
               '<rect width="5" height="5" fill="#eaf3ea"/>'
               '<path d="M0 0L5 5M5 0L0 5" stroke="#7a9a84" stroke-width=".5"/></pattern></defs>')

    # ---- the faces (drawn back to front)
    left_face_low = [at(0, width, 0), at(length, width, 0), at(length, width, dwarf), at(0, width, dwarf)]
    left_face_mesh = [at(0, width, dwarf), at(length, width, dwarf), at(length, width, eave), at(0, width, eave)]
    end_low = [at(length, width, 0), at(length, 0, 0), at(length, 0, dwarf), at(length, width, dwarf)]
    end_mesh = [at(length, width, dwarf), at(length, 0, dwarf), at(length, 0, eave), at(length, width, eave)]
    gable = [at(length, width, eave), at(length, half, ridge), at(length, 0, eave)]
    roof = [at(0, width, eave), at(length, width, eave), at(length, half, ridge), at(0, half, ridge)]
    soft_mesh = no_eave or no_dwarf     # the mesh walls hang from the eave and stand on the dwarf wall
    if soft_mesh:      # dashed, no fill (ADR-011 (3a))
        out.append(poly(left_face_mesh, "dash", ' fill="none"'))
    else:
        out.append(poly(left_face_mesh, "ol", f' fill="{mesh}"'))
    if no_dwarf:
        out.append(poly(left_face_low, "dash", ' fill="none"'))
    else:
        out.append(poly(left_face_low, "ol", ' fill="#cdbf9f"'))
    if soft_mesh:
        out.append(poly(end_mesh, "dash", ' fill="none"'))
    else:
        out.append(poly(end_mesh, "ol", f' fill="{mesh}"'))
    if no_dwarf:
        out.append(poly(end_low, "dash", ' fill="none"'))
    else:
        out.append(poly(end_low, "ol", ' fill="#bfb08f"'))
    if no_ridge or no_eave:
        out.append(poly(gable, "dash", ' fill="none"'))     # a dependent edge: dashed, no fill
    else:
        out.append(poly(gable, "ol", f' fill="{mesh}"'))
    # the mesh door sits in the end wall
    door = [at(length, y_door_hi, 0), at(length, y_door_lo, 0), at(length, y_door_lo, door_h),
            at(length, y_door_hi, door_h)]
    if no_door_h or no_door_w:
        out.append(poly(door, "dash", ' fill="none"'))
    else:
        out.append(poly(door, "ol", ' fill="#f6f1e2"'))
        out.append(poly(door, "ol", f' fill="{mesh}" fill-opacity=".7"'))
    # the footbath on the ground in front of the door: a tray with a rim
    rim = Fraction(1, 8)
    tray = [at(foot_x0, y_foot_hi, 0), at(foot_x1, y_foot_hi, 0), at(foot_x1, y_foot_lo, 0), at(foot_x0, y_foot_lo, 0)]
    inner = [at(foot_x0 + rim, y_foot_hi - rim, 0), at(foot_x1 - rim, y_foot_hi - rim, 0),
             at(foot_x1 - rim, y_foot_lo + rim, 0), at(foot_x0 + rim, y_foot_lo + rim, 0)]
    if no_foot_l or no_foot_w:
        out.append(poly(tray, "dash", ' fill="none"'))
        out.append(poly(inner, "dash", ' fill="none"'))
    else:
        out.append(poly(tray, "ol", ' fill="#d9e8ef"'))
        out.append(poly(inner, "ol", ' fill="#9cc3d6"'))
    # the roof and ridge
    if no_ridge or no_eave:
        out.append(poly(roof, "dash", ' fill="none"'))
    if no_ridge:
        out.append(line(at(0, half, ridge), at(length, half, ridge), "dash"))
    elif no_eave:
        out.append(line(at(0, half, ridge), at(length, half, ridge), "fr"))
    else:
        out.append(poly(roof, "ol", ' fill="#c98f4f"'))
        out.append(line(at(0, half, ridge), at(length, half, ridge), "fr"))
    # the frame: the corner uprights and the eave rails. A "no source" eave:
    # each upright stays solid up to the door top and is dashed from there to
    # the drawn eave, and the eave rails are dashed (every edge at or above the eave line)
    for ux, uy in ((0, width), (length, width), (length, 0)):
        if no_eave:
            if solid_top:
                out.append(line(at(ux, uy, 0), at(ux, uy, solid_top), "fr"))
            out.append(line(at(ux, uy, solid_top), at(ux, uy, eave), "dash"))
        else:
            out.append(line(at(ux, uy, 0), at(ux, uy, eave), "fr"))
    rail = "dash" if no_eave else "fr"
    out.append(line(at(0, width, eave), at(length, width, eave), rail))
    out.append(line(at(length, width, eave), at(length, 0, eave), rail))

    # ---- dimension lines: heights stacked left of the nearest-left corner,
    # the tallest innermost so no leader crosses another dimension line
    base = at(0, width, 0)

    def value_text(item):      # only for a stored size (a "no source" part has none)
        return display(Decimal(parts[item].numerator) / Decimal(parts[item].denominator), unit)

    dim_items = []   # (item, svg, anchor, side)

    def vertical_dim(item, value, offset, extension_from=None):
        x = base[0] - offset
        top = (x, base[1] - float(value) * scale)
        g = [line((x, base[1]), top, "dim"), line((x - 3, top[1]), (x + 3, top[1]), "dim"),
             line((x - 3, base[1]), (x + 3, base[1]), "dim"),
             line((base[0], top[1]), (x, top[1]), "ext")]
        if extension_from:
            g.append(line(extension_from, (base[0], top[1]), "ext"))
        return (f'<g class="dimension" data-item="{item}" data-value="{value_text(item)}" '
                f'data-drawn="{_num(float(value) * scale)}">' + "".join(g) + "</g>", top)

    if not no_ridge:
        svg, top = vertical_dim("ridge_height_m", ridge, DIM_STEP, extension_from=at(0, half, ridge))
        dim_items.append(("ridge_height_m", svg, top))
    if not no_eave:
        svg, top = vertical_dim("eave_height_m", eave, 2 * DIM_STEP)
        dim_items.append(("eave_height_m", svg, top))
    if not no_dwarf:
        svg, top = vertical_dim("dwarfwall_height_m", dwarf, 3 * DIM_STEP)
        dim_items.append(("dwarfwall_height_m", svg, top))

    def run_dim(item, value, start, end):
        """A dimension line along the ground or the wall between two points
        of the drawing (their drawn separation is value x scale)."""
        a, b = start, end
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = (dx * dx + dy * dy) ** 0.5 or 1.0
        tx, ty = -dy / n * 3, dx / n * 3
        g = [line(a, b, "dim"), line((a[0] - tx, a[1] - ty), (a[0] + tx, a[1] + ty), "dim"),
             line((b[0] - tx, b[1] - ty), (b[0] + tx, b[1] + ty), "dim")]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        drawn_len = (dx * dx + dy * dy) ** 0.5
        return (f'<g class="dimension" data-item="{item}" data-value="{value_text(item)}" '
                f'data-drawn="{_num(round(drawn_len, 2))}">' + "".join(g) + "</g>", mid)

    z_w = door_h + Fraction(1, 8)
    if not no_door_w:
        svg, mid = run_dim("door_width_m", door_w, at(length, y_door_hi, z_w), at(length, y_door_lo, z_w))
        dim_items.append(("door_width_m", svg, mid))
    y_h = y_door_lo - Fraction(1, 5)
    a, b = at(length, y_h, 0), at(length, y_h, door_h)
    if not no_door_h:
        svg, mid = run_dim("door_height_m", door_h, a, b)
        dim_items.append(("door_height_m", svg, mid))
    y_fl = y_foot_lo - Fraction(1, 4)
    if not no_foot_l:
        svg, mid = run_dim("footbath_length_m", foot_l, at(foot_x0, y_fl, 0), at(foot_x1, y_fl, 0))
        dim_items.append(("footbath_length_m", svg, mid))
    x_fw = foot_x1 + Fraction(1, 4)
    if not no_foot_w:
        svg, mid = run_dim("footbath_width_m", foot_w, at(x_fw, y_foot_hi, 0), at(x_fw, y_foot_lo, 0))
        dim_items.append(("footbath_width_m", svg, mid))
    if not fallback:
        out.extend(svg for _, svg, _ in dim_items)

    # ---- labels
    nts = _text(NOT_TO_SCALE_KEY, lang)
    inner_w = COLUMN - 2

    def name_label(key, anchor, side, nts_too=False):
        name = _text(_part_key(key), lang)
        lines = _wrap(name, inner_w)
        first_nts = len(lines)
        if nts_too:
            lines += _wrap(nts, inner_w)
        return _Label("part", key, lines, anchor, side, bold_first=True, nts_from=first_nts if nts_too else None)

    def size_label(item, anchor, side):
        name = _text(SIZE_KEYS[item], lang)
        value = value_text(item)
        return _Label("size", item, _wrap(name, inner_w) + [value], anchor, side, value=value)

    anchors = dict((item, top) for item, _, top in dim_items)
    labels = [
        name_label("roof", at(length * Fraction(1, 3), (width + half) / 2, (eave + ridge) / 2), "left",
                   no_ridge or no_eave),
        name_label("ridge", at(length * Fraction(2, 3), half, ridge), "left" if not no_ridge else "right", no_ridge),
        name_label("frame", at(length, width, eave / 2), "left"),
        name_label("mesh_walls", at(length * Fraction(1, 2), width, (dwarf + eave) / 2), "left", no_eave or no_dwarf),
        name_label("dwarf_wall", at(length * Fraction(1, 2), width, dwarf / 2), "left", no_dwarf),
        name_label("mesh_door", at(length, half, door_h / 2), "right", no_door_h or no_door_w),
        name_label("footbath", at((foot_x0 + foot_x1) / 2, half, 0), "right", no_foot_l or no_foot_w),
    ]
    if no_eave:      # the eave has no size label, so its part name (with the not-to-scale line) names it
        labels.append(name_label("eave", at(length, 0, eave), "right", True))
    if not fallback:
        for item in ("ridge_height_m", "eave_height_m", "dwarfwall_height_m"):
            if item in anchors:
                labels.append(size_label(item, anchors[item], "left"))
        for item in ("door_width_m", "door_height_m", "footbath_length_m", "footbath_width_m"):
            if item in anchors:
                labels.append(size_label(item, anchors[item], "right"))

    if fallback:
        return _fallback(out, labels, {k for k, v in parts.items() if v is None}, lang, unit, scale, value_text, nts,
                         _text(SHORTENED_KEY, lang).replace("[length]", display(real_length, unit)) if shortened else "")

    # ---- place each column's labels without overlap, then draw them and their leaders
    bottom_house = max(at(foot_x1 + Fraction(1, 3), y_foot_hi, 0)[1], at(0, width, 0)[1],
                       at(length, 0, 0)[1]) + PAD
    height = _place(labels, bottom_house)
    note_svg = ""
    if shortened:     # under the label columns, so no leader of theirs crosses the note's text
        note_svg, height = _shortened_note(at, length, width, height, lang, display(real_length, unit))
    body = []
    for label in labels:
        body.append(_label_svg(label, nts_note=bool(label.nts_from is not None)))
        body.append(_leader(label))
    title = escape(_text(TITLE_KEY, lang))
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" class="house-view" viewBox="0 0 {WIDTH} {_num(height)}" '
            f'width="{WIDTH}" height="{_num(height)}" role="img" lang="{lang}" data-scale="{scale:.4f}" '
            f'data-unit="{unit}" data-not-to-scale="{" ".join(nots)}" '
            f'data-length-shortened="{"yes" if shortened else "no"}" data-drawn-length-m="{float(length):g}" '
            f'data-ridge-drawn="{_num(round(float(ridge) * scale, 2))}" '
            f'data-eave-drawn="{_num(round(float(eave) * scale, 2))}" '
            f'data-door-width-m="{float(door_w):g}" data-footbath-width-m="{float(foot_w):g}" '
            f'data-footbath-length-m="{float(foot_l):g}">'
            f'<title>{title}</title><style>{STYLE}</style>')
    return head + "".join(out) + note_svg + "".join(body) + "</svg>"


def _shortened_note(at, length, width, bottom, lang, real):
    """A long house is drawn shorter (MAX_LENGTH_RATIO): a length axis along
    the long wall and a note under the house, "Length shortened to fit (real
    length N)", N in the farmer's unit. Returns (markup, new bottom)."""
    a, b = at(0, width + Fraction(1, 3), 0), at(length, width + Fraction(1, 3), 0)
    axis = (f'<g class="axis" data-note="shortened"><line class="ext" x1="{_num(a[0])}" y1="{_num(a[1])}" '
            f'x2="{_num(b[0])}" y2="{_num(b[1])}"/>'
            f'<line class="dim" x1="{_num(a[0] - 2)}" y1="{_num(a[1] - 3)}" x2="{_num(a[0] + 2)}" y2="{_num(a[1] + 3)}"/>'
            f'<line class="dim" x1="{_num(b[0] - 2)}" y1="{_num(b[1] - 3)}" x2="{_num(b[0] + 2)}" y2="{_num(b[1] + 3)}"/></g>')
    text = _text(SHORTENED_KEY, lang).replace("[length]", real)
    lines = _wrap(text, WIDTH - 2 * COLUMN - 12)
    cx = WIDTH / 2
    top = bottom + 8
    spans = "".join(f'<tspan x="{_num(cx)}" dy="{FONT if i == 0 else LINE}">{escape(t)}</tspan>'
                    for i, t in enumerate(lines))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    leader = (f'<line class="ln" x1="{_num(mid[0])}" y1="{_num(mid[1])}" x2="{_num(cx)}" y2="{_num(top - 2)}"/>')
    note = (f'<text class="note" data-note="shortened" x="{_num(cx)}" y="{_num(top)}" text-anchor="middle">'
            f'{spans}</text>')
    return axis + leader + note, top + len(lines) * LINE + 4


def _place(labels, house_bottom):
    """Give each label its top, column by column, in the order of its
    anchor's height, none overlapping (a gap between two). Returns the
    height the whole view needs."""
    needed = house_bottom
    for side in ("left", "right"):
        column = sorted((l for l in labels if l.side == side), key=lambda l: l.anchor[1])
        cursor = 4
        for label in column:
            label.top = max(cursor, label.anchor[1] - LINE)
            cursor = label.top + label.height + GAP
        # a column that ran below the house is pulled up to fit the page
        needed = max(needed, cursor - GAP + 4)
    return needed


def _label_svg(label, nts_note=False):
    left = label.side == "left"
    x = COLUMN if left else WIDTH - COLUMN
    anchor = "end" if left else "start"
    spans = []
    for i, text in enumerate(label.lines):
        css = ""
        if label.kind == "part" and i < (label.nts_from if label.nts_from is not None else len(label.lines)):
            css = ' class="nm"'
        elif label.nts_from is not None and i >= label.nts_from:
            css = ' class="nts"'
        elif label.kind == "size" and i == len(label.lines) - 1:
            css = ' class="nm"'
        dy = FONT if i == 0 else LINE
        spans.append(f'<tspan x="{x}" dy="{dy}"{css}>{escape(text)}</tspan>')
    data = (f' data-part="{label.item}"' if label.kind == "part" else
            f' data-item="{label.item}" data-value="{escape(label.value)}"')
    return (f'<text class="label {label.kind}" x="{x}" y="{_num(label.top)}" text-anchor="{anchor}"{data}>'
            + "".join(spans) + "</text>")


def _leader(label):
    left = label.side == "left"
    x = COLUMN + 3 if left else WIDTH - COLUMN - 3
    y = label.top + FONT * 0.7
    ax, ay = label.anchor
    return (f'<line class="ld" x1="{x}" y1="{_num(y)}" x2="{_num(ax)}" y2="{_num(ay)}"/>'
            f'<circle class="ld" cx="{_num(ax)}" cy="{_num(ay)}" r="1.6" fill="#26352c"/>')


def _fallback(out, labels, missing, lang, unit, scale, value_text, nts, shortened_note=""):
    """The fallback (ADR-011 (6)): the house with a numbered marker on each
    part and no size labels, and a callout list of the parts and sizes under
    it."""
    markers, rows = [], []
    ordered = sorted(labels, key=lambda l: l.anchor[1])
    y_house = max(l.anchor[1] for l in labels) + PAD
    for number, label in enumerate(ordered, start=1):
        ax, ay = label.anchor
        markers.append(f'<circle class="mk" cx="{_num(ax)}" cy="{_num(ay)}" r="6"/>'
                       f'<text class="mkt" x="{_num(ax)}" y="{_num(ay + 3.5)}">{number}</text>')
    heading = _text(LIST_HEADING_KEY, lang)
    y = y_house + 14
    rows.append(f'<text class="nm" x="8" y="{y}">{escape(heading)}</text>')
    for number, label in enumerate(ordered, start=1):
        name = _text(_part_key(label.item), lang)
        extra = f" \u2013 {nts}" if label.nts_from is not None else ""
        lines = _wrap(f"{number}  {name}{extra}", WIDTH - 24)
        y += LINE + 3
        spans = "".join(f'<tspan x="{8 if i == 0 else 20}" dy="{0 if i == 0 else LINE}">{escape(t)}</tspan>'
                        for i, t in enumerate(lines))
        rows.append(f'<text class="label part" data-part="{label.item}" x="8" y="{y}">{spans}</text>')
        y += LINE * (len(lines) - 1)
    y += 6
    for item in SIZE_KEYS:
        if item in missing:
            continue
        y += LINE + 3
        rows.append(f'<text class="label size" data-item="{item}" data-value="{value_text(item)}" x="8" y="{y}">'
                    f'{escape(_text(SIZE_KEYS[item], lang))} {value_text(item)}</text>')
    if shortened_note:
        y += LINE + 8
        rows.append(f'<text class="note" data-note="shortened" x="8" y="{y}">{escape(shortened_note)}</text>')
    height = y + 10
    title = escape(_text(TITLE_KEY, lang))
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" class="house-view fallback" viewBox="0 0 {WIDTH} {_num(height)}" '
            f'width="{WIDTH}" height="{_num(height)}" role="img" lang="{lang}" data-scale="{scale:.4f}" '
            f'data-unit="{unit}"><title>{title}</title><style>{STYLE}</style>')
    return head + "".join(out) + "".join(markers) + "".join(rows) + "</svg>"
