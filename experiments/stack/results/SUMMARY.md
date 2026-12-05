# Runs on the OpenAirInterface test bed: summary

Plans: plan.tsv. Plan lines: 377. Runs: 377, one per plan line. Every run is listed in `runs.jsonl`.

The five settlement options (`OAI_EBAR_E1_SINGLE`, `OAI_EBAR_R_RELEASE_STATE`, `OAI_EBAR_R_RS_AGE_FLOOR`, `OAI_EBAR_R_SC_INSTANCE`, `OAI_EBAR_R_T7_FIX`) are on in 377 of 377 runs.

Times are medians (range) in ms from $o$ unless a table says otherwise. UE2 is the refreshed UE; UE1 is the other UE. Differences within a round are the value of the first mode minus that of the second mode in the same round (mean, 95% paired $t$ interval, range, rounds with the sign of the mean).


## 1. The four modes in the main design ($K=C_{start}=2$; UE1: handover request at $o+800$ ms and a query every 50 or 25 ms; UE2: request for cell C at $o+850$ ms)

96 runs, 24 rounds.

| Mode | Runs | Key confirmed | Outcome as designed | Refresh executed by | UE2 synchronizations after $o$ | UE2 reached cell C | UE1: handover started at | UE1 reached cell B | UE1's booking released at |
|---|---|---|---|---|---|---|---|---|---|
| ED | 24 | 24 of 24 | 24 of 24 | dedicated | refresh_intracell>handover | 24 of 24 | 832.2 (800.8–865.6) | 24 of 24 | 1109.2 (1066.2–1159.9) |
| WD | 24 | 24 of 24 | 24 of 24 | dedicated | refresh_intracell>handover | 24 of 24 | 826.5 (802.9–848.6) | 24 of 24 | 1101.2 (1061.1–1162.9) |
| MR | 24 | 24 of 24 | 24 of 24 | dedicated | handover>refresh_intracell | 24 of 24 | 830.8 (801.8–860.8) | 24 of 24 | 1107.9 (1060.7–1169.4) |
| WC | 24 | 24 of 24 | 24 of 24 | handover | handover | 24 of 24 | 824.5 (803.4–853.0) | 24 of 24 | 1103.6 (1058.9–1138.8) |

Means per mode over the complete rounds; times in ms. $K$ = 2.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 synchronizations after $o$ | Procedures of both UEs | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | ED | 12 | 288.8 | 288.7 | 45.5 | 44.8 | 311.0 | 2 | 3 | 283.2 | 1748.1 | 302.5 |
| 50 | WD | 12 | 1966.3 | 1966.3 | 1716.6 | 1715.7 | 315.5 | 2 | 3 | 1452.3 | 1746.4 | 306.3 |
| 50 | MR | 12 | 1413.2 | 1413.2 | 1194.6 | 1193.5 | 302.6 | 2 | 3 | 273.0 | 1711.8 | 306.7 |
| 50 | WC | 12 | 1134.1 | 1134.0 | 869.1 | 867.8 | 164.4 | 1 | 2 | 284.0 | 990.2 | 296.9 |

Rounds at 50 ms: interval/phase 50/0: q01, q08, q11, q14, q17, q24; interval/phase 50/25: q03, q06, q09, q16, q19, q22.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 synchronizations after $o$ | Procedures of both UEs | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 25 | ED | 12 | 333.4 | 333.3 | 44.3 | 43.4 | 328.0 | 2 | 3 | 266.4 | 1742.7 | 318.0 |
| 25 | WD | 12 | 1970.8 | 1970.8 | 1717.3 | 1716.4 | 314.9 | 2 | 3 | 1451.4 | 1750.2 | 306.6 |
| 25 | MR | 12 | 1408.0 | 1408.0 | 1197.6 | 1196.7 | 308.8 | 2 | 3 | 277.9 | 1711.4 | 312.7 |
| 25 | WC | 12 | 1129.7 | 1129.6 | 868.2 | 867.3 | 160.3 | 1 | 2 | 279.6 | 988.1 | 299.1 |

Rounds at 25 ms: interval/phase 25/0: q02, q05, q12, q15, q18, q21; interval/phase 25/12: q04, q07, q10, q13, q20, q23.


Differences within a round:

| Difference | Quantity | Rounds | Mean | 95% interval | Range | Rounds with the sign of the mean |
|---|---|---|---|---|---|---|
| WD − WC | UE2 interruption (sum of $I_{UL}$) | 24 of 24 | 152.8 | 135.7 … 169.8 | 83.3 … 221.3 | 24 of 24 |
|  | UE2 synchronizations after $o$ | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | Procedures of both UEs | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | UE2 context bytes | 24 of 24 | 759.2 | 753.5 … 764.8 | 735 … 785 | 24 of 24 |
|  | UE2 target delay | 24 of 24 | 1170.0 | 1147.6 … 1192.4 | 1071.2 … 1280.7 | 24 of 24 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 24 of 24 | 836.7 | 809.7 … 863.7 | 673.8 … 935.0 | 24 of 24 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 24 of 24 | 836.7 | 809.7 … 863.7 | 673.9 … 935.0 | 24 of 24 |
|  | UE1 target delay | 24 of 24 | 8.4 | -8.2 … 25.1 | -54.6 … 86.2 | 14 of 24 |
|  | Median query delay of a run | 24 of 24 | 10.3 | -10.9 … 31.4 | -127.1 … 112.2 | 14 of 24 |
| WC − ED | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 24 of 24 | 820.8 | 795.2 … 846.4 | 754.6 … 981.5 | 24 of 24 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 24 of 24 | 820.8 | 795.2 … 846.4 | 754.6 … 981.4 | 24 of 24 |
| ED − WC | UE2 interruption (sum of $I_{UL}$) | 24 of 24 | 157.1 | 141.7 … 172.6 | 83.3 … 229.7 | 24 of 24 |
|  | UE2 synchronizations after $o$ | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | Procedures of both UEs | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | UE2 context bytes | 24 of 24 | 756.2 | 752.6 … 759.9 | 735 … 760 | 24 of 24 |
|  | UE2 target delay | 24 of 24 | -7.0 | -22.6 … 8.5 | -67.9 … 65.9 | 13 of 24 |
|  | UE1 target delay | 24 of 24 | 12.3 | -5.2 … 29.7 | -63.0 … 94.4 | 14 of 24 |
|  | Median query delay of a run | 24 of 24 | 2.9 | -19.9 … 25.7 | -93.3 … 119.8 | 12 of 24 |
| MR − WC | UE2 interruption (sum of $I_{UL}$) | 24 of 24 | 143.3 | 129.1 … 157.5 | 79.8 … 206.2 | 24 of 24 |
|  | UE2 synchronizations after $o$ | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | Procedures of both UEs | 24 of 24 | 1 | 1.0 … 1.0 | 1 … 1 | 24 of 24 |
|  | UE2 context bytes | 24 of 24 | 722.5 | 717.3 … 727.7 | 700 … 750 | 24 of 24 |
|  | UE2 target delay | 24 of 24 | -6.3 | -27.3 … 14.6 | -116.5 … 80.0 | 14 of 24 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 24 of 24 | 278.8 | 242.5 … 315.1 | 101.6 … 458.7 | 24 of 24 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 24 of 24 | 278.8 | 242.5 … 315.1 | 101.7 … 458.8 | 24 of 24 |
|  | UE1 target delay | 24 of 24 | 11.7 | -3.7 … 27.2 | -38.2 … 80.4 | 12 of 24 |
|  | Median query delay of a run | 24 of 24 | 11.0 | -8.0 … 30.0 | -66.7 … 125.0 | 14 of 24 |

$I_{UL}$ of the refresh's intra-cell synchronization (ED, WD, MR): median 159.6 ms (IQR 138.5–179.1, n = 72). $I_{UL}$ of UE2's handover to cell C, median (IQR): ED 165.1 (135.4–173.4); WD 141.1 (138.9–176.3); MR 145.4 (133.4–170.9); WC 171.8 (138.3–176.3) ms.

Query workload on UE1 per run, median (range): sent ED 130.0 (87–173), accepted 99.0 (87–118), completed 99.0 (87–118); WD 130.0 (87–173), accepted 97.5 (87–116), completed 97.5 (87–115); MR 130.0 (87–173), accepted 99.0 (87–118), completed 99.0 (87–118); WC 130.0 (87–173), accepted 98.0 (87–118), completed 98.0 (87–118).

## 2. Further scenarios

Per run in `RUNS.csv`, with UE1's booking events (`ue1_ordinary_events`), the replacement checks of UE2's handover requests (`replacement_checks_refused`, `replacement_checks_passed`), $t_{cp}$, $t_{e1}$, UE2's synchronizations (`sync_kinds`), the record at the end (`final_record`), the admission probe and the states at $o+2.5$ s and $o+3.0$ s.

