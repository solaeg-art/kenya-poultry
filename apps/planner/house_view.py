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

The look (TASK-034, ADR-011 (8) to (8j), the SPIKE-013 sample komy found right): every
face in its own tone with a texture (iron-sheet roof, diamond mesh, block course), soft
shading, a ground and its shadow, timber only on the corners, the door frame, the eave line
and the ridge line, a water tank and a stack of feed bags as symbols without a size below a
thin rule, bold part names, 14 pixel labels and heavier lines, the view across the whole
width. A face's fill comes from its face class only (never from `.ol`, a line or a label
style), so no rule can hide it again. Labels sit in bands above and below the house on
leader lines; no birds, feeders or drinkers are drawn (BR-003, 8g).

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
EDGE = 4                       # the margin a label keeps from the drawing's edge
FONT = 14                      # label font size (13 for the italic lines)
NTS_FONT = 14                  # the italic not-to-scale lines
FIRST = 13                     # the first baseline below a label's top
LINE = 16                      # label line height
CHAR = 0.6 * FONT              # estimated width of one label character
NTS_CHAR = 0.58 * NTS_FONT     # the same for the italic lines
GAP = 8                        # space between two labels in a row
ROW_GAP = 5                    # space between two rows of labels
BAND_GAP = 12                  # space between a label band and the house
PAD = 12                       # space around the house
LABEL_W = 112                  # a label wraps at this width
NTS_W = 232                    # a label with the not-to-scale line wraps at this width
MAX_LENGTH_RATIO = Decimal("1.5")   # a drawn house is at most this many widths long
FOOT_GAP = Decimal("0.3")      # metres between the door and the footbath
DIM_STEP = 12                  # drawing units between the stacked height dimension lines
ZONE_LEFT = 8 + 3 * DIM_STEP + 4    # the house's nearest-left corner sits here, the three height dimensions to its left
ZONE_RIGHT = WIDTH - 14        # the ground's right-most point sits here
GROUND_MARGIN = Fraction(1, 4)       # metres of ground around the house
C = 0.8660254037844386         # isometric: cos 30 degrees
S = 0.5                        # isometric: sin 30 degrees

# The textures: one pattern each, defined once per drawing at one fixed tile size that never
# depends on the house's size or the drawing's scale (ADR-011 (8b), (7) (xi)).
ROOF_TILE = 6
MESH_TILE = 7
BLOCK_TILE = (12, 8)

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
TEXTURES_KEY = "drawing.textures_material_only"     # TASK-034: once per drawing
SYMBOL_KEY = "drawing.symbol_not_to_scale"          # TASK-034: once beside each symbol
TANK_NAME_KEY = "drawing.water_tank"                # the symbols are named by lines already in the list
BAGS_NAME_KEY = "element_feed_store"
METRE_PER_FOOT = Fraction(3048, 10000)

# the labels that sit in the band above the house; every other label sits in the band below it
TOP_LABELS = frozenset({"roof", "ridge", "frame", "mesh_door", "eave", "ridge_height_m",
                        "door_width_m", "door_height_m"})

SCOPE = "svg.house-view "    # every rule below is scoped to this drawing's own svg


def pattern_id(name, uid=""):
    """The id of one of the view's inline patterns, filter or gradient; `uid` makes it unique on a page."""
    return f"hv-{name}-{uid}" if uid else f"hv-{name}"


def _style():
    """The view's stylesheet. It sets no fill on any face: each face carries its own tone (a colour or an inline pattern) as
    its `fill` attribute, and `.ol` is an outline that sets only a stroke, so a stylesheet rule can never hide a face (ADR-011
    (8a), SPIKE-013's `.ol{fill:none}` fault). Fill none is only on (3a)'s dashed parts and on dimension, extension and
    leader lines. A label's fill is the default black."""
    return (
        f"text{{font:{FONT}px sans-serif;stroke:#fff;stroke-width:4px;stroke-linejoin:round;paint-order:stroke}}"
        f".nm{{font-weight:bold}}.nts{{font-style:italic;font-size:{NTS_FONT}px}}.note{{font-style:italic;font-size:{NTS_FONT}px}}"
        ".ol{stroke:#16211b;stroke-width:2.2;stroke-linejoin:round}"
        ".ground{stroke:#6f875c;stroke-width:2}"
        ".fr{fill:none;stroke:#7a4516;stroke-width:4;stroke-linecap:round}"
        ".tb{fill:none;stroke:#7a4516;stroke-width:3.4;stroke-linejoin:round}"
        ".dim{fill:none;stroke:#a3260b;stroke-width:1.8}"
        ".ext{fill:none;stroke:#a3260b;stroke-width:1;stroke-dasharray:2 2.5}"
        ".ld,.ln{fill:none;stroke:#3c4a43;stroke-width:1.2}.dot{fill:#16211b;stroke:#fff;stroke-width:1}"
        ".dash{fill:none;stroke:#16211b;stroke-width:2.2;stroke-dasharray:6 4}"
        ".sy{stroke:#22272b;stroke-width:1.2}"
        ".mk{fill:#fff;stroke:#16211b;stroke-width:1.2}.mkt{text-anchor:middle;font-weight:bold}")


