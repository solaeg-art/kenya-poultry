"""The reader wording catalogue (ADR-008): every fixed reader wording in
English and Swahili, in code, one entry per key with both values.

The two group-buying link texts and the English host sentence are fixed
exactly as the packet states them (AC4, AC6). Every other Swahili value
is the building team's draft for komy's approval list (Q-072, VER-109).
No "Join" wording appears here (AC6).
"""

CATALOGUE = {
    "page_title": {
        "en": "Learning — Kenya group buying",
        "sw": "Kujifunza — Kenya group buying",
    },
    "heading": {
        "en": "Learning",
        "sw": "Kujifunza",
    },
    "root_intro": {
        "en": "Articles and lessons about keeping poultry.",
        "sw": "Makala na masomo kuhusu kufuga kuku.",
    },
    "blog_heading": {
        "en": "Blog articles",
        "sw": "Makala za blogu",
    },
    "academy_heading": {
        "en": "Academy lessons",
        "sw": "Masomo ya akademi",
    },
    "empty_list": {
        "en": "Nothing published here yet.",
        "sw": "Hakuna kilichochapishwa hapa bado.",
    },
    "privacy_link": {
        "en": "Privacy note",
        "sw": "Taarifa ya faragha",
    },
    "english_name": {
        "en": "English",
        "sw": "Kiingereza",
    },
    "swahili_name": {
        "en": "Kiswahili",
        "sw": "Kiswahili",
    },
    "older": {
        "en": "Older",
        "sw": "Zamani zaidi",
    },
    "newer": {
        "en": "Newer",
        "sw": "Mpya zaidi",
    },
    "missing_text": {
        "en": "That page is not here.",
        "sw": "Hakuna kitu kwenye anwani hii.",
    },
    # Fixed exactly (AC6).
    "group_buying_link": {
        "en": "Group buying coming soon",
        "sw": "Ununuzi wa pamoja unakuja hivi karibuni",
    },
    "privacy_title": {
        "en": "Privacy note",
        "sw": "Taarifa ya faragha",
    },
    "privacy_own_logs": {
        "en": "Our own logs may keep internet addresses for up to 7 days.",
        "sw": "Kumbukumbu zetu zinaweza kuhifadhi anwani za mtandao hadi siku 7.",
    },
    "privacy_no_cookies": {
        "en": "These pages set no cookies for readers who are not signed in.",
        "sw": "Kurasa hizi hakiweki kuki kwa wasomaji ambao hawajaingia.",
    },
    "privacy_youtube": {
        "en": "YouTube may set its own cookies once a reader taps play.",
        "sw": "YouTube inaweza kuweka kuki zake muda mtu anapobofya kucheza.",
    },
    # The English value is fixed exactly (AC4, Q-061); the Swahili value is
    # a draft for komy's list (Q-072).
    "privacy_host": {
        "en": "Our hosting company may keep visitor addresses in its own logs; we do not control how long",
        "sw": "Kampuni yetu ya kupangisha inaweza kuhifadhi anwani za wageni kwenye kumbukumbu zake; hatudhibiti muda",
    },
}

# The privacy note paragraphs, in the order the note shows them.
PRIVACY_KEYS = ("privacy_own_logs", "privacy_no_cookies", "privacy_youtube", "privacy_host")


def text(key, lang):
    """One catalogue value; both languages are non-empty (tested)."""
    return CATALOGUE[key][lang]


def language_label(lang):
    """The language label a list entry shows: the page's own language."""
    return text("swahili_name" if lang == "sw" else "english_name", lang)


def switch_label(target):
    """The language-switch link label: the target language's own name."""
    return text("swahili_name" if target == "sw" else "english_name", target)
