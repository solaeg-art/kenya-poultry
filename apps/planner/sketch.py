"""The plan sketch, drawn by planner code from the plan's rule numbers
(CON-005, ADR-004): one inline SVG site plan at ONE scale (the same
number of drawing units per metre everywhere) — the land outline with
its dimensions on two sides, the house as a long rectangle along the
long side at its rule size, the four places at their rule sizes, the
feed store and water point beside the house (bottom row), the manure
shed away from the house and the clean entry at the way in (top row,
with the water point upslope on sloping and wet ground), a simple north
arrow and a scale bar. Labels are in the page's language; the fills are
soft with dark outlines for contrast. No image, no image asset, no
outside resource, nothing from any reference image and no cage anywhere
(CON-005, FR-002); the markup stays light for phone data (NFR-001). No
structural size and no siting distance appears anywhere (BR-003,
BR-008).
"""
from decimal import Decimal

from apps.planner import wording

# The one scale of the drawing (drawing units per metre) and the margin
# around the land for the dimension labels, north arrow and scale bar.
SCALE = 20
MARGIN = 34

# The placement rows and the sketch edge each one is drawn along.
BOTTOM = "bottom"
TOP = "top"
ENTRY = "entry"


def _plain(value):
    """One size in metres or drawing units, with no trailing zeros."""
    number = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _units(metres):
    """Metres at the drawing's one scale."""
    return _plain(Decimal(str(metres)) * SCALE)


def _size(length, width):
    return f"{_plain(length)} × {_plain(width)} m"


