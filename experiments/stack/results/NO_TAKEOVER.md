# UE2's request unable to take the refresh over (series no_takeover)

Build: EVAL. Runs: 20. Times in ms from o (the instant the CU records sending UE2's Path Switch Request); d = o + 3100 ms. Target delay, interruption and synchronizations as in the main series (`e2e_summarize.summarize`). Median (range), n.

| | MF7 | MF3 |
|---|---|---|
| runs | 10 | 10 |
| IPsec PROTECTED | 10/10 | 10/10 |
| UE2's request taken up as | relocation (move first) | ordinary handover |
| requests refused (source lock) | 0.0, n=10 | 9.0, n=10 |
| UE2 target delay (first request to Complete in C) | 278.0 (241.5–329.7), n=10 | 1475.5 (1335.3–1527.0), n=10 |
| UE2 synchronizations after o | 2 (handover>refresh_intracell) | 2 (refresh_intracell>handover) |
| of them with a key change | 1 | 1 |
| UE2 interruption, sum of I_UL | 313.2 (255.0–366.0), n=10 | 311.6 (266.3–370.1), n=10 |
| executor of the refresh | dedicated 10 | dedicated 10 |
| refresh authorized (FALLBACK or OPPORTUNITY) | 1702.6 (1700.3–1704.4), n=10 | 1702.0 (1700.2–1704.0), n=10 |
| key confirmed after o | 1951.5 (1846.6–2016.7), n=10 | 2003.7 (1868.0–2031.1), n=10 |
| margin to d | 1148.5 (1083.3–1253.4), n=10 | 1096.3 (1068.9–1232.0), n=10 |
| key confirmed with the attributed E1 answer | 10/10 | 10/10 |
| source context release: commands / completes matched | 1.0, n=10 / 1.0, n=10 | 1.0, n=10 / 1.0, n=10 |
| permits returned (final snapshot) | 10/10 | 10/10 |
| outcome as expected | 10/10 | 10/10 |

## Per run

The events of each run in order, the expected and unexpected lines: `no_takeover.jsonl`.

| Run | UE2's requests refused | UE2 target delay | UE2 interruption | Refresh authorized | Key confirmed | Margin to d |
|---|---|---|---|---|---|---|
| `MF7_m01_20261125T122953Z` | 0 | 298.3 | 334.4 | 1700.8 | 1884.8 | 1215.2 |
| `MF7_m02_20261125T123227Z` | 0 | 303.9 | 314.4 | 1703.3 | 1965.3 | 1134.7 |
| `MF7_m03_20261125T123502Z` | 0 | 307.2 | 366.0 | 1704.2 | 2016.7 | 1083.3 |
| `MF7_m04_20261125T123737Z` | 0 | 295.3 | 350.4 | 1701.0 | 2002.6 | 1097.4 |
| `MF7_m05_20261125T124010Z` | 0 | 329.7 | 351.7 | 1704.4 | 2008.1 | 1091.9 |
| `MF7_m06_20261125T124244Z` | 0 | 256.0 | 312.1 | 1702.5 | 1928.0 | 1172.0 |
| `MF7_m07_20261125T124519Z` | 0 | 260.7 | 307.4 | 1702.9 | 1993.2 | 1106.8 |
| `MF7_m08_20261125T124754Z` | 0 | 241.5 | 255.0 | 1700.3 | 1846.6 | 1253.4 |
| `MF7_m09_20261125T125029Z` | 0 | 256.0 | 263.8 | 1702.7 | 1937.7 | 1162.3 |
| `MF7_m10_20261125T125303Z` | 0 | 259.7 | 290.7 | 1700.4 | 1934.1 | 1165.9 |
| `MF3_m01_20261125T123110Z` | 9 | 1335.3 | 308.1 | 1702.3 | 1893.4 | 1206.6 |
| `MF3_m02_20261125T123345Z` | 9 | 1475.7 | 287.5 | 1700.6 | 2003.9 | 1096.1 |
| `MF3_m03_20261125T123619Z` | 9 | 1349.6 | 266.3 | 1702.8 | 1868.0 | 1232.0 |
| `MF3_m04_20261125T123853Z` | 9 | 1523.5 | 370.1 | 1701.5 | 2030.1 | 1069.9 |
| `MF3_m05_20261125T124127Z` | 9 | 1526.9 | 331.4 | 1701.0 | 1974.2 | 1125.8 |
| `MF3_m06_20261125T124402Z` | 9 | 1468.9 | 305.1 | 1703.1 | 2026.9 | 1073.1 |
| `MF3_m07_20261125T124637Z` | 9 | 1475.2 | 317.0 | 1704.0 | 2020.7 | 1079.3 |
| `MF3_m08_20261125T124911Z` | 9 | 1503.5 | 338.8 | 1701.7 | 2003.5 | 1096.5 |
| `MF3_m09_20261125T125146Z` | 9 | 1466.9 | 310.1 | 1702.2 | 2031.1 | 1068.9 |
| `MF3_m10_20261125T125420Z` | 9 | 1527.0 | 313.1 | 1700.2 | 1972.0 | 1128.0 |
