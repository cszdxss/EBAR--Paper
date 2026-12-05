# A reservation re-planned to admit another UE's handover (series replanning)

Build: EVAL. Runs: 20. Times in ms from o (the instant the CU records sending UE2's Path Switch Request); d = o + 3100 ms. K = 1. UE2's planned start at installation o + 900; UE1's ordinary request at o + 350, repeated every 100 ms until booked. Interruption, synchronizations and key confirmation as in the main series (`e2e_summarize.summarize`). Median (range), n.

| | MK1 | MK0 |
|---|---|---|
| runs | 10 | 10 |
| IPsec PROTECTED | 10/10 | 10/10 |
| UE1's first request: answer | ORDINARY_BOOKED, code 0 | ORDINARY_DEFERRED, code 5 |
| UE1's refusals before its booking | 0.0, n=10 | 9.0 (7.0–9.0), n=10 |
| … their codes (5 capacity, 8 busy) | none | 5,8 |
| UE1 booked | 351.1 (350.7–352.9), n=10 | 1250.9 (1050.9–1252.5), n=10 |
| UE1's permit returned (ORDINARY_RELEASED) | 635.0 (603.5–657.9), n=10 | 1534.1 (1443.0–1595.8), n=10 |
| UE1 booked − refresh's holding settled | -1154.7 (-1201.5 to -998.6), n=10 | 38.9 (7.4–100.7), n=10 |
| EBAR_ROOM REPLANNED lines per run | 1 | 0 |
| … old / new planned start | 900.0, n=10 / 1200.0, n=10 | – / – |
| … for: procedure, UE, set size | ordinary, CU UE 1, set of 1 | – |
| … booking − re-plan line | 0.0 (0.0–0.0), n=10 | – |
| … of them for capacity (code 5) / refused at the commit instant (COMMIT_REFUSED) | 0.0, n=10 / 0.0, n=10 | 6.0, n=10 / 0.0, n=10 |
| EBAR_ROOM COMMIT_REFUSED lines per run | 0 | 0 |
| install refused for a stale plan version (code 4) | 0.0, n=10 | 0.0, n=10 |
| refresh authorized (FALLBACK_AUTHORIZED) | 1202.3 (1200.3–1205.0), n=10 | 902.3 (900.4–904.6), n=10 |
| key confirmed after o | 1504.2 (1348.9–1551.8), n=10 | 1205.9 (1042.3–1237.7), n=10 |
| margin to d | 1595.8 (1548.2–1751.1), n=10 | 1894.1 (1862.3–2057.7), n=10 |
| key confirmed with the attributed E1 answer | 10/10 | 10/10 |
| UE2 synchronizations after o | 1 (refresh_intracell) | 1 (refresh_intracell) |
| UE2 interruption, sum of I_UL | 139.9 (125.5–195.1), n=10 | 156.4 (120.8–193.5), n=10 |
| permits returned (final snapshot) | 10/10 | 10/10 |
| outcome as expected | 10/10 | 10/10 |

## Per run

UE1's answers and the refresh's events in order: `replanning.jsonl`.

| Run | UE1's refusals before its booking | UE1 booked | UE1's permit returned | UE2's planned start | Refresh authorized | Key confirmed | Margin to d |
|---|---|---|---|---|---|---|---|
| `MK1_k01_20261125T125537Z` | 0 | 350.7 | 636.6 | 900 → 1200 | 1204.4 | 1490.4 | 1609.6 |
| `MK1_k02_20261125T125811Z` | 0 | 351.3 | 603.5 | 900 → 1200 | 1200.3 | 1531.3 | 1568.7 |
| `MK1_k03_20261125T130045Z` | 0 | 350.9 | 657.9 | 900 → 1200 | 1203.6 | 1529.1 | 1570.9 |
| `MK1_k04_20261125T130320Z` | 0 | 351.6 | 642.9 | 900 → 1200 | 1203.5 | 1486.6 | 1613.4 |
| `MK1_k05_20261125T130554Z` | 0 | 350.7 | 625.9 | 900 → 1200 | 1201.7 | 1490.9 | 1609.1 |
| `MK1_k06_20261125T130828Z` | 0 | 350.9 | 609.9 | 900 → 1200 | 1200.3 | 1551.8 | 1548.2 |
| `MK1_k07_20261125T131102Z` | 0 | 350.7 | 637.1 | 900 → 1200 | 1201.7 | 1514.7 | 1585.3 |
| `MK1_k08_20261125T131346Z` | 0 | 351.6 | 644.9 | 900 → 1200 | 1205.0 | 1493.7 | 1606.3 |
| `MK1_k09_20261125T131628Z` | 0 | 352.3 | 605.6 | 900 → 1200 | 1202.9 | 1348.9 | 1751.1 |
| `MK1_k10_20261125T131901Z` | 0 | 352.9 | 633.5 | 900 → 1200 | 1201.8 | 1524.6 | 1575.4 |
| `MK0_k01_20261125T125654Z` | 9 | 1251.0 | 1521.6 | 900.0 | 902.5 | 1229.8 | 1870.2 |
| `MK0_k02_20261125T125928Z` | 7 | 1050.9 | 1443.0 | 900.0 | 900.9 | 1042.3 | 2057.7 |
| `MK0_k03_20261125T130203Z` | 9 | 1250.8 | 1501.7 | 900.0 | 904.5 | 1207.3 | 1892.7 |
| `MK0_k04_20261125T130437Z` | 9 | 1251.1 | 1499.9 | 900.0 | 902.1 | 1237.7 | 1862.3 |
| `MK0_k05_20261125T130711Z` | 9 | 1251.3 | 1532.4 | 900.0 | 900.4 | 1226.8 | 1873.2 |
| `MK0_k06_20261125T130945Z` | 9 | 1250.8 | 1544.7 | 900.0 | 903.2 | 1204.6 | 1895.4 |
| `MK0_k07_20261125T131225Z` | 9 | 1250.7 | 1535.8 | 900.0 | 904.0 | 1182.6 | 1917.4 |
| `MK0_k08_20261125T131509Z` | 9 | 1251.1 | 1595.8 | 900.0 | 901.6 | 1215.0 | 1885.0 |
| `MK0_k09_20261125T131745Z` | 9 | 1252.5 | 1548.8 | 900.0 | 901.7 | 1149.8 | 1950.2 |
| `MK0_k10_20261125T132018Z` | 9 | 1250.7 | 1541.3 | 900.0 | 904.6 | 1158.9 | 1941.1 |
