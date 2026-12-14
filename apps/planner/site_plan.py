"""The scaled site plan (I-002 TASK-029, ADR-011 (2)): one inline SVG of the
farmer's land outline with every house and place at its laid-out position
and its overall size, drawn from the plan's stored engine outputs only.

Inputs (ADR-011 (1)): the stored design's laid-out houses and places (type or
place name, position, length and width in metres), the drain strip and the
footprint, the unit, the land length and width the farmer gave, and the
language. The module reads no table and takes no size of its own: every
drawn length is a stored value times the one scale (the root's `data-scale`,
drawing units per metre), and every size label is a stored value in the
farmer's unit (metres, or feet with one decimal). Nothing structural is
drawn or named (BR-003). Nothing is copied from any reference image
(CON-005). The SVG is inline, with no outside resource, image or font file
(ADR-011 (5)) and a style scoped to its own svg (`svg.site-plan`), so it sits
inside an HTML page without restyling it.

What is drawn: the land outline with its length and width in the farmer's
unit, the longer land side across the page; the houses, places and drain
strip at their laid-out positions, the footprint's longer side along the
land's longer side (the engine compares them that way, ADR-024 (3)); the
overrun drawn past the outline when the layout does not fit; a scale bar of
a round length in the farmer's unit; and a numbered marker on each kind of
rectangle with a legend of names and sizes below (a rectangle at this scale
is often too small to carry a name; the legend lists one row for each
distinct kind and size, with a count when there are several).
"""
from fractions import Fraction
from xml.sax.saxutils import escape

from apps.planner import wording
from apps.planner.house_view import (BAGS_NAME_KEY, CHAR, FONT, LINE, NTS_CHAR, ROOF_TILE, SYMBOL_KEY, TANK_NAME_KEY, TEXTURES_KEY,
                                     WIDTH, _fixed, _num, _wrap, bags_symbol, display, scoped, tank_symbol)

LEFT = 26                      # room for the land width's dimension line and its text
RIGHT = 8
TOP = 28                       # room for the land length's dimension line and its text
RADIUS = 9                     # a marker's radius
METRE_PER_FOOT = Fraction(3048, 10000)
NICE = (1, 2, 5)               # the round scale bar lengths: 1, 2, 5, 10, 20, 50, ...

PLACE_KEYS = {"feed_store": "element_feed_store", "manure_shed": "element_manure_shed",
              "water_point": "element_water_point", "clean_entry": "element_clean_entry",
              "water_storage": "drawing.water_tank"}
TYPE_KEYS = {"layers": "type_layers", "broilers": "type_broilers", "kienyeji": "type_kienyeji"}
TITLE_KEY = "drawing.site_title"
LENGTH_KEY = "drawing.land_length"
WIDTH_KEY = "drawing.land_width"
SCALE_KEY = "drawing.scale_bar"
HOUSE_KEY = "drawing.house_site"       # slot [type]
STRIP_KEY = "drawing.drain_strip"

SCOPE = "svg.site-plan "
ROOF_ID = "sp-roof"            # the one pattern: the same iron-sheet texture, at the same tile size, as the house view's roof
# TASK-034 (ADR-011 (8a)): the land green, the houses iron-roof grey with the roof texture, the places in their own
# tone. Each face carries its own tone as its `fill` attribute (FILL); no style rule sets a fill, so none can hide one.
FILL = {"land": "#a9c291", "house": f"url(#{ROOF_ID})", "place": "#e6e0cc", "strip": "#dfe6d2"}
STYLE = (
    "text{font:%dpx sans-serif;stroke:#fff;stroke-width:4px;stroke-linejoin:round;paint-order:stroke}"     # a label's fill is the default black
    ".nm{font-weight:bold}.note{font-style:italic}"
    ".land{stroke:#16211b;stroke-width:2}.house,.place{stroke:#16211b;stroke-width:2}"
    ".strip{stroke:#16211b;stroke-width:1.6;stroke-dasharray:4 3}"
    ".dim{fill:none;stroke:#a3260b;stroke-width:1.8}.bar{fill:none;stroke:#16211b;stroke-width:3}"
    ".ln{fill:none;stroke:#3c4a43;stroke-width:1.2}.sy{stroke:#22272b;stroke-width:1.2}"
    ".mk{fill:#fff;stroke:#16211b;stroke-width:1.2}.mkt{text-anchor:middle;font-weight:bold}"
    % FONT)