def scoped(css, scope):
    """Every selector of `css` (rules like `a,b{...}`) prefixed with `scope`, so the
    rules reach only the drawing's own svg when it sits inside an HTML page."""
    out = []
    for rule in css.split("}"):
        if rule:
            selectors, body = rule.split("{", 1)
            out.append(",".join(scope + sel for sel in selectors.split(",")) + "{" + body + "}")
    return "".join(out)


STYLE = scoped(_style(), SCOPE)


def defs(uid=""):
    """The inline patterns, the soft-shadow filter and the roof's shading gradient, each defined once.
    A pattern holds no text or number to read (ADR-011 (8b))."""
    pid = lambda name: pattern_id(name, uid)       # noqa: E731
    bw, bh = BLOCK_TILE
    return (
        f'<defs><filter id="{pid("soft")}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4"/></filter>'
        f'<linearGradient id="{pid("shade")}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/>'
        '<stop offset="1" stop-color="#000" stop-opacity=".18"/></linearGradient>'
        f'<pattern id="{pid("roof")}" width="{ROOF_TILE}" height="{ROOF_TILE}" patternUnits="userSpaceOnUse" patternTransform="rotate(40)">'
        f'<rect width="{ROOF_TILE}" height="{ROOF_TILE}" fill="#353c43"/><path d="M1.5 0V6" stroke="#22282d" stroke-width="1.6"/>'
        '<path d="M4.3 0V6" stroke="#5d6872" stroke-width="1.1"/></pattern>'
        f'<pattern id="{pid("mesh")}" width="{MESH_TILE}" height="{MESH_TILE}" patternUnits="userSpaceOnUse">'
        f'<rect width="{MESH_TILE}" height="{MESH_TILE}" fill="#fdfbf4"/>'
        '<path d="M0 3.5L3.5 0L7 3.5L3.5 7Z" fill="none" stroke="#5e6964" stroke-width=".5"/></pattern>'
        f'<pattern id="{pid("meshd")}" width="{MESH_TILE}" height="{MESH_TILE}" patternUnits="userSpaceOnUse">'
        f'<rect width="{MESH_TILE}" height="{MESH_TILE}" fill="#dde2d6"/>'
        '<path d="M0 3.5L3.5 0L7 3.5L3.5 7Z" fill="none" stroke="#3d4741" stroke-width=".6"/></pattern>'
        f'<pattern id="{pid("door")}" width="{MESH_TILE}" height="{MESH_TILE}" patternUnits="userSpaceOnUse">'
        f'<rect width="{MESH_TILE}" height="{MESH_TILE}" fill="#fff6d8"/>'
        '<path d="M0 3.5L3.5 0L7 3.5L3.5 7Z" fill="none" stroke="#56625c" stroke-width=".6"/></pattern>'
        f'<pattern id="{pid("block")}" width="{bw}" height="{bh}" patternUnits="userSpaceOnUse" patternTransform="skewY(30)">'
        f'<rect width="{bw}" height="{bh}" fill="#7a7569"/>'
        '<path d="M0 .5H12M0 4.5H12M.5 0V4.5M6.5 4.5V8" stroke="#45423b" stroke-width=".8"/></pattern>'
        f'<pattern id="{pid("blockd")}" width="{bw}" height="{bh}" patternUnits="userSpaceOnUse" patternTransform="skewY(-30)">'
        f'<rect width="{bw}" height="{bh}" fill="#69655b"/>'
        '<path d="M0 .5H12M0 4.5H12M.5 0V4.5M6.5 4.5V8" stroke="#3c3a34" stroke-width=".8"/></pattern></defs>')