def render(elements, land_length, land_width, house_length, house_width, lang):
    """The sketch markup: the land outline, the house along the long
    side, the four placed elements, the dimension labels, the north
    arrow and a 5 m scale bar — every drawn length proportional to the
    rule number it draws, at the one scale. The svg carries the class
    the page's CSS targets (site) and no fixed size attributes: it fits
    the phone through the CSS width. Each label (name and size, two
    lines) sits inside its shape when it fits there, otherwise just
    outside the land, every outside label on its own line below or above
    the land, so no two labels overlap and all stay inside the viewBox
    (the no-overlap test estimates a label's width as 0.6 × 11 px per
    character). Safe HTML built here; the caller marks it safe."""
    land_length = Decimal(str(land_length))
    land_width = Decimal(str(land_width))
    house_length = Decimal(str(house_length))
    house_width = Decimal(str(house_width))
    long_side = land_length if land_length >= land_width else land_width
    short_side = land_width if land_length >= land_width else land_length
    px = Decimal(SCALE)  # drawing units per metre

    def rect(css, x, y, w, h):
        return (f'<rect class="{css}" x="{_units(x)}" y="{_units(y)}" '
                f'width="{_units(w)}" height="{_units(h)}"/>')

    def text(line, x_px, y_px, anchor):
        return (f'<text class="lbl" x="{_plain(x_px)}" y="{_plain(y_px)}" '
                f'text-anchor="{anchor}">{line}</text>')

    parts = [rect("land", 0, 0, long_side, short_side)]
    shapes = []  # (wording key, centre x px, centre y px, w m, h m, row)
    # the house: bottom-left, along the long side
    hx, hy = Decimal(0), short_side - house_width
    parts.append(rect("house", hx, hy, house_length, house_width))
    shapes.append(("element_house", hx + house_length / 2, hy + house_width / 2,
                   house_length, house_width, BOTTOM))
    # the four places, in their placement rows
    x = house_length
    for element in elements:
        width = Decimal(str(element["width_m"]))
        length = Decimal(str(element["length_m"]))
        css = f"el el-{element['element']}"
        if element["row"] == BOTTOM:
            ex, ey = x, short_side - width
            x = x + length
        elif element["side"] == ENTRY:
            ex, ey = long_side - length, Decimal(0)
        else:
            ex, ey = Decimal(0), Decimal(0)
        parts.append(rect(css, ex, ey, length, width))
        shapes.append(("element_" + element["element"], ex + length / 2,
                       ey + width / 2, length, width, element["row"]))

    # --- labels: two lines (name, size), inside when they fit
    CHAR = Decimal("6.6")   # 0.6 × the 11 px font, per character
    LINE = Decimal("13")    # baseline to baseline within one label
    PITCH = Decimal("28")   # baseline to baseline between labels
    top_blocks = []         # (name, size, centre x px)
    bottom_blocks = []

    def add_label(name, size_text, cx_m, cy_m, w_m, h_m, row):
        need = max(Decimal(len(name)), Decimal(len(size_text))) * CHAR
        if (need <= w_m * px - Decimal("13")
                and h_m * px >= Decimal("28")):
            cx, cy = cx_m * px, cy_m * px
            parts.append(text(name, cx, cy - Decimal(2), "middle"))
            parts.append(text(size_text, cx, cy - Decimal(2) + LINE, "middle"))
        elif row == TOP:
            top_blocks.append((name, size_text, cx_m * px))
        else:
            bottom_blocks.append((name, size_text, cx_m * px))

    for key, cx, cy, w, h, row in shapes:
        add_label(wording.text(key, lang), _size(w, h), cx, cy, w, h, row)

    # --- the drawing frame: margins sized to the outside labels, so
    # every label stays inside the viewBox
    land_w_px = long_side * px
    land_h_px = short_side * px
    short_label = f"{_plain(short_side)} m"
    # the short side's dimension label sits right of the land: the right
    # margin is wide enough for it
    right_margin = max(Decimal(MARGIN), len(short_label) * CHAR + Decimal(10))
    width_units = Decimal(MARGIN) + land_w_px + right_margin
    margin_top = max(Decimal(MARGIN), Decimal(10) + PITCH * len(top_blocks))

    def emit_outside(blocks, above):
        """Each outside label on its own line above (top margin) or below
        (bottom margin) the land, centred on its shape but clamped so the
        label stays inside the viewBox: the private line per label means
        no two labels overlap."""
        baselines = []
        for index, (name, size_text, cx) in enumerate(blocks):
            if above:
                # the size line sits clear of the land's edge, the name
                # one line above it
                base = -(Decimal(8) + PITCH * index) - LINE
            else:
                base = land_h_px + Decimal(14) + PITCH * index
            box_w = max(Decimal(len(name)), Decimal(len(size_text))) * CHAR
            x0 = cx - box_w / 2
            x0 = max(Decimal(2), min(x0, width_units - box_w - Decimal(2)))
            centre = x0 + box_w / 2
            parts.append(text(name, centre, base, "middle"))
            parts.append(text(size_text, centre, base + LINE, "middle"))
            baselines.append(base + LINE)
        return baselines

    emit_outside(top_blocks, above=True)
    baselines = emit_outside(bottom_blocks, above=False)
    cursor = (baselines[-1] + PITCH if baselines
              else land_h_px + Decimal(14))
    # the land's dimensions on two sides: the long side below the land,
    # the short side to its right
    parts.append(text(f"{_plain(long_side)} m", land_w_px / 2, cursor, "middle"))
    parts.append(text(short_label, land_w_px + Decimal(4),
                      land_h_px / 2, "start"))
    # a 5 m scale bar below the land, with its label
    cursor = cursor + PITCH
    parts.append(
        f'<line class="scale" x1="{_plain(Decimal(0))}" y1="{_plain(cursor)}" '
        f'x2="{_plain(Decimal(5) * px)}" y2="{_plain(cursor)}"/>')
    parts.append(text("5 m", Decimal("2.5") * px, cursor + Decimal(12), "middle"))
    # a simple north arrow at the right, below the scale bar's line
    cursor = cursor + PITCH
    nx = land_w_px + Decimal(8)
    parts.append(
        f'<polygon class="north" points="{_plain(nx + Decimal(2))},{_plain(cursor)} '
        f'{_plain(nx)},{_plain(cursor + Decimal(10))} '
        f'{_plain(nx + Decimal(4))},{_plain(cursor + Decimal(10))}"/>')
    parts.append(text("N", nx + Decimal(1), cursor + Decimal(21), "middle"))
    height_units = margin_top + land_h_px + cursor + Decimal(27)
    return (
        f'<svg class="site" viewBox="0 0 {_plain(width_units)} '
        f'{_plain(height_units)}" role="img">'
        f'<g transform="translate({MARGIN},{_plain(margin_top)})">'
        + "".join(parts) + "</g></svg>")