STYLE = scoped(STYLE, SCOPE)
DEFS = (f'<defs><pattern id="{ROOF_ID}" width="{ROOF_TILE}" height="{ROOF_TILE}" patternUnits="userSpaceOnUse">'
        f'<rect width="{ROOF_TILE}" height="{ROOF_TILE}" fill="#353c43"/><path d="M1.5 0V6" stroke="#22282d" stroke-width="1.6"/>'
        '<path d="M4.3 0V6" stroke="#5d6872" stroke-width="1.1"/></pattern></defs>')


def _text(key, lang):
    return wording.text(key, lang)


def metres(value, unit):
    """A stored land side (the display string the farmer's unit gave) in metres, exact."""
    return Fraction(str(value)) * (METRE_PER_FOOT if unit == "feet" else 1)


def _bar_length(limit, unit):
    """The largest round length (1, 2, 5, 10, 20, 50 ... of the farmer's
    unit) of at most `limit` metres; returns (number, metres)."""
    per = METRE_PER_FOOT if unit == "feet" else Fraction(1)
    n, power = 1, Fraction(1)
    best = None
    while True:
        for step in NICE:
            candidate = step * power
            if candidate * per <= limit:
                best = candidate
            else:
                return (int(best), best * per) if best is not None else (1, per)
        power *= 10


class _Rect:
    def __init__(self, css, kind, name, x, y, w, h, length, width):
        self.css, self.kind, self.name = css, kind, name
        self.x, self.y, self.w, self.h = x, y, w, h     # layout metres: the stored position and extent
        self.length, self.width = length, width


def _rects(design):
    """Every house, place and the drain strip as stored, in layout metres."""
    out = []
    for h in design["houses"]:
        out.append(_Rect("house", h["type"], h["type"], Fraction(h["x_m"]), Fraction(h["y_m"]),
                         Fraction(h["width_m"]), Fraction(h["length_m"]), Fraction(h["length_m"]),
                         Fraction(h["width_m"])))
    for p in design["places"]:
        out.append(_Rect("place", p["place"], p["place"], Fraction(p["x_m"]), Fraction(p["y_m"]),
                         Fraction(p["width_m"]), Fraction(p["length_m"]), Fraction(p["length_m"]),
                         Fraction(p["width_m"])))
    return out