| Scenario | $K$ | Runs | UE2's reservation | Executor | Key confirmed ($t_{done}$) | Margin to $d$ | Failure after $d$ | Holding settled by | Settled at | Confirmed by $d$ | State at $d$ | Outcome as designed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FALLBACK | 1 | 10 | ARMED | dedicated | 1981.7 (1890.6–2010.7) | 1118.3 (1089.3–1209.4) | – | end of the intra-cell exchange | 1982.4 (1891.6–2011.8) | 10 of 10 | REFRESHED | 10 of 10 |
| RESERVED | 1 | 10 | ARMED | dedicated | 1997.7 (1847.7–2027.5) | 1102.3 (1072.5–1252.3) | – | end of the intra-cell exchange | 1998.5 (1849.4–2028.4) | 10 of 10 | REFRESHED | 10 of 10 |
| RESERVED2 | 2 | 10 | ARMED | dedicated | 2003.2 (1892.2–2045.1) | 1096.8 (1054.9–1207.8) | – | end of the intra-cell exchange | 2004.0 (1894.6–2046.7) | 10 of 10 | REFRESHED | 10 of 10 |
| R1REFUSE | 1 | 10 | ARMED | dedicated | 1916.8 (1848.1–2024.4) | 1183.2 (1075.6–1251.9) | – | end of the intra-cell exchange | 1918.4 (1848.9–2028.5) | 10 of 10 | REFRESHED | 10 of 10 |
| R1K2 | 2 | 10 | ARMED | handover | 1129.2 (1093.5–1171.9) | 1970.8 (1928.1–2006.5) | – | Release Complete of the source DU context | 1131.4 (1095.5–1175.2) | 10 of 10 | REFRESHED | 10 of 10 |
| R1RETRY | 1 | 10 | ARMED | handover | 1364.6 (1302.6–1458.1) | 1735.4 (1641.9–1797.4) | – | Release Complete of the source DU context | 1366.4 (1303.6–1460.8) | 10 of 10 | REFRESHED | 10 of 10 |
| COMPLETING | 1 | 10 | ARMED | handover | 1133.8 (1098.5–1156.2) | 1966.2 (1943.8–2001.5) | – | Release Complete of the source DU context | 1136.6 (1101.2–1159.5) | 10 of 10 | REFRESHED | 10 of 10 |
| NONCOMPLETE | 1 | 10 | ARMED | handover | 1118.0 (1057.7–1162.7) | 1982.0 (1937.3–2042.3) | – | Release Complete of the source DU context | 1119.8 (1059.4–1164.0) | 10 of 10 | REFRESHED | 10 of 10 |
| HELD | 1 | 10 | INSTALL_REJECTED CAPACITY | none | – | – | – | not settled | – | 0 of 10 | SERVED-OLD | 10 of 10 |
| HELD (observed for 65 s) | 1 | 10 | INSTALL_REJECTED CAPACITY | none | – | – | – | not settled | – | 0 of 10 | SERVED-OLD | 10 of 10 |
| HELD2 | 2 | 10 | ARMED | handover | 1125.8 (1057.0–1153.7) | 1974.2 (1946.3–2043.0) | – | Release Complete of the source DU context | 1128.0 (1058.2–1154.9) | 10 of 10 | REFRESHED | 10 of 10 |
| DROPCONF_WC | 1 | 10 | ARMED | handover | – | – | 2.8 (0.1–5.1) | Release Complete of the source DU context | 1118.2 (1095.1–1171.3) | 0 of 10 | UNKNOWN ×9, ATTACHED-ONLY ×1 | 10 of 10 |
| DROPCONF_FB | 1 | 10 | ARMED | dedicated | – | – | 3.8 (0.6–4.5) | end of the intra-cell exchange | 1972.2 (1847.9–2052.8) | 0 of 10 | UNKNOWN ×6, REFRESH-IN-PROGRESS ×3, ATTACHED-ONLY ×1 | 10 of 10 |
| FAILSETTLE | 1 | 10 | ARMED | dedicated | – | – | -591.9 (-594.8 to -590.2) | certificate: Release Complete | 2832.1 (2830.1–2835.4) | 0 of 10 | STOPPED | 10 of 10 |
| RESET | 1 | 10 | ARMED | dedicated | – | – | -592.7 (-594.7 to -590.7) | certificate: Reset Acknowledge | 10315.4 (10214.5–11921.4) | 0 of 10 | UNKNOWN | 10 of 10 |
| E1F_T0 | 1 | 2 | ARMED | dedicated | 1996.8 (1995.0–1998.5) | 1103.2 (1101.5–1105.0) | – | end of the intra-cell exchange | 1998.5 (1997.0–2000.0) | 2 of 2 | REFRESHED | 2 of 2 |
| E1F_T0 (--probe-interval-ms 2) | 1 | 3 | ARMED | dedicated | 1961.7 (1954.9–1991.2) | 1138.3 (1108.8–1145.1) | – | end of the intra-cell exchange | 1962.6 (1956.4–1992.3) | 3 of 3 | REFRESHED | 3 of 3 |
| E1F_T1 | 1 | 2 | ARMED | dedicated | – | – | 2.2 (0.5–4.0) | end of the intra-cell exchange | 2037.2 (2031.5–2042.9) | 0 of 2 | REFRESH-IN-PROGRESS ×1, UNKNOWN ×1 | 2 of 2 |
| E1F_T1 (--probe-interval-ms 2) | 1 | 3 | ARMED | dedicated | – | – | 2.3 (1.7–2.6) | end of the intra-cell exchange | 1995.1 (1858.7–2028.5) | 0 of 3 | UNKNOWN | 3 of 3 |
| E1F_T2A | 1 | 2 | ARMED | dedicated | – | – | 2.0 (1.9–2.1) | end of the intra-cell exchange | 2040.5 (2001.6–2079.5) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T2A (--e1-delay-ms 800) | 1 | 2 | ARMED | dedicated | – | – | 1.2 (0.9–1.5) | end of the intra-cell exchange | 1930.3 (1874.5–1986.1) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T2A (--probe-interval-ms 2) | 1 | 3 | ARMED | dedicated | – | – | 2.7 (1.8–6.0) | end of the intra-cell exchange | 2010.2 (1997.4–2027.5) | 0 of 3 | UNKNOWN ×2, ATTACHED-ONLY ×1 | 3 of 3 |
| E1F_T2A (--e1-delay-ms 800 --e1-t-ms 1200) | 1 | 2 | ARMED | dedicated | 2518.2 (2515.8–2520.6) | 581.8 (579.4–584.2) | – | end of the intra-cell exchange | 1928.7 (1849.7–2007.6) | 2 of 2 | REFRESHED | 2 of 2 |
| E1F_T2A (--e1-t-ms 2000 --probe-interval-ms 2) | 1 | 2 | ARMED | dedicated | – | – | 3.6 (3.5–3.7) | end of the intra-cell exchange | 1953.5 (1927.8–1979.3) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T2B | 1 | 2 | ARMED | dedicated | – | – | 2.8 (2.1–3.4) | end of the intra-cell exchange | 1982.2 (1959.3–2005.0) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T2B (--e1-delay-ms 800) | 1 | 2 | ARMED | dedicated | – | – | 2.2 (2.1–2.2) | end of the intra-cell exchange | 1942.2 (1922.2–1962.2) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T2B (--e1-delay-ms 800 --e1-t-ms 1200) | 1 | 2 | ARMED | dedicated | 2517.1 (2516.2–2518.0) | 582.9 (582.0–583.8) | – | end of the intra-cell exchange | 2041.2 (2014.0–2068.5) | 2 of 2 | REFRESHED | 2 of 2 |
| E1F_T3 | 1 | 2 | ARMED | dedicated | – | – | 2.6 (0.6–4.6) | end of the intra-cell exchange | 1965.0 (1909.8–2020.2) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T3 (--e1-t-ms 1200) | 1 | 2 | ARMED | dedicated | – | – | 1.9 (1.1–2.8) | end of the intra-cell exchange | 1870.2 (1844.6–1895.8) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_T3 (--probe-interval-ms 2) | 1 | 3 | ARMED | dedicated | – | – | 1.8 (0.7–2.7) | end of the intra-cell exchange | 2003.1 (1962.8–2018.3) | 0 of 3 | UNKNOWN ×2, ATTACHED-ONLY ×1 | 3 of 3 |
| E1F_T3 (--e1-t-ms 2000 --probe-interval-ms 2) | 1 | 3 | ARMED | dedicated | – | – | 4.8 (2.7–4.9) | end of the intra-cell exchange | 2005.0 (1998.2–2014.3) | 0 of 3 | UNKNOWN | 3 of 3 |
| E1F_T4 | 1 | 2 | ARMED | dedicated | – | – | 0.5 (0.1–0.9) | end of the intra-cell exchange | 1986.2 (1973.7–1998.8) | 0 of 2 | UNKNOWN ×1, REFRESH-IN-PROGRESS ×1 | 2 of 2 |
| E1F_T4 (--e1-t-ms 1200) | 1 | 2 | ARMED | dedicated | – | – | 1.0 (0.3–1.6) | end of the intra-cell exchange | 1927.5 (1862.9–1992.1) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_WC_T0 | 1 | 2 | ARMED | handover | 1121.8 (1092.3–1151.2) | 1978.2 (1948.8–2007.7) | – | Release Complete of the source DU context | 1123.8 (1095.2–1152.3) | 2 of 2 | REFRESHED | 2 of 2 |
| E1F_WC_T1 | 1 | 2 | ARMED | handover | – | – | 4.7 (4.3–5.1) | Release Complete of the source DU context | 1117.0 (1103.0–1130.9) | 0 of 2 | UNKNOWN ×1, ATTACHED-ONLY ×1 | 2 of 2 |
| E1F_WC_T1 (--probe-interval-ms 2) | 1 | 3 | ARMED | handover | – | – | 2.1 (1.1–4.4) | Release Complete of the source DU context | 1139.8 (1104.6–1145.5) | 0 of 3 | UNKNOWN | 3 of 3 |
| E1F_WC_T2A | 1 | 2 | ARMED | handover | – | – | 3.7 (2.4–5.0) | Release Complete of the source DU context | 1103.4 (1101.3–1105.6) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_WC_T2B | 1 | 2 | ARMED | handover | – | – | 1.4 (0.4–2.4) | Release Complete of the source DU context | 1139.2 (1106.8–1171.6) | 0 of 2 | ATTACHED-ONLY ×1, UNKNOWN ×1 | 2 of 2 |
| E1F_WC_T3 | 1 | 2 | ARMED | handover | – | – | 2.5 (1.2–3.8) | Release Complete of the source DU context | 1101.9 (1101.6–1102.2) | 0 of 2 | UNKNOWN | 2 of 2 |
| E1F_WC_T3 (--probe-interval-ms 2) | 1 | 3 | ARMED | handover | – | – | 2.0 (0.9–3.9) | Release Complete of the source DU context | 1148.9 (1095.0–1152.2) | 0 of 3 | UNKNOWN | 3 of 3 |
| E1F_WC_T4 | 1 | 2 | ARMED | handover | – | – | 2.8 (1.2–4.4) | Release Complete of the source DU context | 1150.0 (1146.6–1153.4) | 0 of 2 | UNKNOWN | 2 of 2 |

