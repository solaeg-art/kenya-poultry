"""Text catalogue: every SMS template in English and Swahili (NFR-006).

The product-owner owns the wording and approves the complete catalogue,
including the Swahili reply keywords, before launch (LP-7). The Swahili
texts here are the builder's drafts until that approval.

Rules (04 Text catalogue constraints):
- every order SMS template carries the short role line (FR-016);
- each farmer SMS, with the role line, stays within 3 segments in both
  languages; a longer text is split into two templates, never shortened by
  dropping the role line;
- no SMS body carries flock size, repayment data or another farmer's data
  (TB5).

Placeholders use Python str.format names. SAMPLE holds worst-case sample
values used by the build check for segment counts.
"""

CATALOGUE_VERSION = "2026-11-15.1 (draft, awaiting product-owner approval)"

ROLE_LINE = {
    "en": "Pay the supplier directly. The platform handles no money and guarantees nothing.",
    "sw": "Lipa msambazaji moja kwa moja. Jukwaa halishughulikii pesa wala halitoi dhamana yoyote.",
}

# Full role statement shown on every order screen (FR-016).
ROLE_STATEMENT = {
    "en": (
        "Who does what: the supplier sells and delivers the input. You pay the supplier directly, "
        "including any deposit and the balance on collection. The pickup agrovet hands over the goods. "
        "The platform only organises the group buying: it handles no money, sells nothing, lends nothing and guarantees nothing."
    ),
    "sw": (
        "Nani anafanya nini: msambazaji anauza na kuleta bidhaa. Unamlipa msambazaji moja kwa moja, "
        "pamoja na amana yoyote na salio unapochukua. Agrovet wa kuchukulia anakabidhi bidhaa. "
        "Jukwaa hili linaendesha ununuzi wa pamoja tu: halishughulikii pesa, haliuzi kitu, halikopeshi na halitoi dhamana yoyote."
    ),
}

# Shown on every chick order screen with the role statement (SLICE-002
# TASK-001 AC4), in both languages.
CHICK_COLLECTION_NOTE = {
    "en": "Day-old chicks: collect them at the pickup agrovet on delivery day.",
    "sw": "Vifaranga: wachukue kwa agrovet wa kuchukulia siku ya kuleta.",
}

# Reply keywords (04 SMS reply grammar). Swahili keywords are drafts until
# the product-owner approves them (LP-7).
KEYWORDS = {
    "ACCEPT": {"en": "ACCEPT", "sw": "KUBALI"},
    "CANCEL": {"en": "CANCEL", "sw": "GHAIRI"},
    "QUIT": {"en": "QUIT", "sw": "ONDOKA"},
    "YES": {"en": "YES", "sw": "NDIYO"},
    "HELP": {"en": "HELP", "sw": "MSAADA"},
    # SLICE-003 TASK-002: two-word forms; the Swahili ones are the builder's
    # drafts until komy approves them (LP-3).
    "TIPS_OFF": {"en": "TIPS OFF", "sw": "VIDOKEZO ZIMA"},
    "TIPS_ON": {"en": "TIPS ON", "sw": "VIDOKEZO WASHA"},
}

# The tips preference as the access answer states it (SLICE-003 TASK-006).
TIPS_STATE = {"en": {True: "on", False: "off"}, "sw": {True: "zimewashwa", False: "zimezimwa"}}

# Every tip ends with this line in its language (Q-093; SLICE-003 TASK-001).
TIP_STOP_LINE = {
    "en": "To stop tips, reply TIPS OFF.",
    "sw": "Kusimamisha vidokezo, jibu VIDOKEZO ZIMA.",
}