def _part_key(item):
    return EAVE_PART_KEY if item == "eave" else PART_KEYS[item]


def _text(key, lang):
    return wording.text(key, lang)


def _fixed(key, lang):
    """One of the TASK-034 fixed lines (`drawing.textures_material_only`, `drawing.symbol_not_to_scale`)."""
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


def _wrap(words, width, char=CHAR):
    """Lines of at most `width` units (estimated), breaking at spaces."""
    lines, line = [], ""
    for word in words.split():
        trial = f"{line} {word}".strip()
        if line and len(trial) * char > width:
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
    """One text label: its lines, its anchor on the house (drawing units) and the leader's end
    there. `x` and `top` are given when it is placed in its band."""

    def __init__(self, kind, item, lines, anchor, bold_first=False, nts_from=None, value=None):
        self.kind, self.item, self.lines, self.anchor = kind, item, lines, anchor
        self.bold_first, self.nts_from, self.value = bold_first, nts_from, value
        self.band = "top" if item in TOP_LABELS else "bottom"
        self.height = FIRST + (len(lines) - 1) * LINE + 4          # the text box, top to bottom (estimated)
        self.width = max(len(t) * (NTS_CHAR if self._italic(i) else CHAR) for i, t in enumerate(lines)) + 2
        self.x = EDGE
        self.top = 0

    def _italic(self, index):
        return self.nts_from is not None and index >= self.nts_from


def _fit(row, width, want, blocked):
    """The x nearest `want` at which a label of `width` fits in `row` (labels already there) and
    clear of every `blocked` span, or None."""
    lo, hi = EDGE, WIDTH - EDGE - width
    candidates = {want, lo, hi}
    for other in row:
        candidates.update((other.x + other.width + GAP, other.x - width - GAP))
    for a, b in blocked:
        candidates.update((b, a - width - GAP))
    best = None
    for x in sorted(candidates, key=lambda c: abs(c - want)):
        if x < lo - 1e-9 or x > hi + 1e-9:
            continue
        if any(x < o.x + o.width + GAP and o.x < x + width + GAP for o in row):
            continue
        if any(x < b and a < x + width for a, b in blocked):
            continue
        best = x
        break
    return best


def _pack(labels, blocked=()):
    """Rows of labels, the first row nearest the house: each label as near its anchor's x as a free
    place allows, none overlapping another or a blocked span. Sets each label's x. Returns the rows."""
    rows = []
    for label in sorted(labels, key=lambda l: (l.anchor[0], l.item)):
        want = min(max(label.anchor[0] - label.width / 2, EDGE), WIDTH - EDGE - label.width)
        for row in rows:
            x = _fit(row, label.width, want, blocked)
            if x is not None:
                break
        else:
            row, x = [], _fit([], label.width, want, blocked)
            if x is None:
                x = want
            rows.append(row)
        label.x = x
        row.append(label)
    return rows


def _rows_height(rows):
    return sum(max(l.height for l in row) for row in rows) + ROW_GAP * max(len(rows) - 1, 0)