`RESERVED` (one permit), per run: settlement of the refresh's holding and booking of UE1's handover (ms from $o$). In order in 10 of 10 runs.

| Run | UE1's requests not admitted (first–last) | Refresh authorized | Holding settled | UE1 booked | Booked − settled | Order |
|---|---|---|---|---|---|---|
| `RESERVED_s01_20261125T001257Z` | 9 as DEFERRED(CAPACITY);REFUSED(BUSY) (1200.9–2000.8) | 1704.5 | 2001.7 | 2101.3 | 99.6 | in order |
| `RESERVED_s02_20261125T010939Z` | 9 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.0–2000.7) | 1700.9 | 2022.5 | 2101.1 | 78.6 | in order |
| `RESERVED_s03_20261125T012629Z` | 7 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.3–1800.8) | 1702.9 | 1849.4 | 1900.9 | 51.5 | in order |
| `RESERVED_s04_20261125T015622Z` | 9 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.0–2001.9) | 1704.5 | 2017.1 | 2101.8 | 84.7 | in order |
| `RESERVED_s05_20261125T025929Z` | 8 as DEFERRED(CAPACITY);REFUSED(BUSY) (1200.9–1901.3) | 1702.5 | 1995.3 | 2000.8 | 5.5 | in order |
| `RESERVED_s06_20261125T033500Z` | 8 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.2–1901.3) | 1704.0 | 1984.1 | 2003.2 | 19.1 | in order |
| `RESERVED_s07_20261125T043921Z` | 9 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.3–2001.0) | 1702.4 | 2009.6 | 2101.4 | 91.8 | in order |
| `RESERVED_s08_20261125T045610Z` | 9 as DEFERRED(CAPACITY);REFUSED(BUSY) (1201.5–2000.9) | 1704.4 | 2028.4 | 2101.6 | 73.2 | in order |
| `RESERVED_s09_20261125T052619Z` | 8 as DEFERRED(CAPACITY);REFUSED(BUSY) (1200.7–1901.3) | 1703.5 | 1976.9 | 2001.0 | 24.1 | in order |
| `RESERVED_s10r_20261125T075643Z` | 8 as DEFERRED(CAPACITY);REFUSED(BUSY) (1200.9–1901.1) | 1701.2 | 1953.1 | 2001.0 | 47.9 | in order |

Authorization to confirmation ($q-a$) over the 269 confirming runs of this summary: median 278.5 ms, largest 818.5 ms (`E1F_T2A_t01_20261125T085427Z`); 4 of them exceed the service budget $B_{svc}$ = 500 ms (the service bound $L$ is 800 ms).

## 3. Four modes, one moving UE ($K=1$, UE1 static, no query)

24 runs, 6 rounds.

