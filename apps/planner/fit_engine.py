"""The sizing and fit engine (ADR-024): houses, places, layout, how much
fits the land, and "about X more", from the new made-up tables.

It is reached from no page, view, URL, job or setting; the old engine.py
stays in use until TASK-019. Sums are exact (fractions), whole birds and
table steps; metres are the engine's own unit and feet are converted.
There is no money here (TASK-018).

Layout (ADR-024 (3)), a fixed rule: the houses stand side by side in the
order layers, broilers, kienyeji with the table's gap; each house's width
runs along the row and its length across it. The places stand in one band
after the houses row (the table's band gap), stacked across in the ground
table's order with the table's place gap, with the drain strip beside the
band. Footprint: run = sum of house widths + house gaps + band gap + band
depth (widest place) + drain strip; across = the longer of the longest
house and the band. The footprint's longer and shorter dimensions are
compared with the land's longer and shorter sides.
"""
from decimal import Decimal
from fractions import Fraction
from math import ceil, floor

from .fit_tables import HOUSE_PARTS, NO_SOURCE, PART_ITEMS, TableSet

TYPES = ("layers", "broilers", "kienyeji")
METRE_PER_FOOT = Fraction(3048, 10000)
BROILER_START = "day_old_chicks"
UNITS = ("metres", "feet")


def _dec(value):
    """An exact decimal from a fraction that terminates."""
    value = Fraction(value)
    out = Decimal(value.numerator) / Decimal(value.denominator)
    if Fraction(out) != value:
        raise ValueError(f"{value} has no exact decimal")
    return out


def _round_up(value, step):
    return ceil(Fraction(value) / step) * step


def _parts(tables, kind):
    """The seven part sizes of a type's house design at its width, each at
    the end the house-parts row's `use` column names (ADR-024 (1a)). A value
    recorded "no source" stays "no source", never a number."""
    key = (kind, tables.text("house_sizes", kind, "width_m"))
    out = {}
    for item in PART_ITEMS:
        value = tables.text(HOUSE_PARTS, *key, item)
        out[item] = value if value == NO_SOURCE else _dec(Fraction(value))
    return out


def _per_type(tables, kind, birds, start):
    """Sizes for one type: its houses for `birds` birds at the flock start."""
    width = tables.number("house_sizes", kind, "width_m")
    smallest = tables.number("house_sizes", kind, "smallest_length_m")
    largest = tables.number("house_sizes", kind, "largest_length_m")
    step = tables.number("house_sizes", kind, "step_m")
    density = tables.number("density", kind, "birds_per_m2")
    extra = tables.number("flock_start", kind, start, "extra_floor_pct")
    capacity = floor(width * largest * density * 100 / (100 + extra))
    count = ceil(Fraction(birds, capacity))
    each, over = divmod(birds, count)
    houses = []
    for i in range(count):
        n = each + (1 if i < over else 0)
        area = Fraction(n) / density * (100 + extra) / 100
        length = max(smallest, _round_up(area / width, step))
        houses.append({"birds": n, "length_m": length, "width_m": width})
    floor_area = sum(h["length_m"] * h["width_m"] for h in houses)
    return houses, floor_area, extra


def smallest_birds(tables, kind):
    """Fewest birds a plan may hold for a type: 20, or the birds the
    smallest house holds at the table density if that is more."""
    density = tables.number("density", kind, "birds_per_m2")
    area = (tables.number("house_sizes", kind, "width_m")
            * tables.number("house_sizes", kind, "smallest_length_m"))
    return max(int(tables.number("bird_range", "min_birds")), ceil(area * density))