def render(house_parts, length_m, width_m, lang, unit, fallback=False, *, uid=""):
    """The house view as one `<svg>` string. `house_parts` is the type's
    stored `house_parts` entry (Decimals, or "no source" for the ridge or
    the eave); `length_m` and `width_m` are the house's stored sizes; `lang`
    is "en" or "sw"; `unit` is "metres" or "feet". `uid` makes the pattern
    ids unique when several views sit in one page (it changes no label, size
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

    def iso(x, y, z):
        """Metres to unscaled isometric units (y down the page)."""
        return ((float(x) - float(y)) * C, (float(x) + float(y)) * S - float(z))

    half = width / 2
    y_door_lo, y_door_hi = half - door_w / 2, half + door_w / 2
    foot_x0, foot_x1 = length + gap, length + gap + foot_l
    y_foot_lo, y_foot_hi = half - foot_w / 2, half + foot_w / 2
    m = GROUND_MARGIN
    # the ground: the house's ground plan and the footbath's, each with a margin (an outline, no new size)
    ground = [(-m, width + m), (length + m, width + m), (length + m, y_foot_hi + Fraction(1, 5)),
              (foot_x1 + m, y_foot_hi + Fraction(1, 5)), (foot_x1 + m, y_foot_lo - Fraction(1, 5)),
              (length + m, y_foot_lo - Fraction(1, 5)), (length + m, -m), (-m, -m)]
    # every point the picture spans, in unscaled units, to choose the one scale
    spans = [iso(0, width, 0), iso(0, 0, 0), iso(length, 0, 0), iso(length, width, 0),
             iso(0, half, ridge), iso(length, half, ridge), iso(length, width, ridge)] + [iso(x, y, 0) for x, y in ground]
    dims_left = 3 * DIM_STEP
    min_x, max_x = iso(0, width, 0)[0], max(p[0] for p in spans)     # the nearest-left corner is the left-most house point
    scale = (ZONE_RIGHT - ZONE_LEFT) / (max_x - min_x)
    min_y = min(p[1] for p in spans) * scale
    ox = ZONE_LEFT - min_x * scale

    def compose(oy):
        """The whole drawing with the house's origin at `oy`; returns (markup, height of the band above the house)."""

        def at(x, y, z):
            px, py = iso(x, y, z)
            return (ox + px * scale, oy + py * scale)

        def pt(point):
            return f"{_num(point[0])},{_num(point[1])}"

        def poly(points, css, extra=""):
            return f'<polygon class="{css}" points="{" ".join(pt(p) for p in points)}"{extra}/>'

        def line(a, b, css):
            return f'<line class="{css}" x1="{_num(a[0])}" y1="{_num(a[1])}" x2="{_num(b[0])}" y2="{_num(b[1])}"/>'

        out, labels = [defs(uid)], []

        # ---- the ground and its soft shadow, then the faces (drawn back to front)
        url = lambda name: f"url(#{pattern_id(name, uid)})"      # noqa: E731
        out.append(poly([at(x, y, 0) for x, y in ground], "ground face", ' data-face="ground" fill="#86a170"'))
        out.append(poly([at(0.15, width - 0.2, 0), at(length + 0.15, width - 0.2, 0), at(length + 0.15, -0.2, 0),
                         at(0.15, -0.2, 0)], "shadow", f' fill="#000" fill-opacity=".32" filter="{url("soft")}"'))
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
            out.append(poly(left_face_mesh, "ol side face", f' data-face="side_wall" fill="{url("mesh")}"'))
        if no_dwarf:
            out.append(poly(left_face_low, "dash", ' fill="none"'))
        else:
            out.append(poly(left_face_low, "ol blk face", f' data-face="dwarf_wall" fill="{url("block")}"'))
        if soft_mesh:
            out.append(poly(end_mesh, "dash", ' fill="none"'))
        else:
            out.append(poly(end_mesh, "ol end face", f' data-face="end_wall" fill="{url("meshd")}"'))
        if no_dwarf:
            out.append(poly(end_low, "dash", ' fill="none"'))
        else:
            out.append(poly(end_low, "ol blkd face", f' data-face="dwarf_wall" fill="{url("blockd")}"'))
        if no_ridge or no_eave:
            out.append(poly(gable, "dash", ' fill="none"'))     # a dependent edge: dashed, no fill
        else:
            out.append(poly(gable, "ol end face", f' data-face="end_wall" fill="{url("meshd")}"'))
        # the mesh door sits in the end wall; its frame is timber
        door = [at(length, y_door_hi, 0), at(length, y_door_lo, 0), at(length, y_door_lo, door_h),
                at(length, y_door_hi, door_h)]
        if no_door_h or no_door_w:
            out.append(poly(door, "dash", ' fill="none"'))
        else:
            out.append(poly(door, "ol door face", f' data-face="mesh_door" fill="{url("door")}"'))
            out.append(poly(door, "tb"))
        # the footbath on the ground in front of the door: a tray with a rim
        rim = Fraction(1, 8)
        tray = [at(foot_x0, y_foot_hi, 0), at(foot_x1, y_foot_hi, 0), at(foot_x1, y_foot_lo, 0), at(foot_x0, y_foot_lo, 0)]
        inner = [at(foot_x0 + rim, y_foot_hi - rim, 0), at(foot_x1 - rim, y_foot_hi - rim, 0),
                 at(foot_x1 - rim, y_foot_lo + rim, 0), at(foot_x0 + rim, y_foot_lo + rim, 0)]
        if no_foot_l or no_foot_w:
            out.append(poly(tray, "dash", ' fill="none"'))
            out.append(poly(inner, "dash", ' fill="none"'))
        else:
            out.append(poly(tray, "ol fbr face", ' data-face="footbath" fill="#e3e7ea"'))
            out.append(poly(inner, "ol water face", ' data-face="footbath" fill="#1f74c4"'))
        # the roof and ridge
        if no_ridge or no_eave:
            out.append(poly(roof, "dash", ' fill="none"'))
        if no_ridge:
            out.append(line(at(0, half, ridge), at(length, half, ridge), "dash"))
        elif no_eave:
            out.append(line(at(0, half, ridge), at(length, half, ridge), "fr"))
        else:
            out.append(poly(roof, "ol roof face", f' data-face="roof" fill="{url("roof")}"'))
            out.append(poly(roof, "sh", f' fill="{url("shade")}"'))          # soft shading on the same face: the lit corner lighter
            out.append(line(at(0, half, ridge), at(length, half, ridge), "fr"))
        # the frame: the corner uprights and the eave rails (timber only here, never between corners).
        # A "no source" eave: each upright stays solid up to the door top and is dashed from there to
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

        dim_items = []   # (item, svg, anchor)

        def vertical_dim(item, value, offset, anchor_at, extension_from=None):
            x = base[0] - offset
            top = (x, base[1] - float(value) * scale)
            g = [line((x, base[1]), top, "dim"), line((x - 4, top[1]), (x + 4, top[1]), "dim"),
                 line((x - 4, base[1]), (x + 4, base[1]), "dim"),
                 line((base[0], top[1]), (x, top[1]), "ext")]
            if extension_from:
                g.append(line(extension_from, (base[0], top[1]), "ext"))
            return (f'<g class="dimension" data-item="{item}" data-value="{value_text(item)}" '
                    f'data-drawn="{_num(float(value) * scale)}">' + "".join(g) + "</g>",
                    (x, base[1] - float(value) * scale * anchor_at))

        if not no_ridge:
            svg, anchor = vertical_dim("ridge_height_m", ridge, DIM_STEP, 1, extension_from=at(0, half, ridge))
            dim_items.append(("ridge_height_m", svg, anchor))
        if not no_eave:
            svg, anchor = vertical_dim("eave_height_m", eave, 2 * DIM_STEP, 0.35)
            dim_items.append(("eave_height_m", svg, anchor))
        if not no_dwarf:
            svg, anchor = vertical_dim("dwarfwall_height_m", dwarf, 3 * DIM_STEP, 0.5)
            dim_items.append(("dwarfwall_height_m", svg, anchor))

        def run_dim(item, value, start, end):
            """A dimension line along the ground or the wall between two points
            of the drawing (their drawn separation is value x scale)."""
            a, b = start, end
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = (dx * dx + dy * dy) ** 0.5 or 1.0
            tx, ty = -dy / n * 4, dx / n * 4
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

        def name_label(key, anchor, nts_too=False):
            name = _text(_part_key(key), lang)
            lines = _wrap(name, NTS_W if nts_too else LABEL_W)
            first_nts = len(lines)
            if nts_too:
                lines += _wrap(nts, NTS_W, NTS_CHAR)
            return _Label("part", key, lines, anchor, bold_first=True, nts_from=first_nts if nts_too else None)

        def size_label(item, anchor):
            name = _text(SIZE_KEYS[item], lang)
            value = value_text(item)
            return _Label("size", item, _wrap(name, LABEL_W) + [value], anchor, value=value)

        anchors = dict((item, top) for item, _, top in dim_items)
        labels = [
            name_label("roof", at(length * Fraction(1, 3), (width + half) / 2, (eave + ridge) / 2),
                       no_ridge or no_eave),
            name_label("ridge", at(length * Fraction(2, 3), half, ridge), no_ridge),
            name_label("frame", at(length, width, eave / 2)),
            name_label("mesh_walls", at(length * Fraction(1, 2), width, (dwarf + eave) / 2), no_eave or no_dwarf),
            name_label("dwarf_wall", at(length * Fraction(1, 2), width, dwarf / 2), no_dwarf),
            name_label("mesh_door", at(length, half, door_h / 2), no_door_h or no_door_w),
            name_label("footbath", at((foot_x0 + foot_x1) / 2, half, 0), no_foot_l or no_foot_w),
        ]
        if no_eave:      # the eave has no size label, so its part name (with the not-to-scale line) names it
            labels.append(name_label("eave", at(length, 0, eave), True))
        if not fallback:
            for item in ("ridge_height_m", "eave_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m",
                         "footbath_length_m", "footbath_width_m"):
                if item in anchors:
                    labels.append(size_label(item, anchors[item]))

        ground_bottom = max(at(x, y, 0)[1] for x, y in ground)
        house_bottom = ground_bottom + 6          # the length axis's end ticks hang a little below the ground
        note_text = _text(SHORTENED_KEY, lang).replace("[length]", display(real_length, unit)) if shortened else ""
        if fallback:
            return _fallback(out, labels, {k for k, v in parts.items() if v is None}, lang, unit, scale, value_text, nts,
                             note_text, house_bottom, uid, nots), 0

        # ---- the label bands: above and below the house, each label on a leader to its anchor
        axis_a, axis_b = at(0, width + Fraction(1, 3), 0), at(length, width + Fraction(1, 3), 0)
        axis_mid = ((axis_a[0] + axis_b[0]) / 2, (axis_a[1] + axis_b[1]) / 2)
        blocked = [(axis_mid[0] - 6, axis_mid[0] + 6)] if shortened else []   # the note's leader runs down this channel
        top_rows = _pack([l for l in labels if l.band == "top"])
        bottom_rows = _pack([l for l in labels if l.band == "bottom"], blocked)
        top_h = EDGE + _rows_height(top_rows)
        y = EDGE
        for row in reversed(top_rows):                      # the row nearest the house is the lowest
            for label in row:
                label.top = y
            y += max(l.height for l in row) + ROW_GAP
        y = house_bottom + BAND_GAP
        for row in bottom_rows:
            for label in row:
                label.top = y
            y += max(l.height for l in row) + ROW_GAP
        bottom = y - ROW_GAP

        note_svg = ""
        if shortened:     # under the label bands, the leader running down the free channel
            note_svg, bottom = _shortened_note(axis_a, axis_b, axis_mid, bottom, note_text)
        foot_svg, bottom = _footer(bottom + 10, lang, uid)
        height = bottom + 4
        leaders, texts = [], []
        for label in labels:
            texts.append(_label_svg(label))
            leaders.append(_leader(label))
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
        return head + "".join(out) + note_svg + foot_svg + "".join(leaders) + "".join(texts) + "</svg>", top_h

    if fallback:
        return compose(PAD + 6 - min_y)[0]
    _, top_h = compose(0.0)
    return compose(top_h + BAND_GAP - min_y)[0]