| Mode | Runs | Key confirmed | Outcome as designed | Refresh executed by | UE2 synchronizations after $o$ | UE2 reached cell C | UE1: handover started at | UE1 reached cell B | UE1's booking released at |
|---|---|---|---|---|---|---|---|---|---|
| ED | 6 | 6 of 6 | 6 of 6 | dedicated | refresh_intracell>handover | 6 of 6 | – | 0 of 6 | – |
| WD | 6 | 6 of 6 | 6 of 6 | dedicated | refresh_intracell>handover | 6 of 6 | – | 0 of 6 | – |
| MR | 6 | 6 of 6 | 6 of 6 | dedicated | handover>refresh_intracell | 6 of 6 | – | 0 of 6 | – |
| WC | 6 | 6 of 6 | 6 of 6 | handover | handover | 6 of 6 | – | 0 of 6 | – |

Means per mode over the complete rounds; times in ms. $K$ = 1.

| Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 synchronizations after $o$ | Procedures of both UEs | UE2 target delay | UE2 context bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| ED | 6 | 278.7 | 278.7 | 44.6 | 43.5 | 312.3 | 2 | 2 | 264.6 | 1746 |
| WD | 6 | 1950.4 | 1950.4 | 1716.3 | 1715.1 | 302.5 | 2 | 2 | 1414.4 | 1750.2 |
| MR | 6 | 1384.7 | 1384.6 | 1169.9 | 1168.4 | 297.3 | 2 | 2 | 277.0 | 1711 |
| WC | 6 | 1139.3 | 1139.2 | 867.9 | 867.0 | 177.6 | 1 | 1 | 289.2 | 990.2 |

Differences within a round:

| Difference | Quantity | Rounds | Mean | 95% interval | Range | Rounds with the sign of the mean |
|---|---|---|---|---|---|---|
| WD − WC | UE2 interruption (sum of $I_{UL}$) | 6 of 6 | 124.9 | 79.7 … 170.2 | 63.3 … 177.8 | 6 of 6 |
|  | UE2 synchronizations after $o$ | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | Procedures of both UEs | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | UE2 context bytes | 6 of 6 | 760 | 760.0 … 760.0 | 760 … 760 | 6 of 6 |
|  | UE2 target delay | 6 of 6 | 1125.2 | 1048.7 … 1201.6 | 1038.7 … 1206.5 | 6 of 6 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 6 of 6 | 811.1 | 729.4 … 892.8 | 686.0 … 878.4 | 6 of 6 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 6 of 6 | 811.2 | 729.5 … 892.9 | 686.1 … 878.4 | 6 of 6 |
| WC − ED | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 6 of 6 | 860.5 | 769.2 … 951.9 | 771.0 … 970.5 | 6 of 6 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 6 of 6 | 860.5 | 769.2 … 951.9 | 771.0 … 970.5 | 6 of 6 |
| ED − WC | UE2 interruption (sum of $I_{UL}$) | 6 of 6 | 134.7 | 88.6 … 180.8 | 72.8 … 186.6 | 6 of 6 |
|  | UE2 synchronizations after $o$ | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | Procedures of both UEs | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | UE2 context bytes | 6 of 6 | 755.8 | 745.1 … 766.5 | 735 … 760 | 6 of 6 |
|  | UE2 target delay | 6 of 6 | -24.6 | -55.3 … 6.1 | -54.4 … 21.7 | 5 of 6 |
| MR − WC | UE2 interruption (sum of $I_{UL}$) | 6 of 6 | 119.7 | 63.4 … 176.1 | 60.8 … 189.9 | 6 of 6 |
|  | UE2 synchronizations after $o$ | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | Procedures of both UEs | 6 of 6 | 1 | 1.0 … 1.0 | 1 … 1 | 6 of 6 |
|  | UE2 context bytes | 6 of 6 | 720.8 | 710.1 … 731.5 | 700 … 725 | 6 of 6 |
|  | UE2 target delay | 6 of 6 | -12.2 | -37.3 … 12.9 | -44.5 … 20.2 | 3 of 6 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 6 of 6 | 245.4 | 146.9 … 343.9 | 129.9 … 350.3 | 6 of 6 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 6 of 6 | 245.4 | 147.0 … 343.9 | 129.9 … 350.3 | 6 of 6 |

$I_{UL}$ of the refresh's intra-cell synchronization (ED, WD, MR): median 149.9 ms (IQR 131.8–172.2, n = 18). $I_{UL}$ of UE2's handover to cell C, median (IQR): ED 136.2 (132.3–160.6); WD 169.7 (147.0–172.9); MR 149.8 (129.3–170.9); WC 170.2 (169.2–186.7) ms.

## 4. Four modes with a 45 s pause before each run

16 runs, 4 rounds.

| Mode | Runs | Key confirmed | Outcome as designed | Refresh executed by | UE2 synchronizations after $o$ | UE2 reached cell C | UE1: handover started at | UE1 reached cell B | UE1's booking released at |
|---|---|---|---|---|---|---|---|---|---|
| ED | 4 | 4 of 4 | 4 of 4 | dedicated | refresh_intracell>handover | 4 of 4 | 812.2 (803.0–828.1) | 4 of 4 | 1097.5 (1089.4–1159.1) |
| WD | 4 | 4 of 4 | 4 of 4 | dedicated | refresh_intracell>handover | 4 of 4 | 835.2 (804.1–844.3) | 4 of 4 | 1122.7 (1054.6–1147.0) |
| MR | 4 | 4 of 4 | 4 of 4 | dedicated | handover>refresh_intracell | 4 of 4 | 821.9 (811.5–844.7) | 4 of 4 | 1100.8 (1060.9–1109.8) |
| WC | 4 | 4 of 4 | 4 of 4 | handover | handover | 4 of 4 | 830.1 (803.2–842.7) | 4 of 4 | 1101.4 (1082.9–1133.4) |

Means per mode over the complete rounds; times in ms. $K$ = 2.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 synchronizations after $o$ | Procedures of both UEs | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | ED | 2 | 274.5 | 274.5 | 42.1 | 41.5 | 329.6 | 2 | 3 | 294.1 | 1736 | 295.4 |
| 50 | WD | 2 | 2032.2 | 2032.2 | 1716.0 | 1715.3 | 332.8 | 2 | 3 | 1530.2 | 1746 | 334.6 |
| 50 | MR | 2 | 1405.4 | 1405.4 | 1195.8 | 1194.9 | 332.4 | 2 | 3 | 303.1 | 1711 | 281.3 |
| 50 | WC | 2 | 1131.3 | 1131.3 | 868.6 | 868.1 | 151.3 | 1 | 2 | 281.2 | 986 | 312.7 |

