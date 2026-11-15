# Text catalogue completeness report

Catalogue version: 2026-11-15.1 (draft, awaiting product-owner approval)

For the product-owner's approval before launch (LP-7). The Swahili texts and keywords are the builder's drafts until approved. Segment counts use worst-case sample values; the limit is 3 segments per farmer SMS including the role line.

## Reply keywords

| Action | English | Swahili (draft) |
| --- | --- | --- |
| ACCEPT | ACCEPT | KUBALI |
| CANCEL | CANCEL | GHAIRI |
| QUIT | QUIT | ONDOKA |
| YES | YES | NDIYO |
| HELP | HELP | MSAADA |

## Role statement (every order screen)

- English: Who does what: the supplier sells and delivers the input. You pay the supplier directly, including any deposit and the balance on collection. The pickup agrovet hands over the goods. komy runs this platform only: komy handles no money, sells nothing, lends nothing and guarantees nothing.
- Swahili: Nani anafanya nini: msambazaji anauza na kuleta bidhaa. Unamlipa msambazaji moja kwa moja, pamoja na amana yoyote na salio unapochukua. Agrovet wa kuchukulia anakabidhi bidhaa. komy anaendesha jukwaa hili tu: komy haishughulikii pesa, hauzi kitu, hakopeshi na haitoi dhamana yoyote.

## Role line (every order SMS)

- English: Pay the supplier directly. komy handles no money and guarantees nothing.
- Swahili: Lipa msambazaji moja kwa moja. komy haishughulikii pesa wala haitoi dhamana yoyote.

## Templates

### reg.notice (farmer)

- English (2 segments): Welcome to the Nakuru poultry group buying pilot. Your name, phone, group and orders are seen by the helper you chose, and by the supplier and pickup agrovet of each order you join. komy keeps your records. To see, correct or delete your data, call or SMS komy on {support}. Notice {version}.
- Swahili (3 segments): Karibu kwenye majaribio ya ununuzi wa pamoja wa kuku Nakuru. Jina, simu, kikundi na oda zako zinaonekana na msaidizi uliyemchagua, na msambazaji na agrovet wa kila oda unayojiunga nayo. komy anahifadhi rekodi zako. Kuona, kusahihisha au kufuta data yako, piga au tuma SMS kwa komy {support}. Taarifa {version}.

### reg.code (farmer)

- English (1 segments): To join, reply {code} {accept} within 15 minutes. Only reply if you agree to the notice we sent.
- Swahili (1 segments): Kujiunga, jibu {code} {accept} ndani ya dakika 15. Jibu tu kama unakubali taarifa tuliyotuma.

### reg.confirmed (farmer)

- English (1 segments): You are registered in the pilot. Reply {help} for the list of replies. If you get no reply from us within a day, call komy on {support}.
- Swahili (1 segments): Umesajiliwa kwenye majaribio. Jibu {help} kupata orodha ya majibu. Usipopata jibu kutoka kwetu ndani ya siku moja, mpigie komy {support}.

### reg.shared_phone (farmer)

- English (1 segments): This phone is already registered to another farmer. The pilot cannot take a shared phone yet. Your helper will invite you again later.
- Swahili (1 segments): Simu hii tayari imesajiliwa kwa mkulima mwingine. Majaribio hayawezi kupokea simu ya pamoja bado. Msaidizi wako atakualika tena baadaye.

### reg.number_change_code (farmer)

- English (1 segments): Your pilot phone number is being changed to this number. Reply {code} {accept} within 15 minutes to confirm.
- Swahili (1 segments): Namba yako ya simu ya majaribio inabadilishwa kuwa namba hii. Jibu {code} {accept} ndani ya dakika 15 kuthibitisha.

### reply.clarify (farmer)