def _shortened_note(a, b, mid, bottom, text):
    """A long house is drawn shorter (MAX_LENGTH_RATIO): a length axis along the long wall and a note
    under the label bands, "Length shortened to fit (real length N)", N in the farmer's unit. The
    note's leader runs straight down from the axis's middle. Returns (markup, new bottom)."""
    def tick(p):
        return (f'<line class="dim" x1="{_num(p[0] - 3)}" y1="{_num(p[1] - 4.5)}" '
                f'x2="{_num(p[0] + 3)}" y2="{_num(p[1] + 4.5)}"/>')
    axis = (f'<g class="axis" data-note="shortened"><line class="ext" x1="{_num(a[0])}" y1="{_num(a[1])}" '
            f'x2="{_num(b[0])}" y2="{_num(b[1])}"/>{tick(a)}{tick(b)}</g>')
    lines = _wrap(text, WIDTH - 2 * EDGE - 8, NTS_CHAR)
    cx = WIDTH / 2
    top = bottom + 10
    spans = "".join(f'<tspan x="{_num(cx)}" dy="{FIRST if i == 0 else LINE}">{escape(t)}</tspan>'
                    for i, t in enumerate(lines))
    leader = (f'<line class="ln" x1="{_num(mid[0])}" y1="{_num(mid[1])}" x2="{_num(mid[0])}" y2="{_num(top - 2)}"/>')
    note = (f'<text class="note" data-note="shortened" x="{_num(cx)}" y="{_num(top)}" text-anchor="middle">'
            f'{spans}</text>')
    return axis + leader + note, top + FIRST + (len(lines) - 1) * LINE + 4