Rounds at 50 ms: interval/phase 50/0: p01; interval/phase 50/25: p03.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 synchronizations after $o$ | Procedures of both UEs | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 25 | ED | 2 | 349.2 | 349.2 | 43.3 | 42.5 | 340.0 | 2 | 3 | 270.8 | 1746 | 322.4 |
| 25 | WD | 2 | 2011.2 | 2011.1 | 1717.1 | 1715.9 | 339.5 | 2 | 3 | 1503.1 | 1746 | 283.9 |
| 25 | MR | 2 | 1419.3 | 1419.3 | 1231.3 | 1230.3 | 273.6 | 2 | 3 | 269.0 | 1711 | 299.8 |
| 25 | WC | 2 | 1119.1 | 1119.1 | 866.0 | 865.1 | 134.4 | 1 | 2 | 269.1 | 986 | 292.6 |

Rounds at 25 ms: interval/phase 25/0: p02; interval/phase 25/12: p04.


Differences within a round:

| Difference | Quantity | Rounds | Mean | 95% interval | Range | Rounds with the sign of the mean |
|---|---|---|---|---|---|---|
| WD − WC | UE2 interruption (sum of $I_{UL}$) | 4 of 4 | 193.3 | 143.8 … 242.8 | 161.2 … 232.7 | 4 of 4 |
|  | UE2 synchronizations after $o$ | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | Procedures of both UEs | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | UE2 context bytes | 4 of 4 | 760 | 760.0 … 760.0 | 760 … 760 | 4 of 4 |
|  | UE2 target delay | 4 of 4 | 1241.5 | 1222.3 … 1260.6 | 1224.3 … 1252.2 | 4 of 4 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 4 of 4 | 896.5 | 848.1 … 944.8 | 864.4 … 925.0 | 4 of 4 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 4 of 4 | 896.5 | 848.1 … 944.8 | 864.3 … 925.0 | 4 of 4 |
|  | UE1 target delay | 4 of 4 | 6.6 | -67.2 … 80.4 | -52.2 … 51.4 | 2 of 4 |
|  | Median query delay of a run | 4 of 4 | 56.1 | -77.8 … 190.1 | -65.1 … 113.4 | 3 of 4 |
| WC − ED | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 4 of 4 | 813.3 | 698.7 … 928.0 | 768.0 … 920.1 | 4 of 4 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 4 of 4 | 813.3 | 698.7 … 928.0 | 768.0 … 920.1 | 4 of 4 |
| ED − WC | UE2 interruption (sum of $I_{UL}$) | 4 of 4 | 191.9 | 146.4 … 237.4 | 151.5 … 217.3 | 4 of 4 |
|  | UE2 synchronizations after $o$ | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | Procedures of both UEs | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | UE2 context bytes | 4 of 4 | 755 | 739.1 … 770.9 | 740 … 760 | 4 of 4 |
|  | UE2 target delay | 4 of 4 | 7.3 | -84.9 … 99.4 | -57.4 … 83.1 | 2 of 4 |
|  | UE1 target delay | 4 of 4 | 6.2 | -52.1 … 64.6 | -37.5 … 52.2 | 3 of 4 |
|  | Median query delay of a run | 4 of 4 | -0.6 | -109.4 … 108.2 | -65.3 … 78.1 | 2 of 4 |
| MR − WC | UE2 interruption (sum of $I_{UL}$) | 4 of 4 | 160.1 | 79.0 … 241.3 | 126.4 … 235.7 | 4 of 4 |
|  | UE2 synchronizations after $o$ | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | Procedures of both UEs | 4 of 4 | 1 | 1.0 … 1.0 | 1 … 1 | 4 of 4 |
|  | UE2 context bytes | 4 of 4 | 725 | 725.0 … 725.0 | 725 … 725 | 4 of 4 |
|  | UE2 target delay | 4 of 4 | 10.9 | -50.9 … 72.7 | -19.6 … 62.4 | 2 of 4 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 4 of 4 | 287.2 | 79.3 … 495.1 | 158.3 … 409.1 | 4 of 4 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 4 of 4 | 287.2 | 79.2 … 495.1 | 158.3 … 409.1 | 4 of 4 |
|  | UE1 target delay | 4 of 4 | -12.1 | -56.5 … 32.3 | -34.4 … 27.6 | 3 of 4 |
|  | Median query delay of a run | 4 of 4 | 0.7 | -79.7 … 81.2 | -50.1 … 68.1 | 2 of 4 |

$I_{UL}$ of the refresh's intra-cell synchronization (ED, WD, MR): median 157.9 ms (IQR 134.4–182.2, n = 12). $I_{UL}$ of UE2's handover to cell C, median (IQR): ED 161.9 (143.8–180.6); WD 180.5 (168.5–185.2); MR 158.7 (144.7–174.0); WC 134.4 (131.3–145.9) ms.

Query workload on UE1 per run, median (range): sent ED 130.0 (87–173), accepted 100.5 (87–116), completed 100.5 (87–116); WD 130.0 (87–173), accepted 100.5 (87–114), completed 100.0 (87–114); MR 130.0 (87–173), accepted 99.5 (87–113), completed 99.5 (87–113); WC 130.0 (87–173), accepted 96.5 (87–119), completed 95.5 (87–119).

## 4a. Four modes with an echo probe every 20 ms from the UPF to UE2

32 runs, 8 rounds.