def _layout(tables, birds, answers):
    """The houses, places and footprint for one bird set (birds: type ->
    whole birds, only types above zero). Nothing here decides fit."""
    houses_out, types_out = [], {}
    for kind in TYPES:
        n = birds.get(kind, 0)
        if n <= 0:
            continue
        start = BROILER_START if kind == "broilers" else answers["flock_start"]
        houses, floor_area, extra = _per_type(tables, kind, n, start)
        pct = tables.number("ventilation", kind, answers["warmth"], "opening_pct_of_floor")
        opening = _round_up(floor_area * pct / 100, Fraction(1, 100))
        parts = _parts(tables, kind)
        types_out[kind] = {
            "birds": n, "flock_start": start, "extra_floor_pct": _dec(extra),
            "brooding_weeks": _dec(tables.number("flock_start", kind, start, "brooding_weeks")),
            "houses": [dict(h, length_m=_dec(h["length_m"]), width_m=_dec(h["width_m"]))
                       for h in houses],
            "house_parts": parts,
            "floor_area_m2": _dec(floor_area),
            "ventilation_opening_pct": _dec(pct),
            "ventilation_opening_m2": _dec(opening),
            "warmth_method": tables.text("warmth_method", answers["power"], start, "method"),
            "warmth_needs_power": tables.text("warmth_method", answers["power"], start, "needs_power"),
        }
        houses_out += [(kind, h) for h in houses]

    total = sum(birds.values())
    places = []
    for place in ("feed_store", "manure_shed", "water_point", "clean_entry"):
        limits = sorted(int(k[1]) for k in tables.keys("places") if k[0] == place and k[2] == "length_m")
        limit = next((x for x in limits if x >= total), None)
        if limit is None:
            raise ValueError(f"no {place} size for {total} birds")
        places.append((place, tables.number("places", place, str(limit), "length_m"),
                       tables.number("places", place, str(limit), "width_m")))
    litres = None
    if answers["water_source"] == "none":
        days = tables.number("water_storage", "all", "0", "storage_days")
        litres = sum(Fraction(n) * tables.number("water_storage", k, "0", "litres_per_bird_day")
                     for k, n in birds.items() if n > 0) * days
        steps = sorted(int(k[1]) for k in tables.keys("water_storage")
                       if k[0] == "all" and k[2] == "tank_length_m")
        biggest = steps[-1]
        if litres > biggest:
            tanks = [biggest] * ceil(litres / biggest)
        else:
            tanks = [next(x for x in steps if x >= litres)]
        for up in tanks:
            places.append(("water_storage",
                           tables.number("water_storage", "all", str(up), "tank_length_m"),
                           tables.number("water_storage", "all", str(up), "tank_width_m")))
    ground = answers["ground"]
    places.sort(key=lambda p: int(tables.number("placement", ground, p[0], "order")))
    house_gap = tables.number("layout", "house_gap_m")
    band_gap = tables.number("layout", "band_gap_m")
    place_gap = tables.number("layout", "place_gap_m")
    strip = tables.number("drainage", ground, "drain_strip_m")

    x = Fraction(0)
    laid_houses = []
    for kind, h in houses_out:
        laid_houses.append({"type": kind, "x_m": _dec(x), "y_m": Decimal(0),
                            "length_m": _dec(h["length_m"]), "width_m": _dec(h["width_m"])})
        x += h["width_m"] + house_gap
    row_run = x - house_gap
    row_across = max(h["length_m"] for _, h in houses_out)
    band_x = row_run + band_gap
    band_depth = max(p[2] for p in places)
    y = Fraction(0)
    laid_places = []
    for name, length, width in places:
        laid_places.append({
            "place": name, "x_m": _dec(band_x), "y_m": _dec(y),
            "length_m": _dec(length), "width_m": _dec(width),
            "side": tables.text("placement", ground, name, "side")})
        y += length + place_gap
    band_across = y - place_gap
    run = band_x + band_depth + strip
    across = max(row_across, band_across)
    longer, shorter = max(run, across), min(run, across)
    layout = {
        "houses": laid_houses, "places": laid_places, "drain_strip_m": _dec(strip),
        "drainage_note": tables.text("drainage", ground, "note_key"),
        "footprint_longer_m": _dec(longer), "footprint_shorter_m": _dec(shorter),
        "footprint_area_m2": _dec(longer * shorter),
    }
    extra = {"types": types_out, "layout": layout,
             "water_storage_litres": None if litres is None else _dec(litres),
             "_fp": (longer, shorter)}
    return extra


def decide_cut(asked, fits, minimums):
    """Case 1, 2 or 3 (ADR-024 (6)). `fits` takes a bird set (type ->
    whole birds, zero allowed) and says whether it fits (any rule; it need
    not get harder as birds are added).
    Case 1: all asked fit. Case 2: the largest share s of the asked, every
    type at floor(s x asked), that fits with each type at or above its
    minimum. When the largest fitting share puts a type under its minimum
    (20 birds, or the smallest house) it is case 3 for the birds asked, as
    v026 "How much fits" says; a smaller share is not tried. The result is
    the birds at that share and the share (the exact fraction k/asked at
    which that bird set is first reached).
    Case 3: no such share; the plan is for the birds asked. Returns
    (case, share, birds)."""
    asked = dict(asked)
    if fits(asked):
        return 1, Fraction(1), asked
    # A plain scan from the whole share down, stopping at the first fit. It
    # does not assume the fit only gets harder as birds are added: more
    # birds can mean more, shorter houses, which can fit where fewer birds
    # in one long house do not.
    shares = sorted({Fraction(k, n) for n in asked.values() for k in range(1, n + 1)}, reverse=True)
    for share in shares:
        cut = {k: floor(share * n) for k, n in asked.items()}
        if any(cut[k] < minimums[k] for k in asked):
            return 3, Fraction(1), asked  # a smaller share only has fewer birds
        if fits(cut):
            return 2, share, cut
    return 3, Fraction(1), asked