# farmer: sent to farmers (needs both languages, counts toward the
# completeness check). order: an order SMS (needs the role line).
TEMPLATES = {
    "reg.notice": {
        "farmer": True,
        "order": False,
        "en": (
            "Welcome to the Kenya poultry group buying pilot. Your name, phone, group and orders are seen by "
            "the helper you chose, and by the supplier and pickup agrovet of each order you join. "
            "komy keeps your records. To see, correct or delete your data, call or SMS the platform on {support}. "
            "Notice {version}."
        ),
        "sw": (
            "Karibu kwenye majaribio ya ununuzi wa pamoja wa kuku Kenya. Jina, simu, kikundi na oda zako "
            "zinaonekana na msaidizi uliyemchagua, na msambazaji na agrovet wa kila oda unayojiunga nayo. "
            "komy anahifadhi rekodi zako. Kuona, kusahihisha au kufuta data yako, piga au tuma SMS kwa jukwaa {support}. "
            "Taarifa {version}."
        ),
    },
    "reg.code": {
        "farmer": True,
        "order": False,
        "en": "To join, reply {code} {accept} within 15 minutes. Only reply if you agree to the notice we sent.",
        "sw": "Kujiunga, jibu {code} {accept} ndani ya dakika 15. Jibu tu kama unakubali taarifa tuliyotuma.",
    },
    "reg.confirmed": {
        "farmer": True,
        "order": False,
        "en": "You are registered in the pilot. Reply {help} for the list of replies. If you get no reply from us within a day, call the platform on {support}.",
        "sw": "Umesajiliwa kwenye majaribio. Jibu {help} kupata orodha ya majibu. Usipopata jibu kutoka kwetu ndani ya siku moja, piga simu kwa jukwaa {support}.",
    },
    "reg.shared_phone": {
        "farmer": True,
        "order": False,
        "en": "This phone is already registered to another farmer. The pilot cannot take a shared phone yet. Your helper will invite you again later.",
        "sw": "Simu hii tayari imesajiliwa kwa mkulima mwingine. Majaribio hayawezi kupokea simu ya pamoja bado. Msaidizi wako atakualika tena baadaye.",
    },
    "reg.number_change_code": {
        "farmer": True,
        "order": False,
        "en": "Your pilot phone number is being changed to this number. Reply {code} {accept} within 15 minutes to confirm.",
        "sw": "Namba yako ya simu ya majaribio inabadilishwa kuwa namba hii. Jibu {code} {accept} ndani ya dakika 15 kuthibitisha.",
    },
    "reply.clarify": {
        "farmer": True,
        "order": False,
        "en": "We could not understand your reply, so nothing was recorded. Valid replies: code {accept}, {cancel} ref, {quit}, {quit} {yes} ref, {tips_off}, {tips_on}, {help}.",
        "sw": "Hatukuelewa jibu lako, kwa hiyo hakuna kilichorekodiwa. Majibu sahihi: namba {accept}, {cancel} kumbukumbu, {quit}, {quit} {yes} kumbukumbu, {tips_off}, {tips_on}, {help}.",
    },
    "reply.help": {
        "farmer": True,
        "order": False,
        "en": "Replies: code {accept} to join. {cancel} ref to leave an open order. {quit} to leave the pilot. {tips_off} or {tips_on} to stop or restart tips. {help} for this list. The platform: {support}.",
        "sw": "Majibu: namba {accept} kujiunga. {cancel} kumbukumbu kuondoka kwenye oda iliyo wazi. {quit} kuondoka kwenye majaribio. {tips_off} au {tips_on} kusimamisha au kuanzisha vidokezo. {help} kwa orodha hii. Jukwaa: {support}.",
    },
    "reply.expired": {
        "farmer": True,
        "order": False,
        "en": "That request has expired, so nothing was recorded. Call the platform on {support} if you need help.",
        "sw": "Ombi hilo limeisha muda, kwa hiyo hakuna kilichorekodiwa. Piga simu kwa jukwaa {support} ukihitaji msaada.",
    },
    "reply.code_expired": {
        "farmer": True,
        "order": False,
        "en": "Your code had expired, so nothing was recorded. A new code follows.",
        "sw": "Namba yako ilikuwa imeisha muda, kwa hiyo hakuna kilichorekodiwa. Namba mpya inafuata.",
    },
    "reply.try_again": {
        "farmer": True,
        "order": False,
        "en": "We could not record your reply now. Please reply again tomorrow.",
        "sw": "Hatukuweza kurekodi jibu lako sasa. Tafadhali jibu tena kesho.",
    },
    "order.joined": {
        "farmer": True,
        "order": True,
        "en": (
            "Order {ref}: {quantity} {unit} {input} at KES {price} each (single-buyer price KES {reference}). "
            "Delivery {delivery_date} at {agrovet}. To leave before {close_date}, reply {cancel} {ref}. {role_line}"
        ),
        "sw": (
            "Oda {ref}: {quantity} {unit} {input} kwa KES {price} kila moja (bei ya mnunuzi mmoja KES {reference}). "
            "Kuleta {delivery_date} kwa {agrovet}. Kuondoka kabla ya {close_date}, jibu {cancel} {ref}. {role_line}"
        ),
    },
    "order.left": {
        "farmer": True,
        "order": True,
        "en": "You have left order {ref} for {input}. You are still in the pilot. {role_line}",
        "sw": "Umeondoka kwenye oda {ref} ya {input}. Bado uko kwenye majaribio. {role_line}",
    },
    "order.cancelled": {
        "farmer": True,
        "order": True,
        "en": "Order {ref} for {input} is cancelled. If you paid a deposit, the supplier must refund it by {refund_date}. {role_line}",
        "sw": "Oda {ref} ya {input} imeghairiwa. Kama ulilipa amana, msambazaji lazima akurudishie kufikia {refund_date}. {role_line}",
    },
    "order.went_ahead": {
        "farmer": True,
        "order": True,
        "en": "Order {ref} for {input} goes ahead. Delivery {delivery_date} at {agrovet}. Pay the balance to the supplier on collection. {role_line}",
        "sw": "Oda {ref} ya {input} inaendelea. Kuleta {delivery_date} kwa {agrovet}. Lipa salio kwa msambazaji unapochukua. {role_line}",
    },
    "order.did_not_go_ahead": {
        "farmer": True,
        "order": True,
        "en": "Order {ref} for {input} did not go ahead: not enough farmers or quantity. If you paid a deposit, the supplier must refund it. {role_line}",
        "sw": "Oda {ref} ya {input} haikuendelea: wakulima au kiasi hakikutosha. Kama ulilipa amana, msambazaji lazima akurudishie. {role_line}",
    },
    "order.delivery_notice": {
        "farmer": True,
        "order": True,
        "en": "Reminder: order {ref} for {input} arrives at {agrovet} on {delivery_date}. Your delivery share is KES {share}. {role_line}",
        "sw": "Kumbusho: oda {ref} ya {input} inafika kwa {agrovet} tarehe {delivery_date}. Sehemu yako ya usafiri ni KES {share}. {role_line}",
    },
    # Day-old chick orders (SLICE-002 TASK-001 AC4): the same messages, each
    # saying the chicks are collected at the pickup agrovet on delivery day.
    "order.joined_chicks": {
        "farmer": True,
        "order": True,
        "en": (
            "Order {ref}: {quantity} {input} at KES {price} each (single-buyer price KES {reference}). "
            "Collect the chicks at {agrovet} on delivery day, {delivery_date}. "
            "To leave before {close_date}, reply {cancel} {ref}. {role_line}"
        ),
        "sw": (
            "Oda {ref}: {quantity} {input} kwa KES {price} kila moja (bei ya mnunuzi mmoja KES {reference}). "
            "Chukua vifaranga kwa {agrovet} siku ya kuleta, {delivery_date}. "
            "Kuondoka kabla ya {close_date}, jibu {cancel} {ref}. {role_line}"
        ),
    },
    "order.went_ahead_chicks": {
        "farmer": True,
        "order": True,
        "en": (
            "Order {ref} for {input} goes ahead. Collect the chicks at {agrovet} on delivery day, {delivery_date}. "
            "Pay the balance to the supplier on collection. {role_line}"
        ),
        "sw": (
            "Oda {ref} ya {input} inaendelea. Chukua vifaranga kwa {agrovet} siku ya kuleta, {delivery_date}. "
            "Lipa salio kwa msambazaji unapochukua. {role_line}"
        ),
    },
    "order.delivery_notice_chicks": {
        "farmer": True,
        "order": True,
        "en": (
            "Reminder: order {ref} for {input} arrives at {agrovet} on {delivery_date}. Collect the chicks there "
            "that day. Your delivery share is KES {share}. {role_line}"
        ),
        "sw": (
            "Kumbusho: oda {ref} ya {input} inafika kwa {agrovet} tarehe {delivery_date}. Chukua vifaranga hapo "
            "siku hiyo. Sehemu yako ya usafiri ni KES {share}. {role_line}"
        ),
    },
    "quit.confirm_request": {
        "farmer": True,
        "order": False,
        "en": "To leave the pilot, reply {quit} {yes} {ref}. Your contact details will be deleted 6 months after you leave. To stay, do nothing.",
        "sw": "Kuondoka kwenye majaribio, jibu {quit} {yes} {ref}. Taarifa zako za mawasiliano zitafutwa miezi 6 baada ya kuondoka. Kubaki, usifanye kitu.",
    },
    "quit.confirmed": {
        "farmer": True,
        "order": False,
        "en": "You have left the pilot. Your contact details will be deleted in 6 months unless you rejoin through your helper or the platform.",
        "sw": "Umeondoka kwenye majaribio. Taarifa zako za mawasiliano zitafutwa baada ya miezi 6 usipojiunga tena kupitia msaidizi wako au jukwaa.",
    },
    "inactivity.check": {
        "farmer": True,
        "order": False,
        "en": "You have not ordered for a year. Do you want to stay in the pilot? Reply {help} or call the platform on {support}. If we hear nothing, you will be marked as left.",
        "sw": "Hujaagiza kwa mwaka mmoja. Unataka kubaki kwenye majaribio? Jibu {help} au piga simu kwa jukwaa {support}. Tusiposikia chochote, utahesabiwa kuwa umeondoka.",
    },
    "rights.code": {
        "farmer": True,
        "order": False,
        "en": "The platform received your data request. Your check code is {code}. Give it to the platform or your helper to confirm it is you.",
        "sw": "Jukwaa limepokea ombi lako la data. Namba yako ya uthibitisho ni {code}. Toa namba hii kwa jukwaa au msaidizi wako kuthibitisha ni wewe.",
    },
    "rights.access_summary": {
        "farmer": True,
        "order": False,
        "en": "Your data: name {name}, group {group}, language {language}, {orders} orders, tips {tips}. Seen by your helper and your orders' supplier and agrovet. The platform: {support}.",
        "sw": "Data yako: jina {name}, kikundi {group}, lugha {language}, oda {orders}, vidokezo {tips}. Inaonekana na msaidizi wako na msambazaji na agrovet wa oda zako. Jukwaa: {support}.",
    },
    "rights.corrected": {
        "farmer": True,
        "order": False,
        "en": "The platform has corrected your details as you asked. Call the platform on {support} if anything is still wrong.",
        "sw": "Jukwaa limesahihisha taarifa zako kama ulivyoomba. Piga simu kwa jukwaa {support} kama bado kuna kosa.",
    },
    "rights.deleted": {
        "farmer": True,
        "order": False,
        "en": "Your data has been deleted from the pilot as you asked. This is the last message we send to this number.",
        "sw": "Data yako imefutwa kwenye majaribio kama ulivyoomba. Huu ni ujumbe wa mwisho tunaotuma kwa namba hii.",
    },
    "breach.notice": {
        "farmer": True,
        "order": False,
        "en": "The platform must tell you that your name and phone may have been seen by someone who should not have seen them. Call the platform on {support} for details.",
        "sw": "Jukwaa lazima likuambie kwamba jina na simu yako huenda yameonekana na mtu asiyestahili. Piga simu kwa jukwaa {support} kwa maelezo.",
    },
    "party.signin_code": {
        "farmer": False,
        "order": False,
        "en": "Your sign-in code is {code}. It expires in 15 minutes. Do not share it.",
        "sw": "Namba yako ya kuingia ni {code}. Inaisha baada ya dakika 15. Usiishiriki.",
    },
    "party.below_minimum": {
        "farmer": False,
        "order": False,
        "en": "Order {ref} for {input} fell below its minimum after go-ahead. Record in the app whether you still accept it or cancel it.",
        "sw": "Oda {ref} ya {input} imeshuka chini ya kiwango baada ya kuendelea. Rekodi kwenye programu kama bado unaikubali au unaighairi.",
    },
    # Uncollected chicks after the agrovet's end-of-day report (SLICE-002
    # TASK-002 AC1): to komy and the supplier. Order reference, agrovet and
    # counts only, no farm data (TB5).
    "party.chicks_uncollected": {
        "farmer": False,
        "order": False,
        "en": (
            "Chick order {order_ref}: {agrovet} reports {lines} line(s), {chicks} chicks, not collected. "
            "The platform calls each farmer by 19:00. The supplier confirms each take-back in the app by 21:00."
        ),
        "sw": (
            "Oda ya vifaranga {order_ref}: {agrovet} inaripoti mistari {lines}, vifaranga {chicks}, havijachukuliwa. "
            "Jukwaa linampigia kila mkulima kufikia saa 1 usiku. Msambazaji athibitishe kila urejeshaji kwenye programu kufikia saa 3 usiku."
        ),
    },
    # No complete end-of-day report by 18:00 (Q-088 (2)): to the supplier.
    "party.chicks_report_missing": {
        "farmer": False,
        "order": False,
        "en": (
            "Chick order {order_ref}: {agrovet} made no end-of-day report by 18:00. The platform calls the farmers by 19:00. "
            "Confirm each take-back in the app by 21:00."
        ),
        "sw": (
            "Oda ya vifaranga {order_ref}: {agrovet} haijatuma ripoti ya mwisho wa siku kufikia saa 12 jioni. "
            "Jukwaa linawapigia wakulima kufikia saa 1 usiku. Thibitisha kila urejeshaji kwenye programu kufikia saa 3 usiku."
        ),
    },
    # SLICE-003 TASK-004 (Q-095): the tips sentence of the new notice version,
    # sent right after the notice; and the one information SMS for farmers who
    # accepted an earlier version, sent before their first tip.
    "reg.notice_tips": {
        "farmer": True,
        "order": False,
        "en": "Tips: you get up to 4 free learning tips a month by SMS. Reply {tips_off} at any time to stop them.",
        "sw": "Vidokezo: unapata hadi vidokezo 4 vya mafunzo bure kwa mwezi kwa SMS. Jibu {tips_off} wakati wowote kuvisimamisha.",
    },
    "learning.info": {
        "farmer": True,
        "order": False,
        "en": "Platform pilot: you now get up to 4 free learning tips a month by SMS. Reply {tips_off} at any time to stop them.",
        "sw": "Majaribio ya jukwaa: sasa unapata hadi vidokezo 4 vya mafunzo bure kwa mwezi kwa SMS. Jibu {tips_off} wakati wowote kuvisimamisha.",
    },
    # SLICE-003 TASK-002: confirmations of a TIPS reply (tips preference only).
    "reply.tips_off": {
        "farmer": True,
        "order": False,
        "en": "Tips are off. You will get no more learning tips. Reply {tips_on} to restart them.",
        "sw": "Vidokezo vimezimwa. Hutapata vidokezo vya mafunzo tena. Jibu {tips_on} kuvianzisha tena.",
    },
    "reply.tips_on": {
        "farmer": True,
        "order": False,
        "en": "Tips are on. You get up to 4 free learning tips a month. Reply {tips_off} to stop them.",
        "sw": "Vidokezo vimewashwa. Unapata hadi vidokezo 4 vya mafunzo bure kwa mwezi. Jibu {tips_off} kuvisimamisha.",
    },
    "ops.alert": {"farmer": False, "order": False, "en": "{text}", "sw": "{text}"},
}

