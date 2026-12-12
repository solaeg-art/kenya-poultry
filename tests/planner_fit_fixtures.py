"""Hand-worked fixtures for the new sizing and fit engine (T-036, I-002
TASK-017). Every expected figure below was worked by hand from the made-up
tables in apps/planner/made_up_tables/ (the working is printed in
docs/evidence/TASK-017-evidence.md). All values are made up (CON-004).

Common answers unless a fixture says otherwise: water piped, power mains,
flock start day-old chicks, warmth warm, ground flat and dry, first-time
keeper. With these answers one layer needs 0.3 m2 of house floor (4 birds
per m2 with 20 percent extra for brooding), one broiler 0.1375 m2, one
kienyeji 0.4 m2; houses are 3 m wide (layers), 4 m wide (broilers and
kienyeji), lengths rounded up to 0.5 m; the places band is 13 m long
across for up to 500 birds, 15 m up to 2,000, 18 m up to 6,000.
"""

BASE = dict(water_source="piped", power="mains", flock_start="day_old_chicks",
            warmth="warm", ground="flat_dry", experience="first_time")


def side(which, amount, unit, area):
    sq = "m2" if unit == "m" else "ft2"
    return {"kind": "side", "side": which, "amount": amount, "unit": unit,
            "area": area, "area_unit": sq}


def area(value, unit):
    return {"kind": "area", "area": value, "area_unit": "m2" if unit == "metres" else "ft2"}


# name, unit, land length, land width, birds asked, answers changed,
# expected: case, birds placed, share, about_more, asked footprint (m)
LAND_FIXTURES = [
    # layers: one side too narrow, then both sides over
    ("layers narrow m", "metres", 20, 10, {"layers": 400}, {}, 2, {"layers": 200}, "1/2", side("wider", 1, "m", 20), (20, 11)),
    ("layers narrow ft", "feet", 66, 32, {"layers": 400}, {}, 2, {"layers": 200}, "1/2", side("wider", 5, "ft", 270), (20, 11)),
    ("layers area m", "metres", 15, 8, {"layers": 400}, {}, 2, {"layers": 150}, "3/8", area(100, "metres"), (20, 11)),
    ("layers area ft", "feet", 50, 26, {"layers": 400}, {}, 2, {"layers": 150}, "3/8", area(1069, "feet"), (20, 11)),
    ("layers all fit m", "metres", 20, 8, {"layers": 200}, {}, 1, {"layers": 200}, "1/1", None, (20, 7)),
    # broilers
    ("broilers longer m", "metres", 13, 9, {"broilers": 400}, {}, 2, {"broilers": 378}, "189/200", side("longer", 1, "m", 9), (14, 8)),
    ("broilers longer ft", "feet", 43, 30, {"broilers": 400}, {}, 2, {"broilers": 378}, "189/200", side("longer", 3, "ft", 88), (14, 8)),
    ("broilers narrow m", "metres", 15, 11, {"broilers": 800}, {}, 2, {"broilers": 436}, "109/200", side("wider", 3, "m", 45), (15, 14)),
    ("broilers area m", "metres", 13, 9, {"broilers": 800}, {}, 2, {"broilers": 378}, "189/400", area(93, "metres"), (15, 14)),
    ("broilers area ft", "feet", 43, 30, {"broilers": 800}, {}, 2, {"broilers": 378}, "189/400", area(971, "feet"), (15, 14)),
    # kienyeji
    ("kienyeji narrow m", "metres", 15, 10, {"kienyeji": 300}, {}, 2, {"kienyeji": 150}, "1/2", side("wider", 3, "m", 45), (15, 13)),
    ("kienyeji narrow ft", "feet", 50, 33, {"kienyeji": 300}, {}, 2, {"kienyeji": 150}, "1/2", side("wider", 10, "ft", 483), (15, 13)),
    ("kienyeji area m", "metres", 15, 9, {"kienyeji": 400}, {}, 2, {"kienyeji": 150}, "3/8", area(125, "metres"), (20, 13)),
    ("kienyeji area ft", "feet", 50, 30, {"kienyeji": 400}, {}, 2, {"kienyeji": 150}, "3/8", area(1299, "feet"), (20, 13)),
    # mixes: every type is cut by the same largest fitting share, rounded down
    ("mix all fit", "metres", 20, 12, {"layers": 200, "kienyeji": 100}, {}, 1, {"layers": 200, "kienyeji": 100}, "1/1", None, (20, 12)),
    ("mix longer m", "metres", 16, 12, {"layers": 200, "kienyeji": 100}, {}, 2, {"layers": 160, "kienyeji": 80}, "4/5", side("longer", 4, "m", 48), (20, 12)),
    ("mix longer ft", "feet", 52, 40, {"layers": 200, "kienyeji": 100}, {}, 2, {"layers": 155, "kienyeji": 77}, "31/40", side("longer", 14, "ft", 545), (20, 12)),
    ("mix three types m", "metres", 18, 14, {"layers": 200, "broilers": 200, "kienyeji": 100}, {}, 2,
     {"layers": 140, "broilers": 140, "kienyeji": 70}, "7/10", area(88, "metres"), (20, 17)),
    ("mix narrow m", "metres", 20, 11, {"layers": 200, "kienyeji": 100}, {}, 3, {"layers": 200, "kienyeji": 100}, "1/1", side("wider", 1, "m", 20), (20, 12)),
    ("mix narrow ft", "feet", 66, 36, {"layers": 200, "kienyeji": 100}, {}, 3, {"layers": 200, "kienyeji": 100}, "1/1", side("wider", 4, "ft", 223), (20, 12)),
    # water none: the storage the table gives pushes the places band to 15 m
    ("water piped fits", "metres", 14, 7, {"layers": 100}, {}, 1, {"layers": 100}, "1/1", None, (13, 7)),
    ("water none too long", "metres", 14, 7, {"layers": 100}, {"water_source": "none"}, 3, {"layers": 100}, "1/1", side("longer", 1, "m", 7), (15, 7)),
    # a fit that is not monotone: 300 layers need one 30 m house and do not fit
    # 18 m x 14 m, but 301 need two houses of 15 and 15.5 m and do; 360 is the
    # most that fits (two 18 m houses), so 9/10 of 400, not a smaller cut
    ("layers non-monotone 400", "metres", 18, 14, {"layers": 400}, {}, 2, {"layers": 360}, "9/10", side("longer", 2, "m", 28), (20, 11)),
    ("layers non-monotone 300", "metres", 18, 14, {"layers": 300}, {}, 2, {"layers": 180}, "3/5", side("longer", 12, "m", 168), (30, 7)),
    ("broilers non-monotone 600", "metres", 18, 14, {"broilers": 600}, {}, 2, {"broilers": 523}, "523/600", side("longer", 3, "m", 42), (21, 9)),
    # 300 layers with 25 kienyeji on 18 m x 12 m: the largest fit is 60 percent
    # (180 layers, 15 kienyeji); 15 is under 20, so case 3 for the numbers asked
    ("60 percent end to end", "metres", 18, 12, {"layers": 300, "kienyeji": 25}, {}, 3, {"layers": 300, "kienyeji": 25}, "1/1", side("longer", 12, "m", 144), (30, 12)),
    # broilers whose single row is too narrow for any cut: case 3, one side
    ("broilers narrow case 3", "metres", 14, 7, {"broilers": 400}, {}, 3, {"broilers": 400}, "1/1", side("wider", 1, "m", 14), (14, 8)),
]