- English (1 segments): We could not understand your reply, so nothing was recorded. Valid replies: code {accept}, {cancel} ref, {quit}, {quit} {yes} ref, {help}.
- Swahili (1 segments): Hatukuelewa jibu lako, kwa hiyo hakuna kilichorekodiwa. Majibu sahihi: namba {accept}, {cancel} kumbukumbu, {quit}, {quit} {yes} kumbukumbu, {help}.

### reply.help (farmer)

- English (1 segments): Replies: code {accept} to join. {cancel} ref to leave an open order. {quit} to leave the pilot. {help} for this list. komy: {support}.
- Swahili (1 segments): Majibu: namba {accept} kujiunga. {cancel} kumbukumbu kuondoka kwenye oda iliyo wazi. {quit} kuondoka kwenye majaribio. {help} kwa orodha hii. komy: {support}.

### reply.expired (farmer)

- English (1 segments): That request has expired, so nothing was recorded. Call komy on {support} if you need help.
- Swahili (1 segments): Ombi hilo limeisha muda, kwa hiyo hakuna kilichorekodiwa. Mpigie komy {support} ukihitaji msaada.

### reply.code_expired (farmer)

- English (1 segments): Your code had expired, so nothing was recorded. A new code follows.
- Swahili (1 segments): Namba yako ilikuwa imeisha muda, kwa hiyo hakuna kilichorekodiwa. Namba mpya inafuata.

### reply.try_again (farmer)

- English (1 segments): We could not record your reply now. Please reply again tomorrow.
- Swahili (1 segments): Hatukuweza kurekodi jibu lako sasa. Tafadhali jibu tena kesho.

### order.joined (farmer, order SMS)

- English (2 segments): Order {ref}: {quantity} {unit} {input} at KES {price} each (single-buyer price KES {reference}). Delivery {delivery_date} at {agrovet}. To leave before {close_date}, reply {cancel} {ref}. {role_line}
- Swahili (2 segments): Oda {ref}: {quantity} {unit} {input} kwa KES {price} kila moja (bei ya mnunuzi mmoja KES {reference}). Kuleta {delivery_date} kwa {agrovet}. Kuondoka kabla ya {close_date}, jibu {cancel} {ref}. {role_line}

### order.left (farmer, order SMS)

- English (1 segments): You have left order {ref} for {input}. You are still in the pilot. {role_line}
- Swahili (1 segments): Umeondoka kwenye oda {ref} ya {input}. Bado uko kwenye majaribio. {role_line}

### order.cancelled (farmer, order SMS)

- English (2 segments): Order {ref} for {input} is cancelled. If you paid a deposit, the supplier must refund it by {refund_date}. {role_line}
- Swahili (2 segments): Oda {ref} ya {input} imeghairiwa. Kama ulilipa amana, msambazaji lazima akurudishie kufikia {refund_date}. {role_line}

### order.went_ahead (farmer, order SMS)

- English (2 segments): Order {ref} for {input} goes ahead. Delivery {delivery_date} at {agrovet}. Pay the balance to the supplier on collection. {role_line}
- Swahili (2 segments): Oda {ref} ya {input} inaendelea. Kuleta {delivery_date} kwa {agrovet}. Lipa salio kwa msambazaji unapochukua. {role_line}

### order.did_not_go_ahead (farmer, order SMS)

- English (2 segments): Order {ref} for {input} did not go ahead: not enough farmers or quantity. If you paid a deposit, the supplier must refund it. {role_line}
- Swahili (2 segments): Oda {ref} ya {input} haikuendelea: wakulima au kiasi hakikutosha. Kama ulilipa amana, msambazaji lazima akurudishie. {role_line}

### order.delivery_notice (farmer, order SMS)

- English (2 segments): Reminder: order {ref} for {input} arrives at {agrovet} on {delivery_date}. Your delivery share is KES {share}. {role_line}
- Swahili (2 segments): Kumbusho: oda {ref} ya {input} inafika kwa {agrovet} tarehe {delivery_date}. Sehemu yako ya usafiri ni KES {share}. {role_line}