SAMPLE = {
    "support": "+254700000000",
    "version": "v1.0",
    "code": "123456",
    "ref": "K7Q2",
    "quantity": "1000",
    "unit": "bags",
    "input": "Layers mash 70kg",
    "price": "3,450.00",
    "reference": "3,600.00",
    "delivery_date": "Mon 25 Jan",
    "close_date": "Tue 19 Jan",
    "agrovet": "Menengai West Agrovet Ltd",
    "refund_date": "Mon 25 Jan",
    "share": "1,000.00",
    "name": "Wanjiru Kamau Njoroge",
    "group": "Menengai West 01",
    "language": "Kiswahili",
    "orders": "12",
    "text": "x",
    "order_ref": "8F3A2C1D",
    "tips": "zimewashwa",
    "lines": "12",
    "chicks": "1200",
}


def keyword_values(lang):
    return {
        "accept": KEYWORDS["ACCEPT"][lang],
        "cancel": KEYWORDS["CANCEL"][lang],
        "quit": KEYWORDS["QUIT"][lang],
        "yes": KEYWORDS["YES"][lang],
        "help": KEYWORDS["HELP"][lang],
        "tips_off": KEYWORDS["TIPS_OFF"][lang],
        "tips_on": KEYWORDS["TIPS_ON"][lang],
    }


def render(template_id, language, context):
    template = TEMPLATES[template_id]
    lang = language if language in ("en", "sw") else "en"
    values = {**keyword_values(lang), "role_line": ROLE_LINE[lang], **context}
    return template[lang].format(**values)