def render(design, unit, land_length, land_width, lang):
    """The site plan as one `<svg>` string. `design` is the stored step 2
    `design` (laid-out houses and places, drain strip, footprint);
    `land_length` and `land_width` are the stored land sides in the farmer's
    `unit` ("metres" or "feet"); `lang` is "en" or "sw"."""
    if unit not in ("metres", "feet") or lang not in ("en", "sw"):
        raise ValueError("unit metres or feet, language en or sw")
    rects = _rects(design)
    if not rects:
        raise ValueError("a site plan needs at least one house")
    strip = Fraction(design["drain_strip_m"])
    land_a, land_b = metres(land_length, unit), metres(land_width, unit)
    # the longer land side lies across the page (ADR-011 (2))
    long_side, short_side = max(land_a, land_b), min(land_a, land_b)
    across_label = LENGTH_KEY if land_a >= land_b else WIDTH_KEY
    down_label = WIDTH_KEY if land_a >= land_b else LENGTH_KEY
    across_value = land_length if land_a >= land_b else land_width
    down_value = land_width if land_a >= land_b else land_length
    # the layout's run (along x: the houses' row, the band and the strip) and across (along y)
    run = max(r.x + r.w for r in rects) + strip
    cross = max(r.y + r.h for r in rects)
    turned = run < cross          # the footprint's longer side lies along the land's longer side
    foot_h, foot_v = (cross, run) if turned else (run, cross)
    stored_long, stored_short = Fraction(design["footprint_longer_m"]), Fraction(design["footprint_shorter_m"])
    if (max(run, cross), min(run, cross)) != (stored_long, stored_short):
        raise ValueError("the stored footprint does not match the stored positions")
    extent_h, extent_v = max(long_side, foot_h), max(short_side, foot_v)
    scale = (WIDTH - LEFT - RIGHT) / float(extent_h)

    def px(x, y, w, h):
        """A layout rectangle (x, y, along-x size, along-y size) as drawing units."""
        if turned:
            x, y, w, h = y, x, h, w
        return (LEFT + float(x) * scale, TOP + float(y) * scale, float(w) * scale, float(h) * scale)

    out, shapes, symbols = [DEFS], [], []
    land_x, land_y, land_w, land_h = LEFT, TOP, float(long_side) * scale, float(short_side) * scale
    out.append(f'<rect class="land" fill="{FILL["land"]}" x="{LEFT}" y="{TOP}" width="{_num(land_w)}" height="{_num(land_h)}" '
               f'data-land-long-m="{float(long_side):g}" data-land-short-m="{float(short_side):g}"/>')
    # the strip beside the band, then the houses and places on top of it
    strip_rect = None
    if strip > 0:
        band_end = max(r.x + r.w for r in rects)
        strip_rect = _Rect("strip", "drain_strip", "drain_strip", band_end, Fraction(0), strip, cross,
                           strip, cross)
        x, y, w, h = px(strip_rect.x, strip_rect.y, strip_rect.w, strip_rect.h)
        out.append(f'<rect class="strip" fill="{FILL["strip"]}" data-kind="drain_strip" data-width-m="{_num(float(strip))}" '
                   f'x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}"/>')
    for r in rects:
        x, y, w, h = px(r.x, r.y, r.w, r.h)
        out.append(f'<rect class="{r.css}" fill="{FILL[r.css]}" data-kind="{r.kind}" data-x-m="{_num(float(r.x))}" '
                   f'data-y-m="{_num(float(r.y))}" data-length-m="{float(r.length):g}" '
                   f'data-width-m="{float(r.width):g}" x="{_num(x)}" y="{_num(y)}" '
                   f'width="{_num(w)}" height="{_num(h)}"/>')
        shapes.append((r, (x + w / 2, y + h / 2)))
        glyph = _symbol_in(r.kind, x, y, w, h)
        if glyph:
            symbols.append(glyph)
    out.extend(symbols)           # on top of their rectangles, inside them
    overrun = foot_h > long_side or foot_v > short_side       # the layout runs past the outline

    # ---- the land's dimensions: the length across the top, the width down the left
    dim_y = TOP - 8
    out.append(f'<g class="dimension" data-side="across" data-value="{escape(display(long_side, unit))}">'
               f'<line class="dim" x1="{LEFT}" y1="{dim_y}" x2="{_num(LEFT + land_w)}" y2="{dim_y}"/>'
               f'<line class="dim" x1="{LEFT}" y1="{dim_y - 3}" x2="{LEFT}" y2="{dim_y + 3}"/>'
               f'<line class="dim" x1="{_num(LEFT + land_w)}" y1="{dim_y - 3}" x2="{_num(LEFT + land_w)}" y2="{dim_y + 3}"/></g>')
    across_text = f"{_text(across_label, lang)} {display(metres(across_value, unit), unit)}"
    out.append(f'<text class="nm label land-side" data-side="across" x="{LEFT}" y="{dim_y - 6}">{escape(across_text)}</text>')
    dim_x = LEFT - 6
    out.append(f'<g class="dimension" data-side="down" data-value="{escape(display(short_side, unit))}">'
               f'<line class="dim" x1="{dim_x}" y1="{TOP}" x2="{dim_x}" y2="{_num(TOP + land_h)}"/>'
               f'<line class="dim" x1="{dim_x - 3}" y1="{TOP}" x2="{dim_x + 3}" y2="{TOP}"/>'
               f'<line class="dim" x1="{dim_x - 3}" y1="{_num(TOP + land_h)}" x2="{dim_x + 3}" y2="{_num(TOP + land_h)}"/></g>')
    down_text = f"{_text(down_label, lang)} {display(metres(down_value, unit), unit)}"
    out.append(f'<text class="nm label land-side" data-side="down" x="4" y="{TOP}" '
               f'transform="rotate(90 4 {TOP})">{escape(down_text)}</text>')

    # ---- the legend's groups: one row for each distinct kind and size, in the order they appear
    groups = []        # [key, name, count, size text, first centre]
    seen = {}
    for r, centre in shapes:
        key = (r.css, r.kind, r.length, r.width)
        if key not in seen:
            seen[key] = len(groups)
            groups.append([key, _name(r, lang), 0, f"{display(r.length, unit)} × {display(r.width, unit)}", centre])
        groups[seen[key]][2] += 1
    if strip_rect is not None:
        groups.append([("strip", "drain_strip", strip, None), _text(STRIP_KEY, lang), 1, display(strip, unit),
                       px(strip_rect.x, strip_rect.y, strip_rect.w, strip_rect.h)[:2]])
        sx, sy, sw, sh = px(strip_rect.x, strip_rect.y, strip_rect.w, strip_rect.h)
        groups[-1][4] = (sx + sw / 2, sy + sh / 2)

    # ---- numbered markers on the first rectangle of each group (nudged apart)
    placed = []
    markers = []
    for number, (_, _, _, _, centre) in enumerate(groups, start=1):
        cx, cy = centre
        cy = max(cy, TOP + RADIUS)
        cx = min(max(cx, LEFT + RADIUS), WIDTH - RIGHT - RADIUS)
        spot = (cx, cy)
        for dx, dy in ((0, 0), (0, 15), (15, 0), (-15, 0), (0, 30), (15, 15), (-15, 15), (30, 0), (-30, 0), (0, 45)):
            trial = (min(max(cx + dx, LEFT + RADIUS), WIDTH - RIGHT - RADIUS), max(cy + dy, TOP + RADIUS))
            if all((trial[0] - p[0]) ** 2 + (trial[1] - p[1]) ** 2 >= (2 * RADIUS + 1) ** 2 for p in placed):
                spot = trial
                break
        placed.append(spot)
        if spot != (cx, cy) or (cx, cy) != centre:
            markers.append(f'<line class="ln" x1="{_num(spot[0])}" y1="{_num(spot[1])}" x2="{_num(centre[0])}" y2="{_num(centre[1])}"/>')
        markers.append(f'<circle class="mk" data-group="{number}" cx="{_num(spot[0])}" cy="{_num(spot[1])}" r="{RADIUS}"/>'
                       f'<text class="mkt label marker" data-group="{number}" x="{_num(spot[0])}" y="{_num(spot[1] + 3.2)}">{number}</text>')

    # ---- the scale bar below the plan
    # below the plan, and below the land width's text, which runs down the left edge (estimated 6.8 units a character)
    bottom = TOP + max(float(extent_v) * scale, land_h, len(down_text) * CHAR)
    number, bar_m = _bar_length(float(extent_h) * 0.4, unit)
    bar_y = bottom + 16
    bar_w = float(bar_m) * scale
    bar_text = f"{_text(SCALE_KEY, lang)} {number} {'ft' if unit == 'feet' else 'm'}"
    out_bar = (f'<g class="scale-bar" data-length-m="{float(bar_m):g}" data-label="{escape(bar_text)}">'
               f'<line class="bar" x1="{LEFT}" y1="{_num(bar_y)}" x2="{_num(LEFT + bar_w)}" y2="{_num(bar_y)}"/>'
               f'<line class="bar" x1="{LEFT}" y1="{_num(bar_y - 4)}" x2="{LEFT}" y2="{_num(bar_y + 4)}"/>'
               f'<line class="bar" x1="{_num(LEFT + bar_w)}" y1="{_num(bar_y - 4)}" x2="{_num(LEFT + bar_w)}" y2="{_num(bar_y + 4)}"/></g>'
               f'<text class="label scale-text" x="{_num(LEFT + bar_w + 6)}" y="{_num(bar_y + 3.5)}">{escape(bar_text)}</text>')

    # ---- the legend: one row for each group, its number, name, count and size
    rows = []
    y = bar_y + 24
    for number, (_, name, count, size, _) in enumerate(groups, start=1):
        head = f"{count} × {name}" if count > 1 else name
        lines = _wrap(f"{head}: {size}", WIDTH - 30 - RIGHT)
        rows.append(f'<circle class="mk" cx="{LEFT - 6 + 0}" cy="{_num(y - 3)}" r="{RADIUS - 1}"/>'
                    f'<text class="mkt label legend-number" x="{LEFT - 6}" y="{_num(y)}">{number}</text>')
        spans = "".join(f'<tspan x="{LEFT + 8}" dy="{0 if i == 0 else LINE}">{escape(t)}</tspan>'
                        for i, t in enumerate(lines))
        rows.append(f'<text class="label legend" data-group="{number}" data-count="{count}" '
                    f'data-size="{escape(size)}" x="{LEFT + 8}" y="{_num(y)}">{spans}</text>')
        y += LINE * len(lines) + 5
    # the fixed lines: the textures line once, and the symbol line once when a symbol is drawn
    for key in ((TEXTURES_KEY, SYMBOL_KEY) if symbols else (TEXTURES_KEY,)):
        y += 6
        row = _wrap(_fixed(key, lang), WIDTH - 2 * 24, NTS_CHAR)
        spans = "".join(f'<tspan x="{WIDTH // 2}" dy="{13 if i == 0 else LINE}">{escape(t)}</tspan>' for i, t in enumerate(row))
        rows.append(f'<text class="note" data-fixed="{"textures" if key == TEXTURES_KEY else "symbol"}" x="{WIDTH // 2}" '
                    f'y="{_num(y)}" text-anchor="middle">{spans}</text>')
        y += 13 + LINE * (len(row) - 1) + 4
    height = y + 4
    title = escape(_text(TITLE_KEY, lang))
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" class="site-plan" viewBox="0 0 {WIDTH} {_num(height)}" '
            f'width="{WIDTH}" height="{_num(height)}" role="img" lang="{lang}" data-scale="{scale:.4f}" '
            f'data-unit="{unit}" data-overrun="{"yes" if overrun else "no"}" data-turned="{"yes" if turned else "no"}" '
            f'data-houses="{len(design["houses"])}" data-extent-h-m="{float(extent_h):g}" '
            f'data-extent-v-m="{float(extent_v):g}">'
            f'<title>{title}</title><style>{STYLE}</style>')
    return head + "".join(out) + "".join(markers) + out_bar + "".join(rows) + "</svg>"


