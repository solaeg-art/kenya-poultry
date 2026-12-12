"""The lines and labels the money count produces, and display rounding
(ADR-017 (7), (8), (9), (12), (13); requirements v026 "How money ranges are
built" and "The first-year figure and when the setup money comes back").

English only. The words are the requirements' proposed wording, pinned word
for word by the build (ADR-023 (6)); a lines template that changes a rule
fails the tests. Nothing here is Swahili and nothing here reaches a page:
komy's reading of the final words belongs to the wording release.

Every choice of line is made on exact values, never on rounded ones.
"""
from fractions import Fraction
from math import floor

LOSS = "You could lose money: in a bad case this farm costs more than it earns."
SETUP_LOSS = "You could lose money: your setup money may not come back within 3 years."
SETUP_LOSS_STRONG = ("You could lose money: on these figures your setup money does not come back "
                     "within 3 years, even in a good case.")
NOT_YET_BACK = ("Below zero because your setup money has not yet come back in the first year. "
                "See when it comes back below.")
DIPPED = ("Below zero because your setup money came back but dropped again while you raise new "
          "birds. See when it is back to stay below.")
NO_FIGURE = "No reliable published figure was found."
BORROWED = ("No published figure for how long improved kienyeji lay was found. These figures are "
            "borrowed from layers and may be wrong for your birds.")
RESTOCK_SALE_NOTE = "the money from selling your old hens is not taken off"
RESTOCK_AFTER_NOTE = "this includes months after the 3 years shown above"
FIRST_YEAR_LABEL = "first year: income less running costs and less the setup cost"
DIP_TAIL = "but drop below again while you raise new birds."


# --------------------------------------------------------------- rounding

def half_up_100(value):
    """The nearest KES 100, a tie going away from zero (ADR-017 (12))."""
    value = Fraction(value)
    n = floor(abs(value) / 100 + Fraction(1, 2))
    return int(n * 100) * (1 if value >= 0 else -1)


def outward_100(low, high):
    """A two-ended range, each end rounded outward: low down, high up."""
    low, high = Fraction(low), Fraction(high)
    return int(floor(low / 100) * 100), int(-floor(-high / 100) * 100)


def kes(n):
    return f"{n:,}"


# ------------------------------------------------------------ money lines

def about_more_money(good, bad):
    """Money "about X more": one range from the good case to the bad case,
    each end rounded outward; "up to about KES N more" when the good end
    is zero (ADR-017 (14), requirements "How much fits"). The good end is
    the good case's need less the budget, never below zero."""
    a, b = outward_100(max(Fraction(good), Fraction(0)), bad)
    if Fraction(good) <= 0 or a == 0:
        return f"up to about KES {kes(b)} more"
    return f"about KES {kes(a)} to {kes(b)} more"


# -------------------------------------------------------- payback lines

def _months(good, typical, bad):
    """The months phrase and the tail ('' / bad case / typical or bad)."""
    if bad is not None:
        low, high, tail = good, bad, ""
    elif typical is not None:
        low, high, tail = good, typical, ", or not within 3 years in a bad case"
    else:
        low, high, tail = good, good, ", or not within 3 years in a typical or bad case"
    phrase = f"about {low} months" if low == high else f"about {low} to {high} months"
    return phrase, tail


def payback_line(cases):
    """The payback line (ADR-017 (7), (8)). `cases` maps good, typical and
    bad to a dict with `payback` (month or None) and `first_reach` (month
    or None). Returns the text, the setup-loss line beside it (or None),
    the cases that dip and R."""
    pay = {c: cases[c]["payback"] for c in ("good", "typical", "bad")}
    reach = {c: cases[c]["first_reach"] for c in ("good", "typical", "bad")}
    dips = [c for c in ("good", "typical", "bad")
            if reach[c] is not None and (pay[c] is None or reach[c] < pay[c])]
    none_at_all = pay["good"] is None
    if none_at_all:
        first = ("On these figures your setup money is not back to stay within 3 years."
                 if dips else "On these figures your setup money does not come back within 3 years.")
        tail = True
    else:
        phrase, tail_text = _months(pay["good"], pay["typical"], pay["bad"])
        verb = "is back to stay in" if dips else "comes back in"
        first = f"Your setup money {verb} {phrase}{tail_text}."
        tail = bool(tail_text)
    r = min(reach[c] for c in dips) if dips else None
    text = first
    if dips:
        if len(dips) == 1:
            text += f" In a {dips[0]} case, it may come back around month {r} {DIP_TAIL}"
        else:
            text += f" It may come back around month {r} {DIP_TAIL}"
    setup_loss = None
    if tail:
        setup_loss = SETUP_LOSS_STRONG if none_at_all else SETUP_LOSS
    return {"text": text, "setup_loss": setup_loss, "dips": dips, "r": r,
            "months": pay, "first_reach": reach}


def payback_none():
    """The approved no-figure line in place of the payback line (cases out
    of order, ADR-017 (10)): no dip sentence, no setup-loss line."""
    return {"text": NO_FIGURE, "setup_loss": None, "dips": [], "r": None}


# ------------------------------------------------------ first-year lines

def first_year_line(case, good_never_pays_back):
    """The one line beside a first-year case below zero (ADR-017 (7)); none
    when the figure is zero or more. `case` holds first_year, profit_month,
    payback and first_reach, all exact."""
    if case["first_year"] >= 0:
        return None
    if case["profit_month"] < 0:
        return LOSS
    if case["payback"] is None:
        return SETUP_LOSS_STRONG if good_never_pays_back else SETUP_LOSS
    if case["first_reach"] is not None and case["first_reach"] <= 12:
        return DIPPED
    return NOT_YET_BACK


def profit_loss_line(profit_month):
    """The loss line beside a case of profit per month below zero."""
    return LOSS if profit_month < 0 else None


# --------------------------------------------------------------- restock

def restock_text(month, low, high):
    a, b = outward_100(low, high)
    return (f"By about month {month} (counted from when your first birds arrive) you will "
            f"need about KES {kes(a)} to {kes(b)} for new chicks and feed.")


# ---------------------------------------------------------------- labels

def layer_label(start_month, cycle_months):
    return (f"per month from about month {start_month}, when the hens start laying: the average "
            f"over a whole flock cycle (laying, selling the old hens, about {cycle_months} months "
            f"rearing a new flock with no eggs); income less running costs; the setup cost is "
            f"not taken away")


def broiler_label(start_week):
    return (f"per month from about week {start_week}, the first sale: the average over a year of "
            f"batches, empty weeks included; income less running costs; the setup cost is not "
            f"taken away")


def mix_label(start_month, last_seller):
    when = {"layers": "the layers start laying", "kienyeji": "the kienyeji start laying",
            "broilers": "the broilers are first sold"}[last_seller]
    return (f"Whole plan, per month from about month {start_month}, when {when}: the average "
            f"over each type's cycle")


BEFORE_SHARED = " (before shared costs)"