def _label_svg(label):
    spans = []
    for i, text in enumerate(label.lines):
        css = ""
        if label.kind == "part" and i < (label.nts_from if label.nts_from is not None else len(label.lines)):
            css = ' class="nm"'
        elif label.nts_from is not None and i >= label.nts_from:
            css = ' class="nts"'
        elif label.kind == "size" and i == len(label.lines) - 1:
            css = ' class="nm"'
        dy = FIRST if i == 0 else LINE
        spans.append(f'<tspan x="{_num(label.x)}" dy="{dy}"{css}>{escape(text)}</tspan>')
    data = (f' data-part="{label.item}"' if label.kind == "part" else
            f' data-item="{label.item}" data-value="{escape(label.value)}"')
    return (f'<text class="label {label.kind}" x="{_num(label.x)}" y="{_num(label.top)}" text-anchor="start"{data}>'
            + "".join(spans) + "</text>")


def _leader(label):
    """The leader from the label's near edge (above the house: its bottom; below: its top) to its anchor."""
    ax, ay = label.anchor
    x = min(max(ax, label.x + 4), label.x + label.width - 4)
    if label.band == "top":
        y = label.top + label.height + 4
    else:
        y = label.top - 3
    return (f'<line class="ld" x1="{_num(x)}" y1="{_num(y)}" x2="{_num(ax)}" y2="{_num(ay)}"/>'
            f'<circle class="dot" cx="{_num(ax)}" cy="{_num(ay)}" r="2.8"/>')


