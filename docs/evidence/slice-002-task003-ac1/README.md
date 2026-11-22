# SLICE-002 TASK-003 AC1 screenshots (VER-005 manual check)

Taken on 2026-11-20 against the local demo (`docs/runbooks/demo.md`), built from commit d2baaef. Made-up data only.
The browser was headless Chromium: 412 px wide like a phone, plus one wide shot (11).
The order is today's demo chick order from Demo Hatchery Ltd. The farmer, Demo Farmer Akinyi, collected her line.

| Shot | What it shows |
| --- | --- |
| 01 | Helper Njeri opens the farmer's page. The problem choices on the chick line include "dead chicks" and "sick chicks". |
| 02 | The helper fills in dead chicks, quantity 3. |
| 03 | The screen after saving at d2baaef: "Not available - out of scope", although the problem was saved. Fixed in the next commit; see 12. |
| 04 | The helper's problems list shows the saved problem. |
| 05 | Demo Hatchery Ltd, the chick supplier, sees "Dead chicks, quantity 3". |
| 06 | Demo Feeds Ltd, another supplier, does not see it. |
| 07 | komy's delivery problems page lists it with no contact yet. |
| 08-09 | komy records the one supplier contact. |
| 10 | A second contact for the same problem is refused. |
| 11 | The same komy page on a wide screen, so the contact time column shows. |
| 12 | The same save after the fix, retaken on a freshly reset demo: the helper is back on the farmer's page with "Problem recorded." |

Still komy's: the manual check itself and acceptance (Q-076, Q-097).