# Land far too small: 5 m by 4 m, or 16 ft by 13 ft. Case 3 for the birds asked.
# name, birds asked, footprint asked, extra area in m2, extra area in ft2
TOO_SMALL = [
    ("layers", {"layers": 100}, (13, 7), 71, 772),
    ("broilers", {"broilers": 100}, (13, 8), 84, 912),
    ("kienyeji", {"kienyeji": 100}, (13, 8), 84, 912),
    ("mix", {"layers": 100, "kienyeji": 100}, (13, 12), 136, 1472),
    ("kienyeji 25", {"kienyeji": 25}, (13, 8), 84, 912),
    ("layers 5000", {"layers": 5000}, (73, 29.5), 2134, 22973),
]

# 20-bird floor and smallest-house fixtures on real land (metres)
FLOOR_FIXTURES = [
    # land 13 x 12 m: the largest fitting share is 65 percent (130 layers), which
    # puts 25 kienyeji at 16 birds, under 20: case 3 for the numbers asked
    ("under 20 birds", "metres", 13, 12, {"layers": 200, "kienyeji": 25}, 3, {"layers": 200, "kienyeji": 25}),
    ("under 20 birds ft", "feet", 44, 40, {"layers": 200, "kienyeji": 25}, 3, {"layers": 200, "kienyeji": 25}),
    # the same share puts 90 broilers at 58, over 20 but under the 64 the smallest broiler house holds
    ("under smallest house", "metres", 13, 12, {"layers": 200, "broilers": 90}, 3, {"layers": 200, "broilers": 90}),
    # 100 broilers at 65 is 65, at or above 64: case 2
    ("at the smallest house", "metres", 13, 12, {"layers": 200, "broilers": 100}, 2, {"layers": 130, "broilers": 65}),
]
