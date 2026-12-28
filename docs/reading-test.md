# PuzhaAlert: 5-order reading test

**Score: 38 of 50 facts correct and complete. 3 wrong, 9 incomplete.**

| Order | A | B | C | D | E | Total |
|---|---|---|---|---|---|---|
| Correct out of 10 | 7 | 9 | 6 | 8 | 8 | **38** |

Rule: a fact counts only if nothing the order says about it is wrong or missing.

Corrected twice on 29 Dec 2026. First reported as 45, then 43. The earlier checks missed "until the flood threat ends" (A, D), the fishing and tourist-spot rules (all five orders), the gate type in C, and C's rule about releasing more than the permitted amount.

Method: machine-read text -> facts extracted by Claude and saved -> compared with the original page images, also by Claude.
**Not yet checked by a Malayalam reader.** Treat the score as provisional.

The test covered 10 facts per order. The app now also asks whether water is already flowing. Orders A and E say it is. That fact was added after the test and isn't in the score.

## Corrected facts

| | A: 1 Aug 2026 | B: 22 Oct 2025 | C: 20 Aug 2025 | D: 7 Jul 2023 | E: 3 Aug 2020 |
|---|---|---|---|---|---|
| Order number | DCTSR/5828/2026-K1 | DCTSR/5083/2023-K1 | DCTSR/5083/2023-K1 | DCTSR/5083/2023-K1 | K1-4286/2020 |
| Dam | Poringalkuthu | Poringalkuthu | Sholayar | Poringalkuthu | Poringalkuthu |
| Gates | Sluice valves, in stages; engineer asked for this only if level reaches 422.00 m | Spillway shutters, in stages | Radial gates, in stages | Spillway shutters, lowered | Sluice valves |
| Level when written | 421.00 m, 12 noon | 419.80 m | 2662.60 ft, 3 PM | 423.00 m, 2 AM | 419.80 m, 7 AM |
| Target / maximum | Hold at 419.40 m | Max 424 m | Max 2663 ft | Max 424 m | Not above 415 m |
| Release limit | Not stated | 200 cumecs | 400 cumecs; releasing more needs permission first | Not stated | Not stated |
| Allowed hours | 6 AM-6 PM; night only in emergency with Collector's permission; until flood threat ends | Daytime | Daytime | After 6 AM on 7 Jul, until flood threat ends | 6 AM-4 PM; 4-10 Aug, or until flood threat ends |
| Public restrictions | Entering river, bathing, washing clothes, photos, fishing, riverside tourist spots | Same | Same | Same | Same |
| Bodies told to make loudspeaker warnings | 8 | 8 | 10 | 8 | 8 |

## Errors

| Order | Fact | First answer | Correct | Cause |
|---|---|---|---|---|
| B | Restrictions | "playing" in river; left out fishing and tourist spots | "bathing"; see table | Text reader: കളി read for കുളി |
| C | Restrictions | "playing" in river; left out fishing and tourist spots | "bathing"; see table | Text reader: same letter |
| C | Loudspeaker bodies | 9 | 10 | AI counted two municipalities as one |
| A | Gates | Left out the 422.00 m condition | See table | AI omission |
| A | Hours/period | Left out "until flood threat ends" | See table | AI omission, also missed in first check |
| D | Hours/period | Left out "until flood threat ends" | See table | AI omission, also missed in first check |
| E | Period | "4-10 Aug" | "...or until flood threat ends" | AI omission |
| A, D, E | Restrictions | Left out fishing and tourist spots | See table | AI omission, missed in earlier checks |
| C | Gates | Did not say radial gates | See table | AI omission, missed in earlier checks |
| C | Release limit | Left out the rule for releasing more | See table | AI omission, missed in earlier checks |

## For the Malayalam reader
Open each PDF in `samples` and check every row of the first table. Note anything wrong or missing.
Please check most carefully: release limit, allowed hours, levels, public restrictions.
