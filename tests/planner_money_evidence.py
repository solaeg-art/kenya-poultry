"""Renders the build evidence for T-037 (I-002 TASK-018) from the count itself:
each fixture's month table (ADR-017 (16), VER-214 (5)), the lines it gives, and
the case-order run summary. docs/evidence/TASK-018-evidence.md holds these
blocks between markers; a test proves the file equals what this renders, so the
evidence cannot drift from the code.

Amounts are KES thousands to one decimal place, for printing only; the count
itself is exact."""
from datetime import date
from fractions import Fraction
from pathlib import Path

from apps.planner import money_count as mc
from apps.planner import money_fit as mf
from apps.planner import money_tables as mt
from tests import planner_money_fixtures as fx

TODAY = date(2026, 12, 12)
CASES = ("good", "typical", "bad")
LAYERS = {"layers": "day_old_chicks"}

FIXTURES = [
    ("dip", "The dip fixture (i): layers from day-old chicks, 1,000 birds",
     lambda: (fx.dip_rows(), LAYERS, ())),
    ("ready", "The ready-to-lay gap fixture (ii): layers bought ready to lay, 1,000 birds",
     lambda: (fx.ready_rows(), {"layers": "ready_to_lay"}, ())),
    ("two_dip", "The two-dip variant (iv): the dip fixture with setup costs 1,100 / 1,160 / 1,400",
     lambda: (fx.dip_rows(fx.TWO_DIP_SETUP), LAYERS, ())),
    ("broiler", "The broiler setup-dipped check (iii): typical case only (all three cases equal)",
     lambda: (fx.broiler_rows_set(), {"broilers": "day_old_chicks"}, ())),
    ("setup", "The setup fixture: profit per month above zero, first-year figure below zero in every case",
     lambda: (fx.setup_fixture_rows(), LAYERS, ())),
    ("no_payback", "The no-payback fixture: the bad case never gets its setup money back",
     lambda: (fx.no_payback_rows(), LAYERS, ())),
    ("late", "The late-payback fixture: the typical case pays back only after the first hens are sold",
     lambda: (fx.late_payback_rows(), LAYERS, ())),
    ("loss", "The loss fixture: broilers whose bad case (15 per cent deaths, low price) loses money",
     lambda: (fx.loss_rows(), {"broilers": "day_old_chicks"}, ())),
    ("mixed", "The mixed fixture: layers and broilers, the bad-case broiler loses, the whole plan does not",
     lambda: (fx.mixed_rows(), {"layers": "day_old_chicks", "broilers": "day_old_chicks"}, ())),
    ("kienyeji", "The kienyeji fixture: improved kienyeji from day-old chicks, cycle borrowed from layers",
     lambda: (fx.kienyeji_rows(), {"kienyeji": "day_old_chicks"}, fx.KIENYEJI_BORROWED)),
]


def _k(value):
    return mc._k(value)


def plans(directory):
    """name -> (title, MoneyPlan) for every fixture, tables written in `directory`."""
    out = {}
    for name, title, build in FIXTURES:
        rows, kinds, borrowed = build()
        money = fx.tables(Path(directory) / name, rows, borrowed=borrowed)
        out[name] = (title, mc.count(fx.plan_input(kinds), money, today=TODAY))
    return out


def month_table(plan):
    """Side by side: net and running total for the three cases, the typical
    case's events."""
    events = plan.cases["typical"].month_events()
    head = ("month | " + " | ".join(f"{c} net | {c} total" for c in CASES) + " | typical events")
    rows = [head, "-" * len(head)]
    for m in range(1, mc.MONTHS + 1):
        cells = []
        for c in CASES:
            row = plan.cases[c].whole[m - 1]
            cells += [f"{_k(row['net']):>8}", f"{_k(row['total']):>8}"]
        rows.append(f"{m:>5} | " + " | ".join(cells) + " | " + "; ".join(events.get(m, [])))
    return "\n".join(rows)


def summary(plan):
    out = []
    for c in CASES:
        cr = plan.cases[c]
        out.append(f"{c}: setup {_k(cr.setup['total'])}, first reach month {cr.first_reach}, back to stay "
                   f"from month {cr.payback}, first year {_k(cr.first_year)}, profit per month "
                   f"{_k(cr.cycle['total']['profit'])}")
    return out


def lines_of(plan):
    out = ["Payback line: " + plan.payback_line["text"]]
    if plan.payback_line["setup_loss"]:
        out.append("  beside it: " + plan.payback_line["setup_loss"])
    for c in CASES:
        out.append(f"First-year line, {c}: {plan.first_year_lines[c] or '(none: the figure is zero or more)'}")
    for key, by_case in plan.profit_lines.items():
        for c in CASES:
            if by_case[c]:
                out.append(f"Loss line beside {key} profit per month, {c}: {by_case[c]}")
    for r in plan.restocks:
        out.append(f"Restock line {r['n']} ({r['type']}): {r['text']}  [{'; '.join(r['notes'])}]")
    if plan.borrowed_line:
        out.append("Borrowed line: " + plan.borrowed_line)
    if "total" in plan.labels and len(plan.kinds) > 1:
        out.append("Mix label: " + plan.labels["total"])
    for kind in plan.kinds:
        out.append(f"Label, {kind}: {plan.labels[kind]}")
    return out