SYMBOL_OF = {"water_point": "tank", "water_storage": "tank", "feed_store": "bags"}
SYMBOL_BOX = {"tank": (5, 3, 44, 79), "bags": (2, 34, 58, 39)}      # the drawn extent of each symbol's artwork (x, y, w, h)


def _symbol_in(kind, x, y, w, h):
    """A small symbol (the water tank, the feed bags) inside the sized rectangle of a water point, water
    tank or feed store, scaled to fit it with a margin; it adds no size and no number (ADR-011 (8a), (8f))."""
    which = SYMBOL_OF.get(kind)
    if which is None:
        return ""
    bx, by, bw, bh = SYMBOL_BOX[which]
    k = min(w * 0.8 / bw, h * 0.8 / bh)
    if min(bw * k, bh * k) < 4:
        return ""
    tx, ty = x + w / 2 - (bx + bw / 2) * k, y + h / 2 - (by + bh / 2) * k
    transform = f"translate({_num(tx)} {_num(ty)}) scale({k:.3f})"
    return (tank_symbol(transform) if which == "tank" else bags_symbol(transform))


def _name(rect, lang):
    if rect.css == "house":
        return _text(HOUSE_KEY, lang).replace(
            "[type]", _text(TYPE_KEYS[rect.kind], lang) if rect.kind in TYPE_KEYS else rect.kind.capitalize())
    key = PLACE_KEYS.get(rect.kind)
    return _text(key, lang) if key else rect.kind.replace("_", " ").capitalize()   # an unknown kind: a readable name
