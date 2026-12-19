"""TASK-043 (T-072): the made-up test list for the ordinal judgement.

FR-003's "proposed first entries" in both languages, written as the three
reviewed list files into a made-up folder. It lives only in tests: the release
never loads it and nothing is written to apps/planner/lists/ (S8). Made-up
approval references (CON-004): these entries are NOT approved by anyone.
"""
import json

REF = {"by": "komy", "date": "2026-12-18",
       "record": "Q-902 (made-up test list, invented for these checks only)"}

TIME_WORDS = [("week", "en"), ("month", "en"), ("wiki", "sw"), ("mwezi", "sw")]
PHRASES = [("first aid", "en", "phrase"), ("huduma ya kwanza", "sw", "phrase"),
           ("First,", "en", "step_opener"), ("Kwanza,", "sw", "step_opener")]

EN_HEALTH = ("vaccine, vaccines, vaccinate, vaccinates, vaccinated, vaccinating, vaccination, "
             "vaccinations, immunise, immunised, immunising, immunisation, immunize, immunized, "
             "immunizing, immunization, booster, boosters, medicine, medicines, medication, "
             "medications, medicate, medicated, drug, drugs, dewormer, dewormers, deworm, "
             "deworming, dewormed, wormer, antibiotic, antibiotics, tablet, tablets, dose, doses, "
             "dosing, dosage, dosages, injection, injections, inject, injected, treatment, "
             "treatments")
EN_MONEY = ("KES, Ksh, shilling, shillings, money, cash, price, prices, priced, pricing, cost, "
            "costs, costing, costly, expensive, cheap, cheaper, fee, fees, profit, profits, "
            "profitable, loss, losses, investment, investments, invest, invests, invested, "
            "investing, income, revenue, earn, earns, earned, earning, earnings, pay, pays, paid, "
            "paying, payment, payments, repay, repays, repaid, repaying, repayment, spend, spends, "
            "spending, afford, loan, loans, borrow, borrows, borrowed, borrowing, debt, debts, "
            "capital, savings, budget, budgets")
EN_RESTOCK = ("new chicks, new flock, new birds, new batch, next flock, next batch, "
              "replacement birds, replacement flock, restock, restocks, restocked, restocking")
EN_LAYING_END = ("keep laying, keeps laying, kept laying, keep on laying, go on laying, goes on "
                 "laying, continue laying, continues laying, continued laying, lay until, lays "
                 "until, laying until, lay up to, laying up to, stop laying, stops laying, "
                 "stopped laying, end of lay, spent hen, spent hens, cull, culls, culled, culling")
SW_HEALTH_PARTS = "-chanj"
SW_HEALTH = ("dawa, madawa, dozi, sindano, antibiotiki, tiba, matibabu, tibu, kutibu, utatibu, "
             "watibu")
SW_MONEY = ("shilingi, pesa, fedha, hela, bei, gharama, faida, hasara, mapato, kipato, uwekezaji, "
            "kuwekeza, mtaji, akiba, deni, madeni, mkopo, mikopo, kopa, kukopa, utakopa, "
            "watakopa, alikopa, umekopa, bajeti, malipo, lipa, kulipa, ulipe, alipe, tulipe, "
            "mlipe, walipe, lipeni, nitalipa, utalipa, atalipa, tutalipa, mtalipa, watalipa, "
            "ninalipa, unalipa, analipa, tunalipa, mnalipa, wanalipa, nimelipa, umelipa, "
            "amelipa, tumelipa, mmelipa, wamelipa, nililipa, ulilipa, alilipa, tulilipa, "
            "mlilipa, walilipa")
SW_MONEY_PARTS = "-gharimu, -lipia, -lipwa"
SW_RESTOCK = "vifaranga wapya, kundi jipya, kundi lingine, kuku wapya"
SW_LAYING_PARTS = "-taga hadi, -taga mpaka, -acha kutaga"
SW_LAYING = "kuku waliochoka, kuku waliozeeka"
SHORT_FORMS = [("e.g.", "en"), ("i.e.", "en"), ("etc.", "en"), ("approx.", "en"),
               ("vs.", "en"), ("k.m.", "sw"), ("n.k.", "sw")]


def _words(text):
    return [word.strip() for word in text.split(",") if word.strip()]


def _trigger(words, language, group, kind="whole_word"):
    return {"words": words, "language": language, "match_kind": kind, "group": group,
            "reference": dict(REF)}


def trigger_entries():
    entries = []
    for text, language, group, kind in (
            (EN_HEALTH, "en", "health", "whole_word"), (EN_MONEY, "en", "money", "whole_word"),
            (EN_RESTOCK, "en", "restocking", "whole_word"),
            (EN_LAYING_END, "en", "laying_end", "whole_word"),
            (SW_HEALTH_PARTS, "sw", "health", "word_part"), (SW_HEALTH, "sw", "health", "whole_word"),
            (SW_MONEY, "sw", "money", "whole_word"), (SW_MONEY_PARTS, "sw", "money", "word_part"),
            (SW_RESTOCK, "sw", "restocking", "whole_word"),
            (SW_LAYING_PARTS, "sw", "laying_end", "word_part"),
            (SW_LAYING, "sw", "laying_end", "whole_word")):
        entries += [_trigger(word, language, group, kind) for word in _words(text)]
    entries += [_trigger(word, language, "short_form") for word, language in SHORT_FORMS]
    return entries


def time_entries():
    return [{"words": word, "language": language, "match_kind": "whole_word",
             "reference": dict(REF)} for word, language in TIME_WORDS]


def phrase_entries():
    return [{"words": word, "language": language, "match_kind": "whole_word", "mark": mark,
             "reference": dict(REF)} for word, language, mark in PHRASES]


def _file(entries):
    return {"approval": {"status": "unchecked", "note": "made-up test list, tests only"},
            "en": [e["words"] for e in entries if e["language"] == "en"],
            "sw": [e["words"] for e in entries if e["language"] == "sw"],
            "entries": entries}


def write(folder, time=None, phrases=None, triggers=None):
    """Write the three list files of the made-up test list into `folder`
    (each can be replaced by a list of entries for a variant)."""
    for name, entries in (("time_words", time_entries() if time is None else time),
                          ("ordinal_phrases", phrase_entries() if phrases is None else phrases),
                          ("trigger_list", trigger_entries() if triggers is None else triggers)):
        (folder / f"{name}.json").write_text(
            json.dumps(_file(entries), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder
