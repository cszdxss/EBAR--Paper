# Four-mode table of the main design

96 runs, 24 rounds.

*One accepted refresh executed in four ways ($K=C_{\mathrm{start}}=2$): means over the rounds of each query interval (12 at 50 ms, 12 at 25 ms). UE2 is the refreshed UE and UE1 the other UE; interruption is the sum of $I_{\mathrm{UL}}$ over UE2's synchronizations after $o$; times in ms.*

| Query interval | Mode | Key delay $q-o$ | UE2 interruption | UE2 synchronizations | Procedures | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|
| 50 | ED | 288.8 | 311 | 2 | 3 | 283.2 | 1748.1 | 302.5 |
| 50 | WD | 1966.3 | 315.5 | 2 | 3 | 1452.3 | 1746.4 | 306.3 |
| 50 | MR | 1413.2 | 302.6 | 2 | 3 | 273 | 1711.8 | 306.7 |
| 50 | WC | 1134.1 | 164.4 | 1 | 2 | 284 | 990.2 | 296.9 |
| 25 | ED | 333.4 | 328 | 2 | 3 | 266.4 | 1742.7 | 318 |
| 25 | WD | 1970.8 | 314.9 | 2 | 3 | 1451.4 | 1750.2 | 306.6 |
| 25 | MR | 1408 | 308.8 | 2 | 3 | 277.9 | 1711.4 | 312.7 |
| 25 | WC | 1129.7 | 160.3 | 1 | 2 | 279.6 | 988.1 | 299.1 |

*The three times of the refresh at the CU, means over the same rounds, ms from $o$.*

| Query interval | Mode | Complete verified at the CU-CP ($t_{cp}$) | E1 answer attributed ($t_{e1}$) | New key applied at the CU-UP |
|---|---|---|---|---|
| 50 | ED | 288.7 | 45.5 | 44.8 |
| 50 | WD | 1966.3 | 1716.6 | 1715.7 |
| 50 | MR | 1413.2 | 1194.6 | 1193.5 |
| 50 | WC | 1134 | 869.1 | 867.8 |
| 25 | ED | 333.3 | 44.3 | 43.4 |
| 25 | WD | 1970.8 | 1717.3 | 1716.4 |
| 25 | MR | 1408 | 1197.6 | 1196.7 |
| 25 | WC | 1129.6 | 868.2 | 867.3 |

*Differences within a round over all rounds: the value of the first mode minus that of the second mode in the same round (mean, 95% paired $t$ interval, range; rounds in which the difference has the sign of the mean).*

| Difference | Quantity | Rounds | Mean | 95% interval | Range | Same sign |
|---|---|---|---|---|---|---|
| WD − WC | UE2 interruption (ms) | 24 | 152.8 | 135.7 to 169.8 | 83.3 to 221.3 | 24 of 24 |
| WD − WC | UE2 synchronizations | 24 | 1 | 1 to 1 | 1 to 1 | 24 of 24 |
| WD − WC | procedures | 24 | 1 | 1 to 1 | 1 to 1 | 24 of 24 |
| WD − WC | UE2 context bytes | 24 | 759.2 | 753.5 to 764.8 | 735 to 785 | 24 of 24 |
| WD − WC | UE2 target delay (ms) | 24 | 1170 | 1147.6 to 1192.4 | 1071.2 to 1280.7 | 24 of 24 |
| WD − WC | key delay (ms) | 24 | 836.7 | 809.7 to 863.7 | 673.8 to 935 | 24 of 24 |
| WD − WC | UE1 target delay (ms) | 24 | 8.4 | -8.2 to 25.1 | -54.6 to 86.2 | 14 of 24 |
| WC − ED | key delay (ms) | 24 | 820.8 | 795.2 to 846.4 | 754.6 to 981.5 | 24 of 24 |
| ED − WC | UE2 interruption (ms) | 24 | 157.1 | 141.7 to 172.6 | 83.3 to 229.7 | 24 of 24 |
| ED − WC | UE2 context bytes | 24 | 756.2 | 752.6 to 759.9 | 735 to 760 | 24 of 24 |
| ED − WC | UE1 target delay (ms) | 24 | 12.3 | -5.2 to 29.7 | -63 to 94.4 | 14 of 24 |
| MR − WC | UE2 interruption (ms) | 24 | 143.3 | 129.1 to 157.5 | 79.8 to 206.2 | 24 of 24 |
| MR − WC | key delay (ms) | 24 | 278.8 | 242.5 to 315.1 | 101.6 to 458.7 | 24 of 24 |
| MR − WC | UE2 context bytes | 24 | 722.5 | 717.3 to 727.7 | 700 to 750 | 24 of 24 |
| MR − WC | UE1 target delay (ms) | 24 | 11.7 | -3.7 to 27.2 | -38.2 to 80.4 | 12 of 24 |

*Key-delay differences per query interval: the mean of the first mode minus that of the second mode over the rounds of the interval (ms).*

| Difference | 50 ms (12 rounds) | 25 ms (12 rounds) |
|---|---|---|
| WC − ED | 845.3 | 796.3 |
| MR − WC | 279.1 | 278.3 |
| WD − WC | 832.2 | 841.1 |

Query workload of UE1 over the 96 runs: 12480 queries sent, 9614 accepted, 9601 completed (per run and mode: `SUMMARY.md`, section 1).

## Runs behind the table

Every mean is over the runs of its mode in the rounds of its query interval; every difference is taken within a round. `TABLE_TRACE.csv` gives the value of every run for every cell; `figures/round_differences.json` the differences per round.

