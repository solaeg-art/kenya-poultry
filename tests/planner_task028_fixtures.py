"""Helpers for TASK-028's tests (T-049): test-only versions of the made-up
rent and lease table, written in the committed table's format, and the
answer sets that give one bird type each choice of the extra answers.
Made-up data only (CON-004)."""
import hashlib
from pathlib import Path

from apps.planner import comparison

TYPES = comparison.TYPES


def write_comparison(directory, rent=None, lease=None, month="2026-12", lease_month=None,
                     version="1"):
    """Write one comparison table version into `directory`. `rent` and
    `lease` are (low, typical, high) strings, or None for a value with no
    source. The rent is the same for every bird type. Returns the folder."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    def ends(value):
        return (comparison.NO_SOURCE,) * 3 if value is None else tuple(str(x) for x in value)

    rows = [("rent_m2", kind, "-", *ends(rent), "typical") for kind in TYPES]
    rows.append(("lease_m2", "all", "-", *ends(lease), "typical"))
    body = ("# made-up test-only comparison table\n"
            "table,version,checked\n"
            f"comparison,{version},no\n"
            "item,type,detail,low,typical,high,use\n"
            + "".join(",".join(r) + "\n" for r in rows)).encode()
    (directory / "comparison.csv").write_bytes(body)
    src = ["value_id,source,confidence,page_or_excerpt,seller,month_checked,borrowed"]
    for item, kind, detail, *_ in rows:
        none = (rent is None) if item == "rent_m2" else (lease is None)
        when = (lease_month or month) if item == "lease_m2" else month
        src.append(",".join([f"{item}|{kind}|{detail}", comparison.NO_SOURCE if none else "made-up-T049",
                             "low", "excerpt", "no", when, "no"]))
    (directory / "comparison.sources.csv").write_text("\n".join(src) + "\n")
    (directory / "comparison.approval.csv").write_text(
        "table,version,fingerprint,approved_by,approved_on,status\n"
        f"comparison,{version},{hashlib.sha256(body).hexdigest()},made-up approver,2026-12-13,"
        "made up and unchecked\n")
    return directory


def typed(base, kind, **changes):
    """The base answer set turned into a plan of one bird type, with changes."""
    values = dict(base)
    for name in ("type_layers", "layers", "flock_start_layers"):
        values.pop(name, None)
    if kind == "layers":
        values.update(type_layers="on", layers="300", flock_start_layers="ready_to_lay")
    elif kind == "broilers":
        values.update(type_broilers="on", broilers="500")
    else:
        values.update(type_kienyeji="on", kienyeji="200", flock_start_kienyeji="day_old_chicks")
    values.update(changes)
    return values
