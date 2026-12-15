"""TASK-034 (I-002, the drawing restyle): the list of every made-up drawing fixture the suite holds, so the
new checks (tests/test_planner_task034.py) and the stand-alone browser measurements
(docs/evidence/TASK-034/) take every one of them and a fixture they did not take fails the run (AC3).
A fixture is a drawing (a site plan or a house view) in one language, or a whole step 2 page with its
drawing block. Made-up data only (CON-004). Nothing here ships."""
import tempfile

from apps.planner import views
from apps.planner.fit_tables import NO_SOURCE
from tests import planner_house_parts_fixtures as hp
from tests import planner_house_view_fixtures as hvx
from tests import planner_task029_fixtures as t29
from tests.planner_plan_fixtures import BASE, case_by_name

LANGS = ("en", "sw")
# Plans other test files confirm to reach step 2 (TASK-028's and TASK-030's pages): small_flock and land_too_small.
OTHER_STEP2_PLANS = {name: case_by_name(name) for name in ("small_flock", "land_too_small")}
ALL_PLANS = {**t29.FITTING, **t29.LAND_SHORT, **t29.MONEY_ONLY_SHORT, **t29.LARGE_FLOCK, **t29.LARGEST_MIX,
             **t29.SPIKE_013_MIX, **OTHER_STEP2_PLANS}
_CACHE = {}


def plan_cases():
    """Every made-up plan: the TASK-029 and T-053 plans, SPIKE-013's mix, and ADR-011 (7)'s fixtures (i) and (ii)
    (a no-source ridge; a no-source eave at 3 m and 9 m): [(name, answers, tables directory or None)]."""
    if "plans" not in _CACHE:
        wide = {**BASE, "length": "80", "width": "40"}
        cases = [(name, values, None) for name, values in ALL_PLANS.items()]
        cases.append(("fixture_i", BASE, hp.version(tempfile.mkdtemp(), hp.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE}))))
        for width, ridge in (("3", "3.0"), ("9", "4.0")):
            cases.append((f"fixture_ii_{width}m", wide, hp.version(tempfile.mkdtemp(), hp.fixture_two(width, ridge),
                                                                    house_width=("layers", width))))
        _CACHE["plans"] = cases
    return _CACHE["plans"]


def pages():
    """Every plan's step 2 page in both languages: [{name, lang, html, top, s2}] (the page as the build lays it out)."""
    if "pages" not in _CACHE:
        out = []
        for name, values, directory in plan_cases():
            s2 = t29.outputs(values, directory)
            for lang in LANGS:
                top = t29.top_lines(s2, lang) if s2["base"]["case"] == 3 else []
                out.append({"name": f"page-{name}-{lang}", "plan": name, "lang": lang, "s2": s2,
                            "html": t29.partial_page(s2, lang), "top": top})
        _CACHE["pages"] = out
    return _CACHE["pages"]


def drawings():
    """Every drawing of every fixture: the site plan and each house view of each page (as the page holds
    them), and the house-view samples of T-045 (the eight, fixtures (i) and (ii), the fallback), the
    smallest and the largest house of each type, and the site plans of TASK-029.
    [{name, lang, kind ("site-plan" or "house-view"), svg, plan (a plan name or None)}]"""
    if "drawings" not in _CACHE:
        out = []
        for page in pages():
            block = views._drawing_block(page["lang"], page["s2"], page["top"])
            out.append({"name": f"{page['name']}-site", "lang": page["lang"], "kind": "site-plan",
                        "svg": str(block["site"]), "plan": page["plan"]})
            for kind, view in zip(page["s2"]["kinds"], block["views"]):
                if view["svg"]:
                    out.append({"name": f"{page['name']}-{kind}", "lang": page["lang"], "kind": "house-view",
                                "svg": str(view["svg"]), "plan": page["plan"]})
        for group in (hvx.samples(), hvx.fixture_ii_samples(), hvx.fallback_samples(), hvx.type_samples(),
                      hvx.site_plan_samples()):
            for s in group:
                out.append({"name": s["name"], "lang": s["lang"], "svg": s["svg"], "plan": None, "sample": s,
                            "kind": "site-plan" if s["name"].startswith("site-") else "house-view"})
        _CACHE["drawings"] = out
    return _CACHE["drawings"]
