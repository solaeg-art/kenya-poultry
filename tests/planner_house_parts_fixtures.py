"""Test-only made-up house-parts versions for T-046 (I-002 TASK-033). Each
version is a copy of the committed made-up tables with house_parts.csv (and,
for the width fixtures, house_sizes.csv) rewritten. All values are made up
(CON-004). Nothing here is shipped."""
import shutil
from pathlib import Path

from apps.planner import fit_tables
from apps.planner.fit_tables import NO_SOURCE, PART_ITEMS

# The committed values, by (type, width): the seven parts in PART_ITEMS order.
COMMITTED = {
    ("layers", "3"): ["2.2", "3", "0.6", "0.9", "1.8", "1.5", "0.9"],
    ("broilers", "4"): ["2.4", "3.2", "0.6", "1", "1.9", "1.5", "1"],
    ("kienyeji", "4"): ["2.5", "3.4", "0.7", "1", "1.9", "1.5", "1"],
}
HEADER = "table,version,checked\nhouse_parts,1,no\ntype,width_m,item,low,typical,high,use\n"
# The step 1 pages at Base-sha 4aedfda: the sha256 of the generated block of
# docs/evidence/TASK-020-evidence.md (52 pages, English and Kiswahili, screen
# and printed), recorded before this task changed anything.
BASE_PAGES_SHA256 = "d7445c204a97233037438a122c0b085c5bd2ce1b16a4358c3ba3f36235790d05"
BASE_PAGES = 52


def rows_of(values=COMMITTED, **changes):
    """CSV rows for `values`; `changes` maps "type|width|item" to a value
    ("no source" gives all three ends that text), or to a (low, typical,
    high, use) tuple."""
    out = []
    for (kind, width), seven in values.items():
        for item, value in zip(PART_ITEMS, seven):
            change = changes.get(f"{kind}|{width}|{item}")
            if change is None:
                low = typical = high = value
                use = "typical"
            elif isinstance(change, tuple):
                low, typical, high, use = change
            else:
                low = typical = high = change
                use = "typical"
            out.append(f"{kind},{width},{item},{low},{typical},{high},{use}")
    return out


def version(root, rows, house_width=None):
    """A folder of the committed tables whose house-parts file holds `rows`.
    `house_width` = (type, width) rewrites that type's house width."""
    directory = Path(root) / "tables"
    shutil.copytree(fit_tables.TABLE_DIR, directory)
    (directory / "house_parts.csv").write_text(HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    if house_width:
        kind, width = house_width
        path = directory / "house_sizes.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines = [f"{kind},width_m,{width},{width},{width},typical" if line.startswith(f"{kind},width_m,") else line
                 for line in lines]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory


def with_width(kind, width, **changes):
    """Rows for one type at another house width (the other types as committed)."""
    values = {k: v for k, v in COMMITTED.items() if k[0] != kind}
    values[(kind, width)] = COMMITTED[next(k for k in COMMITTED if k[0] == kind)]
    return rows_of(values, **changes)


# ADR-011 (7) fixtures at layers width 3 m and 9 m: the eave recorded "no
# source"; dwarf wall 0.5, door 2.0; ridge 3.0 at 3 m and 4.0 at 9 m.
def fixture_two(width, ridge):
    values = {k: v for k, v in COMMITTED.items() if k[0] != "layers"}
    values[("layers", width)] = COMMITTED[("layers", "3")]
    return rows_of(values, **{
        f"layers|{width}|eave_height_m": NO_SOURCE, f"layers|{width}|dwarfwall_height_m": "0.5",
        f"layers|{width}|door_height_m": "2.0", f"layers|{width}|ridge_height_m": ridge})


# name -> (rows, a reason the refusal must name)
BAD_ITEM = ("an item outside the seven part sizes",
            rows_of() + ["layers,3,post_spacing_m,2,2,2,typical"])
MISSING_ROW = ("no row for door_width_m",
               [r for r in rows_of() if not r.startswith("broilers,4,door_width_m")])
DOOR_ABOVE_EAVE = ("the door top (2.5) is not below the eave (2.2)",
                   rows_of(**{"layers|3|door_height_m": "2.5"}))
DOOR_EQUALS_EAVE = ("the door top (2.2) is not below the eave (2.2)",
                    rows_of(**{"layers|3|door_height_m": "2.2"}))
RIDGE_BELOW_EAVE = ("the eave (2.2) is not below the ridge (2.1)",
                    rows_of(**{"layers|3|ridge_height_m": "2.1"}))
NO_ROOM = ("the eave has no room for its placeholder",
           rows_of(**{"layers|3|eave_height_m": NO_SOURCE, "layers|3|dwarfwall_height_m": "0.5",
                      "layers|3|door_height_m": "2.0", "layers|3|ridge_height_m": "2.2"}))
