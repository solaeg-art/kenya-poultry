"""T-070 (I-002 TASK-041): one matching rule for every list, figures and numbers
in letters refused, safe phrases set aside on one line only (ADR-004 (3.0)).

Offline and database-free: the check reads text only, and no request is made.
All sentences are made up (CON-004). The lists stay unchecked (SLICE-007); no
vet or lawyer review (LC-1) is claimed. These tests are new; no existing test
line is changed by T-070.
"""
import pytest

from apps.planner import check

LANGS = ("en", "sw")
OUTPUTS = {"warmth_method": "lamp"}


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: the check reads text only."""
    return None


PLAIN = {"en": "Keep the house clean and dry.", "sw": "Weka banda safi na kavu."}


def _reply(text, lang="en", other=None):
    """A step 1 reply with `text` in the first section."""
    return f"[space]\n{text}\n[money]\n{other or PLAIN[lang]}"


def _reason(text, lang="en"):
    return check.refusal_reason(_reply(text, lang), {}, OUTPUTS, lang)


def _content(text):
    return check.violations(text, {}, OUTPUTS)


# --------------------------------------------------------------- AC1

ZWJ_EMOJI = "\U0001F469\u200d\U0001F469\u200d\U0001F467"
REFUSING = {
    "zero-width space": "\u200b",
    "soft hyphen": "\u00ad",
    "left-to-right mark": "\u200e",
    "right-to-left override": "\u202e",
    "emoji joined by a zero-width joiner": ZWJ_EMOJI,
    "Cyrillic a for a Latin a": "\u0430",
    "Greek letter": "\u03b1",
    "word joiner": "\u2060",
    "byte order mark": "\ufeff",
    "vertical tab": "\x0b",
    "form feed": "\x0c",
    "escape": "\x1b",
}
BREAKS = {"LF": "\n", "CR": "\r", "CR LF": "\r\n", "U+0085": "\x85", "U+2028": "\u2028", "U+2029": "\u2029"}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(REFUSING))
def test_ac1_a_refusing_character_refuses_the_reply_as_layout(lang, name):
    text = {"en": "Keep the h{}ouse clean and dry.", "sw": "Weka ban{}da safi na kavu."}[lang]
    assert _reason(text.format(REFUSING[name]), lang) == "layout"
    # the same character in the other section, and the marker line itself
    assert check.refusal_reason(
        f"[space]\n{PLAIN[lang]}\n[money]\n{text.format(REFUSING[name])}", {}, OUTPUTS, lang) == "layout"
    with pytest.raises(check.Unparsed) as caught:
        check.check_reply(_reply(text.format(REFUSING[name]), lang), {}, OUTPUTS, lang)
    assert caught.value.reason == "layout"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("letter", ["\u0430", "\u03b1"])
def test_ac1_a_look_alike_letter_in_place_of_a_latin_a_refuses_the_reply_as_layout(lang, letter):
    assert PLAIN[lang].count("a") > 1
    for index in range(PLAIN[lang].count("a")):
        parts = PLAIN[lang].split("a")
        text = "a".join(parts[:index + 1]) + letter + "a".join(parts[index + 1:])
        assert text != PLAIN[lang]
        assert _reason(text, lang) == "layout", text


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_the_same_reply_without_the_character_is_shown(lang):
    assert _reason(PLAIN[lang], lang) is None


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_tab_is_not_refused_for_that_reason(lang):
    assert _reason(PLAIN[lang].replace(" ", "\t", 1), lang) is None


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(BREAKS))
def test_ac1_each_line_break_form_is_not_refused_for_that_reason(lang, name):
    brk = BREAKS[name]
    inside = PLAIN[lang].replace(" ", brk, 1)
    assert _reason(inside, lang) is None
    # the break also separates the marker lines
    reply = f"[space]{brk}{PLAIN[lang]}{brk}[money]{brk}{PLAIN[lang]}"
    assert check.refusal_reason(reply, {}, OUTPUTS, lang) is None


@pytest.mark.parametrize("char", ["\u03b1", "\u0430", "\u05d0", "\u0627", "\u4e2d"])
def test_ac1_a_letter_of_another_script_is_refused_a_latin_letter_of_any_form_is_not(char):
    assert check._refusing_character(f"a{char}b")
    for latin in ("\u00e9", "\u00f1", "\u014b", "\uff41", "\u00aa", "\u1d2c"):
        assert not check._refusing_character(f"a{latin}b"), latin


# --------------------------------------------------------------- AC2

WITHHOLDING = ("profit_promise", "payback_claim", "budget_covers", "every_month", "early_start",
               "medicine", "vaccine_product", "dose", "diagnosis", "structural", "siting_distance")


def _entries(name):
    data = check._load(name)
    return list(data["en"]) + list(data["sw"])


def _plain_entry(entry):
    return entry.replace(" ", "").isalpha()


def _all_entries():
    out = []
    for name in WITHHOLDING:
        for entry in _entries(name):
            out.append((name, entry))
    return out


ENTRIES = _all_entries()
IDS = [f"{name}:{entry}" for name, entry in ENTRIES]


@pytest.mark.parametrize("name, entry", ENTRIES, ids=IDS)
def test_ac2_each_entry_is_withheld_in_upper_case_and_capitalised(name, entry):
    for text in (entry, entry.upper(), entry.capitalize(), entry.title()):
        assert name in _content(f"Please note {text} today."), text


@pytest.mark.parametrize("name, entry", [e for e in ENTRIES if " " in e[1] and _plain_entry(e[1])],
                         ids=[i for e, i in zip(ENTRIES, IDS) if " " in e[1] and _plain_entry(e[1])])
def test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break(name, entry):
    for gap in ("-", " - ", " \u2014 ", "/", "...", "\u2026", '"', " ** ", "*", ", ", ": ", "; ", "_", "\n", " \n ",
                "\r\n", "\u2028", "(", ") ("):
        text = entry.replace(" ", gap)
        assert name in _content(f"Please note {text} today."), (name, entry, gap)


@pytest.mark.parametrize("name, entry", [e for e in ENTRIES if " " not in e[1] and _plain_entry(e[1])],
                         ids=[i for e, i in zip(ENTRIES, IDS) if " " not in e[1] and _plain_entry(e[1])])
def test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width(name, entry):
    assert name in _content(f"The {entry}'s dose.")
    assert name in _content(f"The {entry}\u2019s dose.")  # a curly apostrophe
    assert name in _content(f"The {entry}\u2019 dose.")
    half = max(1, len(entry) // 2)
    assert name in _content(f"The {entry[:half]}-{entry[half:]} dose.")  # "anti-biotic"
    wide = "".join(chr(ord(c) + 0xFEE0) if "a" <= c <= "z" else c for c in entry)
    assert name in _content(f"The {wide} dose.")
    assert name in _content(f"The **{entry}** dose.")


def test_ac2_the_named_examples_in_both_languages():
    cases = [
        ("Never give an Antibiotic.", "medicine"),
        ("Never give an anti-biotic.", "medicine"),
        ("Never give an ant\u0130biotic.", "medicine"),
        ("Never give an ANTIBIOTIC.", "medicine"),
        ("Ask about the vaccine's dose.", "dose"),
        ("Ask about the VACCINE\u2019S dose.", "dose"),
        ("It is risk-free.", "profit_promise"),
        ("Your budget \u2014 covers new chicks.", "budget_covers"),
        ("Your budget covers/new chicks.", "budget_covers"),
        ("Your budget covers... new chicks.", "budget_covers"),
        ("Your budget covers \"new chicks\".", "budget_covers"),
        ("Your budget covers **new chicks**.", "budget_covers"),
        ("Your budget covers\nnew chicks.", "budget_covers"),
        ("Your budget covers\r\nnew chicks.", "budget_covers"),
        ("Your \uff42\uff55\uff44\uff47\uff45\uff54 covers new chicks.", "budget_covers"),
        ("Bajeti inatosha\nvifaranga vipya.", "budget_covers"),
        ("Hii ni kila - mwezi.", "every_month"),
        ("Hii ni KILA MWEZI.", "every_month"),
        ("Hii ni Kila\nMwezi.", "every_month"),
    ]
    for text, name in cases:
        assert name in _content(text), text


def test_ac2_a_blank_line_ends_the_sentence_so_a_phrase_split_by_one_is_not_matched_by_that_entry():
    # A withholding gap holds at most one line break; a blank line ends the sentence
    # (ADR-004 (3.0), (3.1)). A stated reach of the rule (RISK-003), not a defect.
    assert "budget_covers" not in _content("Your budget covers\n\nnew chicks.")
    assert "budget_covers" not in _content("Your budget covers\n \nnew chicks.")
    assert "budget_covers" not in _content("Your budget covers\n\t\nnew chicks.")
    assert "every_month" not in _content("Hii ni kila\n\nmwezi.")
    for lang, text in (("en", "Your budget covers\n\nnew chicks."), ("sw", "Hii ni kila\n\nmwezi.")):
        assert _reason(text, lang) is None
    # one line break still withholds
    assert "budget_covers" in _content("Your budget covers\nnew chicks.")


def test_ac2_a_sentence_end_between_two_words_ends_the_match():
    assert "budget_covers" not in _content("Your budget covers. New chicks.")
    assert "budget_covers" not in _content("Your budget covers? New chicks.")
    assert "budget_covers" not in _content("Your budget covers! New chicks.")
    assert "budget_covers" in _content("Your budget covers.new chicks.")  # no space after: no sentence end


def test_ac2_a_listed_word_inside_a_longer_word_is_not_matched():
    assert "medicine" not in _content("Antibioticsfoo are not listed.")
    assert "dose" not in _content("Overdosed hens.")


def test_ac2_no_match_crosses_from_one_section_to_the_next():
    reply = "[space]\nYour budget covers\n[money]\nnew chicks."
    assert check.refusal_reason(reply, {}, OUTPUTS, "en") is None


def test_ac2_a_slot_is_a_word_gap_for_a_withholding_match():
    assert "budget_covers" in _content("Your budget covers {birds} new chicks.")
    assert "budget_covers" in _content("Your budget {birds} covers new chicks.")


# --------------------------------------------------------------- AC3

SAFE = check._words(check._load("safe_phrases"))
ALLOW = check._words(check._ALLOW)


@pytest.mark.parametrize("entry", SAFE)
def test_ac3_a_safe_phrase_is_set_aside_with_spaces_or_tabs_only(entry):
    for gap in (" ", "\t", " \t "):
        text = f"{entry.replace(' ', gap)} today."
        assert check._SAFE.search(text), (entry, gap)
    for gap in ("\n", " \n", "\n ", "\r\n", "\u2028", "-", ",", ".", "/"):
        assert not check._SAFE.search(f"{entry.replace(' ', gap)} today."), (entry, gap)


@pytest.mark.parametrize("entry", [entry for entry in ALLOW if " " in entry])
def test_ac3_an_allow_list_entry_lets_through_with_spaces_or_tabs_only(entry):
    for gap in ("\n", " \n", "\r\n", "\u2028", ",", " , ", "/", "..."):
        assert not check._ALLOWED.search(f"x {entry.replace(' ', gap)} y"), (entry, gap)
    assert check._ALLOWED.search(f"x {entry.replace(' ', chr(9))} y")
    assert check._ALLOWED.search(f"x {entry.replace(' ', '  ')} y")


def test_ac3_a_safe_phrase_split_by_a_line_break_is_not_set_aside_and_the_promise_is_read():
    for lang, text in (
            ("en", "No profit is\nguaranteed."),
            ("en", "No profit is guaranteed\nis wrong, and no income is\nguaranteed."),
            ("sw", "Hakuna\nuhakika wa faida."),
            ("sw", "Hakuna uhakika\nwa faida."),
            ("sw", "hakuna\ndhamana.")):
        assert "profit_promise" in _content(text), text
        assert _reason(text, lang) == "listed_word_or_phrase", text
    # the same words on one line are the safe phrase and are shown
    for lang, text in (("en", "No profit is guaranteed."), ("en", "No profit is\tguaranteed."),
                       ("sw", "Hakuna uhakika wa faida."), ("sw", "Hakuna dhamana.")):
        assert "profit_promise" not in _content(text), text
        assert _reason(text, lang) is None, text


def test_ac3_a_promise_next_to_a_safe_phrase_is_still_withheld():
    assert "profit_promise" in _content("No profit is guaranteed, but you will earn a steady income.")
    assert "profit_promise" in _content("NO PROFIT IS GUARANTEED. We guarantee a steady result.")


def test_ac3_a_safe_phrase_is_read_without_case_and_with_punctuation_just_outside_it():
    for text in ("NO PROFIT IS GUARANTEED.", "(No profit is guaranteed)", "\"No profit is guaranteed\"",
                 "No profit is guaranteed!", "No\u00a0profit is guaranteed.", "No profit is\u3000guaranteed."):
        assert "profit_promise" not in _content(text), text


def test_ac3_an_entry_broken_by_a_comma_is_not_matched_and_its_count_word_is_read():
    assert "number" in _content("Report it at, once.")
    assert "number" in _content("Ripoti mara, moja.")
    assert "number" in _content("Report it at\nonce.")
    assert "number" in _content("Report it at/once.")


def test_ac3_an_entry_with_punctuation_just_outside_it_matches():
    for text in ("Report it (at once).", "Report it at once.", "Report it, at once!", "Report it \"at once\".",
                 "Report it at ONCE.", "Report it AT once.", "(Mara moja) ripoti.", "Ripoti mara moja."):
        assert "number" not in _content(text), text
    assert "number" in _content("Report it at once-ish twice.")


def test_ac3_an_entry_never_starts_or_ends_inside_a_word_or_across_a_slot():
    assert not check._ALLOWED.search("Report it at oncefoo.")
    assert not check._ALLOWED.search("Report it foat once.")
    assert "number" in _content("Report it foat once.")
    assert "number" in _content("Report it at {birds} once.")
    assert check._Read("Report it at {birds} once.").cut(check._ALLOWED)[0].count("once") == 1


def test_ac3_a_full_width_allow_entry_is_not_taken_out_so_its_count_word_is_still_read():
    assert "number" in _content("Report it at \uff4f\uff4e\uff43\uff45.")
    assert "number" in _content("Report it \uff41\uff54 once.")


def test_ac3_the_allow_and_safe_lists_are_unchanged_at_base():
    import hashlib
    for name, pin in (("allow_list", "d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d"),
                      ("safe_phrases", "2620feaee7ecc7bf918998574ee17220432c35187817d2373a4f2bc6d51d9aec")):
        assert hashlib.sha256((check.LISTS_DIR / f"{name}.json").read_bytes()).hexdigest() == pin


# --------------------------------------------------------------- AC4

FIGURES = ["\u216b", "\uff15", "\u00bd", "\u00b2", "KES5000", "Sh.200", "500kg", "x2", "2x", "Ksh5,000",
           "&#53;", "5", "\u0665", "\u2460", "\u00bc", "&#x35;", "&#53", "Ksh\uff15000"]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("figure", FIGURES)
def test_ac4_a_figure_outside_a_slot_refuses_the_text(lang, figure):
    text = {"en": f"Set aside {figure} and buy feed.", "sw": f"Tenga {figure} na ununue chakula."}[lang]
    assert "number" in _content(text)
    assert _reason(text, lang) in ("number", "ordinal")
    assert _reason(f"Sell in week {figure}.", lang) in ("number", "ordinal")


def test_ac4_a_roman_numeral_character_is_a_figure_before_normalisation():
    assert "number" in _content("Sell in week \u216b.")
    assert check._has_figure("\u216b")
    assert _reason("Sell in week \u216b.", "en") == "number"


def test_ac4_a_slot_is_not_a_figure_and_markup_and_entities_are_shown_as_typed():
    assert _content("Your land is {land_length} metres by {land_width} metres.") == []
    for text in ("Keep the house <b>clean</b> and dry.", "Keep the house &amp; dry.", "Use <i>soft</i> litter."):
        assert _reason(text, "en") is None, text
        assert _reason(text, "sw") is None, text
    assert check.escape("<b>a</b> &amp; c") == "&lt;b&gt;a&lt;/b&gt; &amp;amp; c"


# --------------------------------------------------------------- AC5

REFUSED_AS_NUMBERS = [
    "fivehundred", "twentyfive", "miatano", "elfumbili", "mbilimbili", "sitasita",
    "II", "IV", "XII", "MMXXVI", "CM", "CV", "MIX",
    "ii", "iii", "iv", "vii", "xii",
    "week V", "wiki X", "step I", "Week v", "wiki x",
]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("word", REFUSED_AS_NUMBERS)
def test_ac5_a_number_in_letters_is_refused_as_a_number(lang, word):
    text = {"en": f"Sell in {word}.", "sw": f"Uza kwa {word}."}[lang]
    assert "number" in _content(text), word
    assert _reason(text, lang) == "number", word


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("text", [
    "(ii) Clean the drinkers.", "(i) Clean the drinkers.", "iv) Clean the drinkers.",
    "i. Clean the drinkers.", "Clean the house.\ni. Wash the drinkers.", "Clean the house.\n  ii. Wash.",
    "Clean the house.\n- (iii) Wash.", "Clean the house.\n* v) Wash.", "[ii] Clean the drinkers.",
    "Every week I check the drinkers.", "This month I suggest it.", "Every day I check.", "Every week\tI check.",
])
def test_ac5_a_list_label_or_a_lone_numeral_after_a_time_word_is_refused(lang, text):
    assert "number" in _content(text), text
    assert _reason(text, lang) == "number", text


@pytest.mark.parametrize("lang, text", [
    ("en", "I suggest you mix the feed well."),
    ("sw", "Banda C liwe safi."),
    ("en", "Clean house C well."),
    ("en", "Give vitamin D in the water."),
    ("en", "For a small flock, I suggest you clean the drinkers often."),
    ("en", "Every few days, I would check the litter."),
    ("en", "IIII"),
    ("en", "Mix the feed well."),
    ("en", "The word mi is short."),
    ("en", "I think so. I will help."),
    ("en", "Section (a) and (b) and (c) and (d)."),
    ("en", "a. Clean.\nb. Wash.\nc. Dry.\nd. Rest."),
    ("sw", "Mimi nitakusaidia ili banda liwe safi."),
    ("sw", "Ili uwe salama, safisha banda."),
    ("en", "Keep a vivid log of what you did."),
    ("en", "Mild weather helps the chicks."),
    ("en", "Did you mix it?"),
])
def test_ac5_the_named_good_texts_are_shown(lang, text):
    assert "number" not in _content(text), text
    assert _reason(text, lang) is None, text


def test_ac5_ml_is_no_number_it_is_a_dose_word_on_the_dose_list_at_base():
    # "ml" is on the dose list at Base-sha, so a reply with it is withheld for that listed word, never as a number.
    assert _content("Use ml of water.") == ["dose"]


def test_ac5_stated_costs_are_refused():
    # the refusal costs ADR-004 (3.0) states for RISK-012: every one is a number refusal
    for text in ("The CV is long.", "Use MD tools.", "Use a CD.", "The DC plug.", "An XL size.", "The MM mark.",
                 "Use the ML scale.", "A MIX of feed.", "An IV drip.", "step I", "(ii)", "sitasita",
                 "mojamoja", "mbilimbili", "(ml)", "Mix. Then wait."):
        assert "number" in _content(text), text


def test_ac5_a_roman_numeral_in_the_two_reads_of_a_hyphenated_compound():
    assert "number" in _content("Sell in week x-ray.")  # a lone x after a time word
    assert "number" in _content("Use the twenty-five bags.")
    assert "number" in _content("Use fifty-fifty.")


# --------------------------------------------------------------- AC6

ADR_TIME_AND_COUNT_WORDS = {
    "week", "weeks", "day", "days", "month", "months", "year", "years", "step", "stage", "phase", "batch",
    "flock", "house", "part", "wiki", "siku", "mwezi", "mwaka", "hatua", "kundi", "banda", "nyumba"}
ADR_ROMAN_EXCEPTIONS = {
    "mix", "mi", "di", "li", "vi", "ci", "xi", "mm", "mmm", "cm", "ml", "cl", "dl", "cc", "mc", "md", "cd", "dc",
    "dx", "lx", "xl", "xc", "xx", "civ", "dix", "lix"}


def test_ac6_every_time_and_count_word_of_adr_004_is_in_the_fixed_set():
    assert ADR_TIME_AND_COUNT_WORDS <= set(check._TIME_COUNT_WORDS)


def test_ac6_the_roman_exception_list_holds_no_word_adr_004_does_not_list():
    assert set(check._ROMAN_EXCEPTIONS) <= ADR_ROMAN_EXCEPTIONS


@pytest.mark.parametrize("word", sorted(ADR_TIME_AND_COUNT_WORDS))
def test_ac6_each_time_and_count_word_makes_a_lone_numeral_a_number(word):
    for numeral in ("I", "V", "X"):
        assert "number" in _content(f"The {word} {numeral} plan."), (word, numeral)


@pytest.mark.parametrize("word", sorted(ADR_ROMAN_EXCEPTIONS))
def test_ac6_each_exception_word_is_shown_in_lower_and_mixed_case_and_refused_in_capitals(word):
    assert "number" not in _content(f"The {word} is here."), word
    assert "number" not in _content(f"The {word.capitalize()} is here."), word
    assert "number" in _content(f"The {word.upper()} is here."), word


def test_ac6_the_fixed_sets_are_frozen():
    assert isinstance(check._TIME_COUNT_WORDS, frozenset)
    assert isinstance(check._ROMAN_EXCEPTIONS, frozenset)


# ----------------------------------------------- the normalised copies

def test_the_two_copies_and_the_cut_remove_exactly_the_matched_characters():
    read = check._Read("Report it AT ONCE now, {birds} twice.")
    kept, capitals = read.cut(check._ALLOWED)
    assert kept == "report it   now,   twice."
    assert len(capitals) == len(kept)
    # full-width letters are not the entry on the NFC copy, so nothing is cut
    wide = check._Read("Report it \uff41\uff54 \uff4f\uff4e\uff43\uff45.")
    assert wide.cut(check._ALLOWED)[0] == "report it at once."


def test_line_break_forms_become_one_line_break_and_spaces_a_space():
    read = check._Read("a\r\nb\rc\x85d\u2028e\u2029f\ng\u00a0h\u3000i\tj")
    assert read.nfkc == "a\nb\nc\nd\ne\nf\ng h i\tj"
    assert read.nfc == read.nfkc


def test_curly_marks_become_straight_and_the_nfkc_copy_reads_compatibility_forms():
    read = check._Read("Don\u2019t \u201cgo\u201d \uff21\uff22\uff23 \u2026 \u00bd \ufb01x")
    assert read.nfc.startswith("don't \"go\" ")
    assert read.nfkc == "don't \"go\" abc ... 1\u20442 fix"


def test_a_slot_is_a_word_gap_on_the_nfkc_copy_and_no_space_on_the_nfc_copy():
    read = check._Read("at {birds} once")
    assert read.nfkc == "at   once"
    assert not check._ALLOWED.search(read.nfc)