def fixture_block(name, title, plan):
    parts = [f"#### {title}", "", "```", *summary(plan), "", *lines_of(plan), "", month_table(plan), "```"]
    return "\n".join(parts)


def money_needed_block(directory):
    money = fx.tables(Path(directory) / "money", fx.money_rows())
    a = fx.plan_input({"layers": "ready_to_lay"}, fx.MONEY_BIRDS)
    b = fx.plan_input({"kienyeji": "day_old_chicks"}, fx.MONEY_BIRDS)
    c = mc.PlanInput({**a.types, **b.types}, 0)
    short = fx.tables(Path(directory) / "money_short", fx.money_rows(drop_purchase=True))
    lines = ["Money needed, KES, good / typical / bad (exact value, then to the cent):"]
    for label, pin, budget in (("(a) ready-to-lay layers", a, 2000), ("(b) day-old plan", b, 1900),
                               ("(c) the mix of (a) and (b)", c, None)):
        need, _ = mf.needs(pin, money)
        shown = " / ".join(f"{float(round(need[k] * 100) / 100):,.2f}" for k in CASES)
        lines.append(f"  {label}: {shown}")
        if budget:
            more = mf.money_about_more(need, budget)
            lines.append(f"      budget {budget:,}: money fits = {mf.money_fits(need, budget)}; about X more: "
                         f"{float(round(more['good'] * 100) / 100):,.2f} to {float(round(more['bad'] * 100) / 100):,.2f}"
                         f" (shown: {more['text']})")
    need_short, _ = mf.needs(a, short)
    lines.append(f"  (d) (a) with the purchase left out: bad case {float(need_short['bad']):,.2f}; with budget "
                 f"2,000 money fits = {mf.money_fits(need_short, 2000)}, so the build's assertion "
                 f"'does not fit' fails and the count that drops the purchase is refused")
    return "\n".join(lines)


def case_order_block(directory):
    """The case-order run: the committed table version in full, every other
    version in the build as a count."""
    versions = {"committed (money version 1)": mt.MoneyTables()}
    for name, title, build in FIXTURES:
        rows, kinds, borrowed = build()
        versions[f"fixture {name}"] = fx.tables(Path(directory) / f"order_{name}", rows, borrowed=borrowed)
    versions["fixture money (VER-214 (6))"] = fx.tables(Path(directory) / "order_money", fx.money_rows())
    broken = fx.tables(Path(directory) / "order_breaking", fx.breaking_rows())
    out = ["Case-order run (good payback month no later than typical, typical no later than bad; "
           "'none' counts as later than any month):", ""]
    total = 0
    for name, money in versions.items():
        report = mf.case_order_report(money)
        total += len(report)
        ok = sum(1 for r in report if r["ok"])
        out.append(f"  {name}: {len(report)} checks, {ok} in order, {len(report) - ok} out of order")
    report = mf.case_order_report(broken)
    out.append(f"  breaking version (made up to fail): {len(report)} checks, "
               f"{sum(1 for r in report if r['ok'])} in order, {sum(1 for r in report if not r['ok'])} out of order "
               f"-> refused: {_refusal(broken)}")
    out += ["", f"  checks over the table versions that must pass: {total}", "",
            "The committed version in full (months good / typical / bad, 'none' = not within 3 years):", "",
            "  type              flock start      birds                          good typical  bad"]
    for r in mf.case_order_report(versions["committed (money version 1)"]):
        birds = ", ".join(f"{k} {n}" for k, n in r["birds"].items())
        cell = lambda x: f"{'none' if x is None else x:>7}"  # noqa: E731
        out.append(f"  {r['label']:<17} {r['start']:<15}  {birds:<30}{cell(r['good'])}{cell(r['typical'])}{cell(r['bad'])}")
    return "\n".join(out)


def _refusal(money):
    try:
        mf.assert_case_order(money)
    except mf.CaseOrderError as e:
        return str(e)
    return "(not refused)"


def render_all(directory):
    """name -> text block, for the evidence file's markers."""
    out = {}
    for name, (title, plan) in plans(directory).items():
        out[f"fixture-{name}"] = fixture_block(name, title, plan)
    out["money-needed"] = money_needed_block(directory)
    out["case-order"] = case_order_block(directory)
    return out


def marker(name, text):
    return f"<!-- BEGIN GENERATED {name} -->\n{text}\n<!-- END GENERATED {name} -->"