# ---------------------------------------------------------------- the symbols (ADR-011 (8f))
# Fixed drawings at one fixed size whatever the house's size or the drawing's scale; no number,
# no dimension line. Each carries its name and `drawing.symbol_not_to_scale`.

def tank_symbol(transform="", shadow=None):
    """A water tank on a stand: its artwork spans 44 by 79 drawing units (a 54 by 90 box with its shadow)."""
    return (f'<g class="symbol" data-symbol="water_tank" data-not-to-scale="symbol" transform="{transform}">'
            + (f'<ellipse class="shadow" cx="27" cy="82" rx="26" ry="5" fill="#000" fill-opacity=".25" filter="{shadow}"/>' if shadow else "")
            + '<path class="sy" d="M10 54L6 82M44 54L48 82M17 56L16 77M37 56L38 77M8 68H46" fill="none" stroke="#4d5358" stroke-width="2.4"/>'
            '<rect class="sy" x="5" y="50" width="44" height="5" fill="#7d8389"/>'
            '<path class="sy" d="M9 8V44A18 5 0 0 0 45 44V8Z" fill="#2b3035"/>'
            '<path d="M9 20A18 5 0 0 0 45 20M9 32A18 5 0 0 0 45 32" fill="none" stroke="#5a6066" stroke-width="1.2"/>'
            '<path d="M14 12V42" stroke="#6d757c" stroke-width="3" stroke-linecap="round" opacity=".7"/>'
            '<ellipse class="sy" cx="27" cy="8" rx="18" ry="5" fill="#454b51"/>'
            '<ellipse cx="27" cy="4.5" rx="5" ry="2" fill="#2b3035"/></g>')


def bags_symbol(transform="", shadow=None):
    """A stack of three feed bags: its artwork spans 58 by 39 drawing units (a 68 by 90 box with its shadow)."""
    return (f'<g class="symbol" data-symbol="feed_bags" data-not-to-scale="symbol" transform="{transform}">'
            + (f'<ellipse class="shadow" cx="31" cy="74" rx="34" ry="5" fill="#000" fill-opacity=".25" filter="{shadow}"/>' if shadow else "")
            + '<path class="sy" d="M2 57q0-3 3-3h22q3 0 3 3v13q0 3-3 3h-22q-3 0-3-3z" fill="#efe7d2"/><rect x="6" y="61" width="20" height="4" fill="#3f7a3a"/>'
            '<path class="sy" d="M32 57q0-3 3-3h22q3 0 3 3v13q0 3-3 3h-22q-3 0-3-3z" fill="#efe7d2"/><rect x="36" y="61" width="20" height="4" fill="#3f7a3a"/>'
            '<path class="sy" d="M17 37q0-3 3-3h22q3 0 3 3v13q0 3-3 3h-22q-3 0-3-3z" fill="#efe7d2"/><rect x="21" y="41" width="20" height="4" fill="#3f7a3a"/></g>')


def _symbol_label(symbol, name, lang, x, top, width):
    """The symbol's name (bold) and the fixed not-to-scale line (italic), one text."""
    lines = [(t, "nm") for t in _wrap(name, width)] + [(t, "nts") for t in _wrap(_fixed(SYMBOL_KEY, lang), width, NTS_CHAR)]
    spans = "".join(f'<tspan x="{x}" dy="{FIRST if i == 0 else LINE}" class="{css}">{escape(t)}</tspan>'
                    for i, (t, css) in enumerate(lines))
    return f'<text class="label symbol" data-symbol="{symbol}" x="{x}" y="{_num(top)}">{spans}</text>', FIRST + (len(lines) - 1) * LINE + 4


