# Writing, approving and ordering SMS tips (komy)

Back office → **SMS learning tips** (`/komy/tips/`). Only komy can open these pages, and the back office's second factor is required. Helpers, suppliers and agrovets are refused, and each refused attempt is logged.

## The content rule (Q-093)
> General husbandry only: no medicine, vaccine product, dose or diagnosis, and health problems are referred to a registered vet or para-professional.

The approval step shows this rule. A tip is approved only after you tick that you applied it. The platform cannot judge veterinary content for you: that judgement is yours. A new tip is inspected against the rule before its first real send (PC-4).

## Writing a tip
1. On **SMS learning tips**, fill in **Save new tip**:
   - a title that only you see;
   - the English text;
   - the Swahili text.
2. Each text must end with its stop line. The form starts with the stop line filled in, so write your tip before it.
   - English: `To stop tips, reply TIPS OFF.`
   - Swahili: `Kusimamisha vidokezo, jibu VIDOKEZO ZIMA.` (the Swahili keyword is a draft until you approve it, LP-3)
3. Each language must fit within 3 SMS.
4. The same tips go to every farmer. There is no targeting by segment.

## Approving
- Open the tip from the list. The page shows the result of the form check. Then tick the content-rule box and press **Approve tip**.
- Approval is refused, with the reason, if:
  - a language is missing;
  - a text does not end with its stop line;
  - a text needs more than 3 SMS.
- Approval records your account and the time in the event log.
- If you change either text of an approved tip, its approval is cleared and the clearing is logged. The tip is not sent until you approve it again.
  - A farmer who already received the tip does not get it again (Q-098).

## Ordering
- Under **Save send order**, list the tip codes in the order farmers should receive them, separated by commas. The code is the first 8 characters shown in the list.
- Each farmer works through this order one tip at a time. A farmer who joins late starts at tip 1.
- A tip in the order that is not approved shows as **not sendable** and is skipped.

## Before real tips (launch preconditions)
Before you switch the tips pillar on in production (LP-6), all of these must be done:
- the first 4 tips are written, approved and inspected (LP-2);
- the texts and Swahili keywords are approved (LP-3);
- the SMS checks are re-run against the contracted provider (LP-5).