| Round | Query interval/phase | $K$ | ED | WD | MR | WC |
|---|---|---|---|---|---|---|
| q01 | 50/0 | 2 | `ED_Q_q01_20261125T000629Z` | `WD_Q_q01_20261125T000746Z` | `MR_Q_q01_20261125T001022Z` | `WC_Q_q01_20261125T000904Z` |
| q02 | 25/0 | 2 | `ED_Q_q02_20261125T002307Z` | `WD_Q_q02r_20261125T021806Z` | `MR_Q_q02_20261125T002149Z` | `WC_Q_q02_20261125T002425Z` |
| q03 | 50/25 | 2 | `ED_Q_q03_20261125T003442Z` | `WD_Q_q03_20261125T003716Z` | `MR_Q_q03_20261125T003559Z` | `WC_Q_q03_20261125T003325Z` |
| q04 | 25/12 | 2 | `ED_Q_q04_20261125T005016Z` | `WD_Q_q04_20261125T004859Z` | `MR_Q_q04_20261125T004622Z` | `WC_Q_q04_20261125T004742Z` |
| q05 | 25/0 | 2 | `ED_Q_q05_20261125T010430Z` | `WD_Q_q05_20261125T010547Z` | `MR_Q_q05_20261125T010821Z` | `WC_Q_q05_20261125T010704Z` |
| q06 | 50/25 | 2 | `ED_Q_q06_20261125T011957Z` | `WD_Q_q06_20261125T011723Z` | `MR_Q_q06_20261125T011840Z` | `WC_Q_q06_20261125T012114Z` |
| q07 | 25/12 | 2 | `ED_Q_q07_20261125T013948Z` | `WD_Q_q07_20261125T014221Z` | `MR_Q_q07_20261125T014105Z` | `WC_Q_q07_20261125T013832Z` |
| q08 | 50/0 | 2 | `ED_Q_q08_20261125T015505Z` | `WD_Q_q08_20261125T015349Z` | `MR_Q_q08_20261125T015116Z` | `WC_Q_q08_20261125T015233Z` |
| q09 | 50/25 | 2 | `ED_Q_q09_20261125T021134Z` | `WD_Q_q09_20261125T021253Z` | `MR_Q_q09_20261125T021529Z` | `WC_Q_q09_20261125T021411Z` |
| q10 | 25/12 | 2 | `ED_Q_q10_20261125T023718Z` | `WD_Q_q10_20261125T023442Z` | `MR_Q_q10_20261125T023600Z` | `WC_Q_q10_20261125T023836Z` |
| q11 | 50/0 | 2 | `ED_Q_q11_20261125T024903Z` | `WD_Q_q11_20261125T025138Z` | `MR_Q_q11_20261125T025021Z` | `WC_Q_q11_20261125T024746Z` |
| q12 | 25/0 | 2 | `ED_Q_q12_20261125T030438Z` | `WD_Q_q12_20261125T030321Z` | `MR_Q_q12_20261125T030046Z` | `WC_Q_q12_20261125T030203Z` |
| q13 | 25/12 | 2 | `ED_Q_q13_20261125T032700Z` | `WD_Q_q13_20261125T032823Z` | `MR_Q_q13_20261125T033101Z` | `WC_Q_q13_20261125T032944Z` |
| q14 | 50/0 | 2 | `ED_Q_q14_20261125T034244Z` | `WD_Q_q14_20261125T034007Z` | `MR_Q_q14_20261125T034124Z` | `WC_Q_q14_20261125T034401Z` |
| q15 | 25/0 | 2 | `ED_Q_q15_20261125T035415Z` | `WD_Q_q15_20261125T035648Z` | `MR_Q_q15_20261125T035532Z` | `WC_Q_q15_20261125T035258Z` |
| q16 | 50/25 | 2 | `ED_Q_q16_20261125T041616Z` | `WD_Q_q16_20261125T040819Z` | `MR_Q_q16_20261125T040546Z` | `WC_Q_q16_20261125T040703Z` |
| q17 | 50/0 | 2 | `ED_Q_q17_20261125T043255Z` | `WD_Q_q17_20261125T043412Z` | `MR_Q_q17_20261125T043646Z` | `WC_Q_q17_20261125T043529Z` |
| q18 | 25/0 | 2 | `ED_Q_q18_20261125T044820Z` | `WD_Q_q18_20261125T044547Z` | `MR_Q_q18_20261125T044703Z` | `WC_Q_q18_20261125T044937Z` |
| q19 | 50/25 | 2 | `ED_Q_q19_20261125T050811Z` | `WD_Q_q19_20261125T051046Z` | `MR_Q_q19_20261125T050928Z` | `WC_Q_q19_20261125T050654Z` |
| q20 | 25/12 | 2 | `ED_Q_q20_20261125T052345Z` | `WD_Q_q20_20261125T052228Z` | `MR_Q_q20_20261125T051954Z` | `WC_Q_q20_20261125T052111Z` |
| q21 | 25/0 | 2 | `ED_Q_q21_20261125T053757Z` | `WD_Q_q21_20261125T053914Z` | `MR_Q_q21_20261125T054149Z` | `WC_Q_q21_20261125T054032Z` |
| q22 | 50/25 | 2 | `ED_Q_q22_20261125T055323Z` | `WD_Q_q22_20261125T055049Z` | `MR_Q_q22_20261125T055206Z` | `WC_Q_q22_20261125T055440Z` |
| q23 | 25/12 | 2 | `ED_Q_q23_20261125T061134Z` | `WD_Q_q23_20261125T061411Z` | `MR_Q_q23_20261125T061252Z` | `WC_Q_q23_20261125T061016Z` |
| q24 | 50/0 | 2 | `ED_Q_q24_20261125T062728Z` | `WD_Q_q24_20261125T062609Z` | `MR_Q_q24_20261125T062328Z` | `WC_Q_q24_20261125T062446Z` |