### quit.confirm_request (farmer)

- English (1 segments): To leave the pilot, reply {quit} {yes} {ref}. Your contact details will be deleted 6 months after you leave. To stay, do nothing.
- Swahili (1 segments): Kuondoka kwenye majaribio, jibu {quit} {yes} {ref}. Taarifa zako za mawasiliano zitafutwa miezi 6 baada ya kuondoka. Kubaki, usifanye kitu.

### quit.confirmed (farmer)

- English (1 segments): You have left the pilot. Your contact details will be deleted in 6 months unless you rejoin through your helper or komy.
- Swahili (1 segments): Umeondoka kwenye majaribio. Taarifa zako za mawasiliano zitafutwa baada ya miezi 6 usipojiunga tena kupitia msaidizi wako au komy.

### inactivity.check (farmer)

- English (1 segments): You have not ordered for a year. Do you want to stay in the pilot? Reply {help} or call komy on {support}. If we hear nothing, you will be marked as left.
- Swahili (1 segments): Hujaagiza kwa mwaka mmoja. Unataka kubaki kwenye majaribio? Jibu {help} au mpigie komy {support}. Tusiposikia chochote, utahesabiwa kuwa umeondoka.

### rights.code (farmer)

- English (1 segments): komy received your data request. Your check code is {code}. Give it to komy or your helper to confirm it is you.
- Swahili (1 segments): komy amepokea ombi lako la data. Namba yako ya uthibitisho ni {code}. Mpe komy au msaidizi wako kuthibitisha ni wewe.

### rights.access_summary (farmer)

- English (2 segments): Your data: name {name}, group {group}, language {language}, {orders} orders. Seen by your helper and your orders' supplier and agrovet. komy: {support}.
- Swahili (2 segments): Data yako: jina {name}, kikundi {group}, lugha {language}, oda {orders}. Inaonekana na msaidizi wako na msambazaji na agrovet wa oda zako. komy: {support}.

### rights.corrected (farmer)

- English (1 segments): komy has corrected your details as you asked. Call komy on {support} if anything is still wrong.
- Swahili (1 segments): komy amesahihisha taarifa zako kama ulivyoomba. Mpigie komy {support} kama bado kuna kosa.

### rights.deleted (farmer)

- English (1 segments): Your data has been deleted from the pilot as you asked. This is the last message we send to this number.
- Swahili (1 segments): Data yako imefutwa kwenye majaribio kama ulivyoomba. Huu ni ujumbe wa mwisho tunaotuma kwa namba hii.

### breach.notice (farmer)

- English (1 segments): komy must tell you that your name and phone may have been seen by someone who should not have seen them. Call komy on {support} for details.
- Swahili (1 segments): komy lazima akuambie kwamba jina na simu yako huenda yameonekana na mtu asiyestahili. Mpigie komy {support} kwa maelezo.

### party.signin_code (party or komy)

- English (1 segments): Your sign-in code is {code}. It expires in 15 minutes. Do not share it.
- Swahili (1 segments): Namba yako ya kuingia ni {code}. Inaisha baada ya dakika 15. Usiishiriki.

### party.below_minimum (party or komy)

- English (1 segments): Order {ref} for {input} fell below its minimum after go-ahead. Record in the app whether you still accept it or cancel it.
- Swahili (1 segments): Oda {ref} ya {input} imeshuka chini ya kiwango baada ya kuendelea. Rekodi kwenye programu kama bado unaikubali au unaighairi.

### ops.alert (party or komy)

- English (1 segments): {text}
- Swahili (1 segments): {text}

## Result

- Complete: every farmer-facing template has English and Swahili text, every keyword has a Swahili form, every order template carries the role line, and every farmer SMS fits in 3 segments.

Approval (to be recorded by komy as product-owner through the lead, LP-7):

- [ ] Approved as written
- [ ] Changes requested
