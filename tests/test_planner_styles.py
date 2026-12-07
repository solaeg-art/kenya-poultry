"""TASK-009 (T-020) AC7, the automated part: the limits of I-002's added
style lines in the shared templates (ADR-015 v005, Q-107 a).

Both fit blocks reach their elements only through the planner's hidden
marker with the general sibling combinator, set only the listed
properties at or above their floors, use no functional pseudo-class, and
sit in the shared templates at the exact bounds; the marker class is
spelled only in the planner's own partial and in those two blocks. The
shapes that can be checked without git history are checked here; the
`git diff` of the three templates is the tester's record.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = (ROOT / "templates/web/_styles.html").read_text(encoding="utf-8")
LANDING = (ROOT / "templates/web/landing.html").read_text(encoding="utf-8")
NAV = (ROOT / "templates/web/_nav.html").read_text(encoding="utf-8")
MARKER = "pl-marker"
# I-001's own narrow-phone rule, byte for byte as at the original base (7d076b3).
I001_420_RULE = ("@media (max-width:420px){.lp-top .wrap{gap:.35rem;padding:0 .375rem}"
                 ".lp-top .brand{gap:.25rem}.lp-top .btn{padding:.45rem .55rem;font-size:.8rem}}")

# Prohibited-paths (1)(a) and (b): property -> floor in rem, per selector tail.
TABS_ALLOWED = {"padding-left": 0.4, "padding-right": 0.4, "gap": 0.25, "font-size": 0.8}
LANDING_ALLOWED = {".brand": {"font-size": 0.8}, "nav": {"gap": 0.5}, "nav a": {"font-size": 0.8}}


def blocks(text, bound):
    """The @media blocks of the given bound that mention the marker, as
    (selector, declarations) pairs; the bound must be written exactly."""
    found = re.findall(r"@media \(" + re.escape(bound) + r"\)\{((?:[^{}]*\{[^{}]*\})+)\}", text)
    marked = [block for block in found if MARKER in block]
    pairs = []
    for block in marked:
        pairs += re.findall(r"([^{}]+)\{([^{}]*)\}", block)
    return marked, pairs


def declarations(body):
    return [tuple(part.strip() for part in item.split(":", 1)) for item in body.split(";") if item.strip()]


def rem(value):
    found = re.fullmatch(r"(\d*\.?\d+)rem", value)
    assert found, f"a rem value is expected, got {value!r}"
    return float(found.group(1))


def test_the_shared_styles_gain_exactly_one_marked_1152_block_just_before_the_closing_style_tag():
    marked, pairs = blocks(STYLES, "min-width:1152px")
    assert len(marked) == 1
    tail = STYLES.rstrip().split("\n")
    assert tail[-1] == "</style>"
    assert marked[0] in tail[-2]  # the block is the last line of styles
    assert tail[-3].startswith("/*") and tail[-3].endswith("*/")  # the one comment line
    assert not tail[-4].startswith("/* Planner fit")
    assert len(pairs) == 1


def test_the_tab_block_selects_through_the_marker_and_sets_only_the_listed_properties_at_or_above_floors():
    _, pairs = blocks(STYLES, "min-width:1152px")
    for selector, body in pairs:
        assert selector.strip() == f".tabs .{MARKER} ~ a"
        found = dict(declarations(body))
        assert set(found) == set(TABS_ALLOWED)  # each listed property, once, nothing else
        assert len(declarations(body)) == len(TABS_ALLOWED)
        for prop, floor in TABS_ALLOWED.items():
            assert rem(found[prop]) >= floor, prop


def test_landing_gains_exactly_one_marked_479_98_block_after_i001s_rules():
    marked, pairs = blocks(LANDING, "max-width:479.98px")
    assert len(marked) == 1
    assert LANDING.index(marked[0]) > LANDING.index(I001_420_RULE)
    assert len(pairs) == 3
    # I-001's own 420px rule stays byte-identical to the original base
    assert I001_420_RULE in LANDING and LANDING.count("@media (max-width:420px)") == 1
    for selector, body in pairs:
        selector = selector.strip()
        prefix = f".{MARKER} ~ .lp-top "
        assert selector.startswith(prefix), selector
        tail = selector[len(prefix):]
        assert tail in LANDING_ALLOWED, tail
        found = dict(declarations(body))
        assert set(found) == set(LANDING_ALLOWED[tail]) and len(declarations(body)) == 1
        for prop, floor in LANDING_ALLOWED[tail].items():
            assert rem(found[prop]) >= floor, (tail, prop)


def test_no_marked_selector_uses_a_functional_pseudo_class_or_another_relational_form():
    for text, bound in ((STYLES, "min-width:1152px"), (LANDING, "max-width:479.98px")):
        marked, pairs = blocks(text, bound)
        for selector, _ in pairs:
            assert not re.search(r":[a-zA-Z-]+\(", selector), selector
            assert not re.search(r"[+>]", selector), selector
            assert selector.count("~") == 1, selector
        assert not re.search(r":(has|is|where|not|nth-[a-z-]+)\(", marked[0])


def test_the_bounds_are_exact_and_each_marked_block_is_the_only_one_of_its_bound_carrying_the_marker():
    assert "@media (min-width:1152px){.tabs ." + MARKER + " ~ a{" in STYLES
    assert "@media (max-width:479.98px){." + MARKER + " ~ .lp-top .brand{" in LANDING
    for text in (STYLES, LANDING):
        for bound in re.findall(r"@media \(([^)]*)\)\{[^\n]*" + MARKER, text):
            assert bound in ("min-width:1152px", "max-width:479.98px")


def test_the_marker_class_is_spelled_only_in_the_planners_partial_the_two_blocks_and_this_test():
    spelled = []
    for path in list((ROOT / "templates").rglob("*.html")) + list((ROOT / "apps").rglob("*.py")):
        if MARKER in path.read_text(encoding="utf-8"):
            spelled.append(str(path.relative_to(ROOT)))
    assert sorted(spelled) == ["templates/planner/_marker.html", "templates/web/_styles.html",
                               "templates/web/landing.html"]
    assert MARKER not in NAV  # the menu only calls the planner's tag


def test_the_menu_marker_is_the_new_first_line_and_the_planner_class_is_spelled_only_where_allowed():
    assert NAV.split("\n")[0] == "{% load planner_nav %}{% planner_marker %}"
    assert NAV.split("\n")[1].startswith("{% load ui %}")
    spelled = [str(p.relative_to(ROOT)) for p in (ROOT / "templates").rglob("*.html")
               if "lp-planner" in p.read_text(encoding="utf-8")]
    assert sorted(spelled) == ["templates/planner/_front_link.html", "templates/web/landing.html"]
    # in landing.html the class is spelled only by the link's own display rule
    assert [line for line in LANDING.split("\n") if "lp-planner" in line] == [
        "@media (max-width:859.98px){.lp-top nav a.lp-planner{display:inline}}"]


def test_the_marker_renders_hidden_and_empty_with_the_switch_on_and_only_a_line_break_with_it_off(
        settings, monkeypatch):
    from django.test import Client

    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    marker = '<span class="pl-marker" hidden style="display:none"></span>'
    settings.PLANNER_PUBLIC = True
    page = Client().get("/").content.decode()
    assert page.count(marker) == 1 and page.index(marker) + len(marker) < page.index('<header class="lp-top">')
    assert page[page.index(marker) + len(marker):].startswith("\n<header class=\"lp-top\">")
    settings.PLANNER_PUBLIC = False
    page = Client().get("/").content.decode()
    assert MARKER not in page.replace("pl-marker ~", "").replace(".pl-marker", "")
    assert "\n\n<header class=\"lp-top\">" in page or "\n<header class=\"lp-top\">" in page