| Mode | Runs | Key confirmed | Outcome as designed | Refresh executed by | UE2 synchronizations after $o$ | UE2 reached cell C | UE1: handover started at | UE1 reached cell B | UE1's booking released at |
|---|---|---|---|---|---|---|---|---|---|
| ED | 8 | 8 of 8 | 8 of 8 | dedicated | refresh_intracell>handover | 8 of 8 | 821.5 (811.1–845.3) | 8 of 8 | 1114.7 (1065.4–1137.8) |
| WD | 8 | 8 of 8 | 8 of 8 | dedicated | refresh_intracell>handover | 8 of 8 | 820.3 (807.2–847.0) | 8 of 8 | 1083.4 (1066.8–1166.9) |
| MR | 8 | 8 of 8 | 8 of 8 | dedicated | handover>refresh_intracell | 8 of 8 | 836.8 (811.6–869.2) | 8 of 8 | 1106.3 (1065.1–1174.4) |
| WC | 8 | 8 of 8 | 8 of 8 | handover | handover | 8 of 8 | 832.8 (808.4–845.1) | 8 of 8 | 1094.8 (1056.0–1138.8) |

Means per mode over the complete rounds; times in ms. $K$ = 2.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 echo requests sent in $[o, o+5\,\mathrm{s}]$ without a reply, times the probe interval | UE2 time without echo replies in $[o, o+5\,\mathrm{s}]$ (stretches above five probe intervals) | UE2 first echo reply after $o$ | UE2 longest gap between echo replies that begins after $o$ | UE2 synchronizations after $o$ | UE2 target delay | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | ED | 4 | 342.6 | 342.6 | 45.4 | 44.4 | 318.9 | 170.0 | 758.3 | 483.4 | 274.9 | 2 | 262.8 | 298.6 |
| 50 | WD | 4 | 1967.3 | 1967.3 | 1719.0 | 1718.1 | 331.9 | 210.0 | 785.5 | 149.9 | 567.2 | 2 | 1447.3 | 298.4 |
| 50 | MR | 4 | 1458.2 | 1458.2 | 1187.0 | 1184.5 | 320.6 | 190.0 | 923.5 | 146.6 | 444.2 | 2 | 274.1 | 317.9 |
| 50 | WC | 4 | 1106.5 | 1106.5 | 867.5 | 866.6 | 152.4 | 35.0 | 499.1 | 165.4 | 333.7 | 1 | 256.4 | 290.2 |

Rounds at 50 ms: interval/phase 50/0: u01, u08; interval/phase 50/25: u03, u06.

| Query interval | Mode | Rounds | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$: UP_EVIDENCED) | New key applied at the CU-UP | UE2 interruption (sum of $I_{UL}$) | UE2 echo requests sent in $[o, o+5\,\mathrm{s}]$ without a reply, times the probe interval | UE2 time without echo replies in $[o, o+5\,\mathrm{s}]$ (stretches above five probe intervals) | UE2 first echo reply after $o$ | UE2 longest gap between echo replies that begins after $o$ | UE2 synchronizations after $o$ | UE2 target delay | UE1 target delay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 25 | ED | 4 | 309.9 | 309.9 | 45.7 | 44.7 | 325.3 | 175.0 | 846.3 | 492.5 | 353.8 | 2 | 269.2 | 306.1 |
| 25 | WD | 4 | 1979.3 | 1979.3 | 1717.2 | 1716.4 | 331.5 | 240.0 | 786.8 | 142.4 | 586.5 | 2 | 1441.1 | 295.8 |
| 25 | MR | 4 | 1465.2 | 1465.2 | 1213.8 | 1212.9 | 297.5 | 180.0 | 889.8 | 170.3 | 491.6 | 2 | 260.9 | 296.6 |
| 25 | WC | 4 | 1104.9 | 1104.9 | 866.8 | 866.0 | 147.8 | 20.0 | 472.7 | 159.2 | 313.5 | 1 | 254.8 | 296.9 |

Rounds at 25 ms: interval/phase 25/0: u02, u05; interval/phase 25/12: u04, u07.


Differences within a round:

| Difference | Quantity | Rounds | Mean | 95% interval | Range | Rounds with the sign of the mean |
|---|---|---|---|---|---|---|
| WD − WC | UE2 interruption (sum of $I_{UL}$) | 8 of 8 | 181.6 | 149.8 … 213.3 | 124.8 … 236.8 | 8 of 8 |
|  | UE2 echo requests sent in $[o, o+5\,\mathrm{s}]$ without a reply, times the probe interval | 8 of 8 | 197.5 | 124.1 … 270.9 | 40.0 … 300.0 | 8 of 8 |
|  | UE2 time without echo replies in $[o, o+5\,\mathrm{s}]$ (stretches above five probe intervals) | 8 of 8 | 300.3 | 255.0 … 345.5 | 235.1 … 396.7 | 8 of 8 |
|  | UE2 first echo reply after $o$ | 8 of 8 | -16.1 | -60.1 … 27.8 | -101.3 … 21.9 | 4 of 8 |
|  | UE2 longest gap between echo replies that begins after $o$ | 8 of 8 | 253.2 | 165.9 … 340.5 | 83.6 … 377.6 | 8 of 8 |
|  | UE2 synchronizations after $o$ | 8 of 8 | 1 | 1.0 … 1.0 | 1 … 1 | 8 of 8 |
|  | UE2 target delay | 8 of 8 | 1188.5 | 1119.2 … 1257.8 | 1042.2 … 1281.7 | 8 of 8 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 8 of 8 | 867.6 | 816.0 … 919.2 | 748.2 … 922.9 | 8 of 8 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 8 of 8 | 867.6 | 816.0 … 919.2 | 748.2 … 922.9 | 8 of 8 |
|  | UE1 target delay | 8 of 8 | 3.5 | -24.1 … 31.2 | -46.0 … 69.7 | 4 of 8 |
| WC − ED | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 8 of 8 | 779.4 | 728.4 … 830.4 | 674.1 … 870.9 | 8 of 8 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 8 of 8 | 779.5 | 728.5 … 830.4 | 674.1 … 870.8 | 8 of 8 |
| ED − WC | UE2 interruption (sum of $I_{UL}$) | 8 of 8 | 172.0 | 143.9 … 200.0 | 131.2 … 234.7 | 8 of 8 |
|  | UE2 echo requests sent in $[o, o+5\,\mathrm{s}]$ without a reply, times the probe interval | 8 of 8 | 145.0 | 118.6 … 171.4 | 80.0 … 180.0 | 8 of 8 |
|  | UE2 time without echo replies in $[o, o+5\,\mathrm{s}]$ (stretches above five probe intervals) | 8 of 8 | 316.4 | 201.0 … 431.8 | 19.6 … 501.0 | 8 of 8 |
|  | UE2 first echo reply after $o$ | 8 of 8 | 325.6 | 300.5 … 350.8 | 292.6 … 366.4 | 8 of 8 |
|  | UE2 longest gap between echo replies that begins after $o$ | 8 of 8 | -9.3 | -111.0 … 92.5 | -278.5 … 134.6 | 4 of 8 |
|  | UE2 synchronizations after $o$ | 8 of 8 | 1 | 1.0 … 1.0 | 1 … 1 | 8 of 8 |
|  | UE2 target delay | 8 of 8 | 10.4 | -7.1 … 27.8 | -7.7 … 48.7 | 4 of 8 |
|  | UE1 target delay | 8 of 8 | 8.7 | -12.5 … 30.0 | -28.0 … 51.7 | 4 of 8 |
| MR − WC | UE2 interruption (sum of $I_{UL}$) | 8 of 8 | 159.0 | 121.7 … 196.2 | 85.5 … 221.6 | 8 of 8 |
|  | UE2 echo requests sent in $[o, o+5\,\mathrm{s}]$ without a reply, times the probe interval | 8 of 8 | 157.5 | 107.4 … 207.6 | 120.0 … 280.0 | 8 of 8 |
|  | UE2 time without echo replies in $[o, o+5\,\mathrm{s}]$ (stretches above five probe intervals) | 8 of 8 | 420.7 | 334.5 … 507.0 | 213.9 … 524.8 | 8 of 8 |
|  | UE2 first echo reply after $o$ | 8 of 8 | -3.9 | -24.4 … 16.6 | -46.6 … 29.9 | 4 of 8 |
|  | UE2 longest gap between echo replies that begins after $o$ | 8 of 8 | 144.3 | 40.2 … 248.5 | -98.2 … 338.2 | 7 of 8 |
|  | UE2 synchronizations after $o$ | 8 of 8 | 1 | 1.0 … 1.0 | 1 … 1 | 8 of 8 |
|  | UE2 target delay | 8 of 8 | 11.9 | -33.3 … 57.0 | -56.6 … 79.2 | 4 of 8 |
|  | Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED) | 8 of 8 | 356.0 | 334.2 … 377.9 | 304.4 … 382.2 | 8 of 8 |
|  | Complete verified at the CU-CP ($t_{cp}$) | 8 of 8 | 356.0 | 334.2 … 377.9 | 304.4 … 382.2 | 8 of 8 |
|  | UE1 target delay | 8 of 8 | 13.7 | -30.8 … 58.2 | -63.9 … 81.0 | 4 of 8 |

$I_{UL}$ of the refresh's intra-cell synchronization (ED, WD, MR): median 174.0 ms (IQR 144.0–181.1, n = 24). $I_{UL}$ of UE2's handover to cell C, median (IQR): ED 149.2 (126.1–174.1); WD 173.9 (135.3–183.0); MR 164.8 (130.7–173.3); WC 144.5 (131.7–171.1) ms.

Query workload on UE1 per run, median (range): sent ED 130.0 (87–173), accepted 98.0 (87–112), completed 97.5 (87–112); WD 130.0 (87–173), accepted 97.5 (87–112), completed 97.0 (87–111); MR 130.0 (87–173), accepted 97.5 (87–113), completed 97.5 (87–113); WC 130.0 (87–173), accepted 98.0 (87–114), completed 98.0 (87–113).

## 5. Automatic checks

| Check | Runs passed / checked |
|---|---|
| the run's record names the scenario and label of its plan line | 377 / 377 |
| the five settlement options are on (`OAI_EBAR_E1_SINGLE`, `OAI_EBAR_R_RELEASE_STATE`, `OAI_EBAR_R_RS_AGE_FLOOR`, `OAI_EBAR_R_SC_INSTANCE`, `OAI_EBAR_R_T7_FIX`) | 377 / 377 |
| no key confirmed after the deadline | 377 / 377 |
| at most one authorization and one command for the refresh | 377 / 377 |
| at most one key change at the UE after o, and it is the vertical one | 377 / 377 |
| a confirmed key has the generation and NCC of the accepted material | 377 / 377 |
| the CU echoed the requested mode and did not move the due time | 377 / 377 |
| no release evidence without a recorded command | 377 / 377 |
| no DU answered a release command for an unknown context | 377 / 377 |
| every settled holding names its certificate | 377 / 377 |
| no assertion or crash in the target CU and DUs | 377 / 377 |
| the account is not broken at the end | 377 / 377 |
| the movement schedule was kept within 20 ms | 377 / 377 |
| the configuration read from the logs is the scenario's (K, other UE, query grid) | 377 / 377 |
| the E1 completion rule is on | 377 / 377 |
| a confirmed key follows the attributed E1 answer | 377 / 377 |
| retirement and task isolation are on | 377 / 377 |
| the target CU-UP runs the scenario's E1 fault setting | 377 / 377 |
| the run shows the outcome its scenario is designed to produce | 377 / 377 |
| with one permit, UE1 is booked no earlier than the settlement of the refresh's holding | 10 / 10 |