def _footer(y, lang, uid):
    """Below a thin rule and clear of the house: the water tank and the feed bags as symbols with their
    names and `drawing.symbol_not_to_scale`, then the textures line once. Returns (markup, new bottom)."""
    tank_label, tank_h = _symbol_label("water_tank", _text(TANK_NAME_KEY, lang), lang, 64, y + 18, 112)
    bags_label, bags_h = _symbol_label("feed_bags", _text(BAGS_NAME_KEY, lang), lang, 250, y + 18, 104)
    rule = f'<line class="ln" x1="8" y1="{_num(y)}" x2="352" y2="{_num(y)}"/>'
    soft = f"url(#{pattern_id('soft', uid)})"
    symbols = tank_symbol(f"translate(8 {_num(y + 12)})", soft) + bags_symbol(f"translate(184 {_num(y + 12)})", soft)
    bottom = y + 12 + max(86, 4 + max(tank_h, bags_h))
    lines = _wrap(_fixed(TEXTURES_KEY, lang), WIDTH - 2 * 24, NTS_CHAR)
    top = bottom + 6
    spans = "".join(f'<tspan x="{WIDTH // 2}" dy="{FIRST if i == 0 else LINE}">{escape(t)}</tspan>'
                    for i, t in enumerate(lines))
    textures = (f'<text class="note" data-fixed="textures" x="{WIDTH // 2}" y="{_num(top)}" text-anchor="middle">{spans}</text>')
    return rule + symbols + tank_label + bags_label + textures, top + FIRST + (len(lines) - 1) * LINE + 4


def _fallback(out, labels, missing, lang, unit, scale, value_text, nts, shortened_note, house_bottom, uid, nots):
    """The fallback (ADR-011 (6)): the house with a numbered marker on each
    part and no size labels, and a callout list of the parts and sizes under
    it."""
    markers, rows = [], []
    ordered = sorted(labels, key=lambda l: l.anchor[1])
    y_house = house_bottom + PAD
    for number, label in enumerate(ordered, start=1):
        ax, ay = label.anchor
        markers.append(f'<circle class="mk" cx="{_num(ax)}" cy="{_num(ay)}" r="9"/>'
                       f'<text class="mkt" x="{_num(ax)}" y="{_num(ay + 4.5)}">{number}</text>')
    heading = _text(LIST_HEADING_KEY, lang)
    y = y_house + 14
    rows.append(f'<text class="nm" x="8" y="{_num(y)}">{escape(heading)}</text>')
    for number, label in enumerate(ordered, start=1):
        name = _text(_part_key(label.item), lang)
        extra = f" – {nts}" if label.nts_from is not None else ""
        lines = _wrap(f"{number}  {name}{extra}", WIDTH - 24)
        y += LINE + 3
        spans = "".join(f'<tspan x="{8 if i == 0 else 20}" dy="{0 if i == 0 else LINE}">{escape(t)}</tspan>'
                        for i, t in enumerate(lines))
        rows.append(f'<text class="label part nm" data-part="{label.item}" x="8" y="{_num(y)}">{spans}</text>')
        y += LINE * (len(lines) - 1)
    y += 6
    for item in SIZE_KEYS:
        if item in missing:
            continue
        y += LINE + 3
        rows.append(f'<text class="label size" data-item="{item}" data-value="{value_text(item)}" x="8" y="{_num(y)}">'
                    f'{escape(_text(SIZE_KEYS[item], lang))} {value_text(item)}</text>')
    if shortened_note:
        y += LINE + 8
        rows.append(f'<text class="note" data-note="shortened" x="8" y="{_num(y)}">{escape(shortened_note)}</text>')
    foot, bottom = _footer(y + 14, lang, uid)
    height = bottom + 8
    title = escape(_text(TITLE_KEY, lang))
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" class="house-view fallback" viewBox="0 0 {WIDTH} {_num(height)}" '
            f'width="{WIDTH}" height="{_num(height)}" role="img" lang="{lang}" data-scale="{scale:.4f}" '
            f'data-unit="{unit}"><title>{title}</title><style>{STYLE}</style>')
    return head + "".join(out) + "".join(markers) + "".join(rows) + foot + "</svg>"