def _land(unit, length, width):
    if unit not in UNITS:
        raise ValueError(f"unit must be one of {UNITS}")
    scale = METRE_PER_FOOT if unit == "feet" else Fraction(1)
    a, b = Fraction(str(length)) * scale, Fraction(str(width)) * scale
    if a <= 0 or b <= 0:
        raise ValueError("land sides must be above zero")
    return max(a, b), min(a, b)


def _in_unit(unit, metres=None, area=None):
    """A length (metres) or an area (square metres) in the farmer's unit,
    rounded up to a whole number."""
    if unit == "feet":
        return ceil(Fraction(metres) / METRE_PER_FOOT) if metres is not None \
            else ceil(Fraction(area) / METRE_PER_FOOT ** 2)
    return ceil(Fraction(metres)) if metres is not None else ceil(Fraction(area))


def _about_more(unit, footprint, land):
    """None when it fits. One side over: "about N m (or ft) wider or
    longer" with the extra area after it. Both over: the extra area."""
    (f1, f2), (l1, l2) = footprint, land
    over1, over2 = f1 > l1, f2 > l2
    if not (over1 or over2):
        return None
    sq = "m2" if unit == "metres" else "ft2"
    short = "m" if unit == "metres" else "ft"
    if over1 and over2:
        return {"kind": "area", "area": _in_unit(unit, area=f1 * f2 - l1 * l2), "area_unit": sq}
    if over1:
        side, excess, other = "longer", f1 - l1, l2
    else:
        side, excess, other = "wider", f2 - l2, l1
    return {"kind": "side", "side": side, "amount": _in_unit(unit, metres=excess),
            "unit": short, "area": _in_unit(unit, area=excess * other), "area_unit": sq}


def plan(land_unit, land_length, land_width, birds, *, water_source, power,
         flock_start, warmth, ground, experience, tables=None):
    """The whole result for one answer set. `birds` maps a bird type
    (layers, broilers, kienyeji) to the whole birds asked, 20 to 5,000
    each; one to three types."""
    tables = tables or TableSet()
    answers = {"water_source": water_source, "power": power, "flock_start": flock_start,
               "warmth": warmth, "ground": ground, "experience": experience}
    lo, hi = (int(tables.number("bird_range", "min_birds")),
              int(tables.number("bird_range", "max_birds")))
    asked = {k: birds[k] for k in TYPES if k in birds}
    if not asked or set(birds) - set(TYPES):
        raise ValueError("one to three of layers, broilers, kienyeji")
    for kind, n in asked.items():
        if not isinstance(n, int) or isinstance(n, bool) or not lo <= n <= hi:
            raise ValueError(f"{kind}: whole birds from {lo} to {hi}")
    land = _land(land_unit, land_length, land_width)

    def fits(vec):
        vec = {k: n for k, n in vec.items() if n > 0}
        if not vec:
            return True
        f1, f2 = _layout(tables, vec, answers)["_fp"]
        return f1 <= land[0] and f2 <= land[1]

    minimums = {k: smallest_birds(tables, k) for k in asked}
    case, share, placed = decide_cut(asked, fits, minimums)

    result = _layout(tables, placed, answers)
    footprint_asked = result["_fp"] if placed == asked else _layout(tables, asked, answers)["_fp"]
    del result["_fp"]
    result.update({
        "case": case,
        "land_unit": land_unit,
        "asked": asked,
        "birds": placed,
        "share": f"{share.numerator}/{share.denominator}",
        "smallest_birds": minimums,
        "footprint_asked_longer_m": _dec(footprint_asked[0]),
        "footprint_asked_shorter_m": _dec(footprint_asked[1]),
        "about_more": _about_more(land_unit, footprint_asked, land) if case != 1 else None,
        "experience_roadmap_key": tables.text("experience", experience, "roadmap_key"),
    })
    result["versions"] = tables.versions()
    return result
