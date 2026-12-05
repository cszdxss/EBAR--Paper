# E1 fault runs

Times in ms from $o$; $d = o + 3100$ ms. E1 failure is measured from the issue of the request (`PROC_SENT`). "Old-key DL after d" counts downlink PDUs that the CU-UP's PDCP sent under the earlier key after d and before the CU-UP processed the E1 release of UE2.

## One row per scenario and options

| Group | Scenario | Options | Runs | Outcome | E1 failure after the request | Record failed − $d$ | CU-UP had applied the new key | CU-UP key at $d$ | Healthy refresh retired | Old-key DL after $d$ (runs with any / PDUs) |
|---|---|---|---|---|---|---|---|---|---|---|
| f | `E1F_T0` | – | 2 | confirmed at 1995.0, 1998.5 | – | – | 2 of 2 | new | 0 | 0 / 0 |
| f | `E1F_WC_T0` | – | 2 | confirmed at 1092.3, 1151.2 | – | – | 2 of 2 | new | 0 | 0 / 0 |
| f | `E1F_T1` | – | 2 | failed, failure answer | 4.9–5.4 | 0.5–4.0 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_WC_T1` | – | 2 | failed, failure answer | 4.7–5.6 | 4.3–5.1 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_T2A` | – | 2 | failed, timer | 502.1–503.2 | 1.9–2.1 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_WC_T2A` | – | 2 | failed, timer | 502.3–504.4 | 2.4–5.0 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_T2B` | – | 2 | failed, timer | 503.0–503.1 | 2.1–3.4 | 2 of 2 | released | 2 | 0 / 0 |
| f | `E1F_WC_T2B` | – | 2 | failed, timer | 500.7–501.3 | 0.4–2.4 | 2 of 2 | released | 2 | 0 / 0 |
| f | `E1F_T3` | – | 2 | failed, timer | 502.4–504.5 | 0.6–4.6 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_WC_T3` | – | 2 | failed, timer | 500.1–502.5 | 1.2–3.8 | 0 of 2 | released | 0 | 0 / 0 |
| f | `E1F_T4` | – | 2 | failed, timer | 502.2–503.0 | 0.1–0.9 | 2 of 2 | released | 2 | 0 / 0 |
| f | `E1F_WC_T4` | – | 2 | failed, timer | 504.2–504.4 | 1.2–4.4 | 2 of 2 | released | 2 | 0 / 0 |
| d | `E1F_T0` | probe 2 ms | 3 | confirmed at 1954.9–1991.2 | – | – | 3 of 3 | new | 0 | 0 / 0 |
| d | `E1F_T1` | probe 2 ms | 3 | failed, failure answer | 4.7–6.9 | 1.7–2.6 | 0 of 3 | released | 0 | 0 / 0 |
| d | `E1F_WC_T1` | probe 2 ms | 3 | failed, failure answer | 5.3–5.9 | 1.1–4.4 | 0 of 3 | released | 0 | 0 / 0 |
| d | `E1F_T2A` | probe 2 ms | 3 | failed, timer | 501.9–503.4 | 1.8–6.0 | 0 of 3 | released | 0 | 0 / 0 |
| d | `E1F_T3` | probe 2 ms | 3 | failed, timer | 502.0–504.3 | 0.7–2.7 | 0 of 3 | released | 0 | 0 / 0 |
| d | `E1F_WC_T3` | probe 2 ms | 3 | failed, timer | 500.1–502.3 | 0.9–3.9 | 0 of 3 | released | 0 | 0 / 0 |
| t | `E1F_T2A` | delay 800 ms | 2 | failed, timer | 500.2–502.7 | 0.9–1.5 | 0 of 2 | released | 0 | 0 / 0 |
| t | `E1F_T2B` | delay 800 ms | 2 | failed, timer | 502.9–503.4 | 2.1–2.2 | 2 of 2 | released | 2 | 0 / 0 |
| t | `E1F_T2A` | delay 800 ms, timer 1200 ms | 2 | confirmed at 2520.6, 2515.8 | – | – | 2 of 2 | new | 0 | 0 / 0 |
| t | `E1F_T2B` | delay 800 ms, timer 1200 ms | 2 | confirmed at 2516.2, 2518.0 | – | – | 2 of 2 | new | 0 | 0 / 0 |
| t | `E1F_T3` | timer 1200 ms | 2 | failed, timer | 1201.9–1202.2 | 1.1–2.8 | 0 of 2 | released | 0 | 0 / 0 |
| t | `E1F_T4` | timer 1200 ms | 2 | failed, timer | 1200.9–1201.3 | 0.3–1.6 | 2 of 2 | released | 2 | 0 / 0 |
| b | `E1F_T2A` | timer 2000 ms, probe 2 ms | 2 | failed at d | 1391.3–1392.8 | 3.5–3.7 | 0 of 2 | old | 0 | 0 / 0 |
| b | `E1F_T3` | timer 2000 ms, probe 2 ms | 3 | failed at d | 1392.1–1392.6 | 2.7–4.9 | 0 of 3 | old | 0 | 2 / 2 |

## f: each fault, default timer 500 ms

| Run | Options | E1 request sent | Ended by | E1 failure (reason), ms after the request | Key confirmed | Record failed | CU-UP applied the new key | CU-UP key at d | Old-key DL after d |
|---|---|---|---|---|---|---|---|---|---|
| `E1F_T0 f01` | – | 1709.5 | confirmed | – | 1995.0 | – | 1716.1 | new | 0 |
| `E1F_T0 f02` | – | 1710.6 | confirmed | – | 1998.5 | – | 1715.3 | new | 0 |
| `E1F_T1 f01` | – | 1715.1 | failed (E1: failure_answer) | 5.4 (failure_answer) | – | 3104.0 (d+4.0) | no (as designed) | released | 0 |
| `E1F_T1 f02` | – | 1717.3 | failed (E1: failure_answer) | 4.9 (failure_answer) | – | 3100.5 (d+0.5) | no (as designed) | released | 0 |
| `E1F_T2A f01` | – | 1713.0 | failed (E1: timeout) | 502.1 (timeout) | – | 3101.9 (d+1.9) | – | released | 0 |
| `E1F_T2A f02` | – | 1710.5 | failed (E1: timeout) | 503.2 (timeout) | – | 3102.1 (d+2.1) | – | released | 0 |
| `E1F_T2B f01` | – | 1711.7 | failed (E1: timeout) | 503.0 (timeout) | – | 3103.4 (d+3.4) | 1716.0 | released | 0 |
| `E1F_T2B f02` | – | 1710.7 | failed (E1: timeout) | 503.1 (timeout) | – | 3102.1 (d+2.1) | 1715.5 | released | 0 |
| `E1F_T3 f01` | – | 1715.3 | failed (E1: timeout) | 502.4 (timeout) | – | 3104.6 (d+4.6) | – | released | 0 |
| `E1F_T3 f02` | – | 1708.0 | failed (E1: timeout) | 504.5 (timeout) | – | 3100.6 (d+0.6) | – | released | 0 |
| `E1F_T4 f01` | – | 1713.5 | failed (E1: timeout) | 503.0 (timeout) | – | 3100.1 (d+0.1) | 1717.5 | released | 0 |
| `E1F_T4 f02` | – | 1710.8 | failed (E1: timeout) | 502.2 (timeout) | – | 3100.9 (d+0.9) | 1714.0 | released | 0 |
| `E1F_WC_T0 f01` | – | 861.8 | confirmed | – | 1092.3 | – | 868.1 | new | 0 |
| `E1F_WC_T0 f02` | – | 862.6 | confirmed | – | 1151.2 | – | 867.1 | new | 0 |
| `E1F_WC_T1 f01` | – | 861.0 | failed (E1: failure_answer) | 4.7 (failure_answer) | – | 3104.3 (d+4.3) | no (as designed) | released | 0 |
| `E1F_WC_T1 f02` | – | 864.0 | failed (E1: failure_answer) | 5.6 (failure_answer) | – | 3105.1 (d+5.1) | no (as designed) | released | 0 |
| `E1F_WC_T2A f01` | – | 861.7 | failed (E1: timeout) | 502.3 (timeout) | – | 3102.4 (d+2.4) | – | released | 0 |
| `E1F_WC_T2A f02` | – | 863.5 | failed (E1: timeout) | 504.4 (timeout) | – | 3105.0 (d+5.0) | – | released | 0 |
| `E1F_WC_T2B f01` | – | 861.2 | failed (E1: timeout) | 500.7 (timeout) | – | 3100.4 (d+0.4) | 864.0 | released | 0 |
| `E1F_WC_T2B f02` | – | 863.0 | failed (E1: timeout) | 501.3 (timeout) | – | 3102.4 (d+2.4) | 866.5 | released | 0 |
| `E1F_WC_T3 f01` | – | 860.6 | failed (E1: timeout) | 502.5 (timeout) | – | 3101.2 (d+1.2) | – | released | 0 |
| `E1F_WC_T3 f02` | – | 860.5 | failed (E1: timeout) | 500.1 (timeout) | – | 3103.8 (d+3.8) | – | released | 0 |
| `E1F_WC_T4 f01` | – | 862.1 | failed (E1: timeout) | 504.2 (timeout) | – | 3104.4 (d+4.4) | 866.2 | released | 0 |
| `E1F_WC_T4 f02` | – | 863.3 | failed (E1: timeout) | 504.4 (timeout) | – | 3101.2 (d+1.2) | 866.8 | released | 0 |

## d: default timer, echo probe every 2 ms

| Run | Options | E1 request sent | Ended by | E1 failure (reason), ms after the request | Key confirmed | Record failed | CU-UP applied the new key | CU-UP key at d | Old-key DL after d |
|---|---|---|---|---|---|---|---|---|---|
| `E1F_T0 d01` | probe 2 ms | 1713.2 | confirmed | – | 1961.7 | – | 1718.6 | new | 0 |
| `E1F_T0 d02` | probe 2 ms | 1711.1 | confirmed | – | 1991.2 | – | 1714.6 | new | 0 |
| `E1F_T0 d03` | probe 2 ms | 1713.3 | confirmed | – | 1954.9 | – | 1718.1 | new | 0 |
| `E1F_T1 d01` | probe 2 ms | 1712.0 | failed (E1: failure_answer) | 4.7 (failure_answer) | – | 3102.6 (d+2.6) | no (as designed) | released | 0 |
| `E1F_T1 d02` | probe 2 ms | 1711.6 | failed (E1: failure_answer) | 5.2 (failure_answer) | – | 3102.3 (d+2.3) | no (as designed) | released | 0 |
| `E1F_T1 d03` | probe 2 ms | 1711.8 | failed (E1: failure_answer) | 6.9 (failure_answer) | – | 3101.7 (d+1.7) | no (as designed) | released | 0 |
| `E1F_T2A d01` | probe 2 ms | 1716.3 | failed (E1: timeout) | 503.4 (timeout) | – | 3102.7 (d+2.7) | – | released | 0 |
| `E1F_T2A d02` | probe 2 ms | 1714.3 | failed (E1: timeout) | 501.9 (timeout) | – | 3106.0 (d+6.0) | – | released | 0 |
| `E1F_T2A d03` | probe 2 ms | 1712.1 | failed (E1: timeout) | 502.2 (timeout) | – | 3101.8 (d+1.8) | – | released | 0 |
| `E1F_T3 d01` | probe 2 ms | 1713.0 | failed (E1: timeout) | 504.3 (timeout) | – | 3100.7 (d+0.7) | – | released | 0 |
| `E1F_T3 d02` | probe 2 ms | 1710.7 | failed (E1: timeout) | 503.3 (timeout) | – | 3102.7 (d+2.7) | – | released | 0 |
| `E1F_T3 d03` | probe 2 ms | 1712.8 | failed (E1: timeout) | 502.0 (timeout) | – | 3101.8 (d+1.8) | – | released | 0 |
| `E1F_WC_T1 d01` | probe 2 ms | 859.1 | failed (E1: failure_answer) | 5.9 (failure_answer) | – | 3101.1 (d+1.1) | no (as designed) | released | 0 |
| `E1F_WC_T1 d02` | probe 2 ms | 860.7 | failed (E1: failure_answer) | 5.5 (failure_answer) | – | 3102.1 (d+2.1) | no (as designed) | released | 0 |
| `E1F_WC_T1 d03` | probe 2 ms | 862.7 | failed (E1: failure_answer) | 5.3 (failure_answer) | – | 3104.4 (d+4.4) | no (as designed) | released | 0 |
| `E1F_WC_T3 d01` | probe 2 ms | 861.7 | failed (E1: timeout) | 500.8 (timeout) | – | 3100.9 (d+0.9) | – | released | 0 |
| `E1F_WC_T3 d02` | probe 2 ms | 861.4 | failed (E1: timeout) | 502.3 (timeout) | – | 3102.0 (d+2.0) | – | released | 0 |
| `E1F_WC_T3 d03` | probe 2 ms | 861.6 | failed (E1: timeout) | 500.1 (timeout) | – | 3103.9 (d+3.9) | – | released | 0 |

## t: timer comparison (delay 800 ms; timer 500 or 1200 ms)

| Run | Options | E1 request sent | Ended by | E1 failure (reason), ms after the request | Key confirmed | Record failed | CU-UP applied the new key | CU-UP key at d | Old-key DL after d |
|---|---|---|---|---|---|---|---|---|---|
| `E1F_T2A t01` | delay 800 ms | 1709.7 | failed (E1: timeout) | 502.7 (timeout) | – | 3100.9 (d+0.9) | – | released | 0 |
| `E1F_T2A t02` | delay 800 ms | 1712.9 | failed (E1: timeout) | 500.2 (timeout) | – | 3101.5 (d+1.5) | – | released | 0 |
| `E1F_T2A t01` | delay 800 ms, timer 1200 ms | 1713.0 | confirmed | – | 2520.6 | – | 2519.9 | new | 0 |
| `E1F_T2A t02` | delay 800 ms, timer 1200 ms | 1708.1 | confirmed | – | 2515.8 | – | 2515.1 | new | 0 |
| `E1F_T2B t01` | delay 800 ms | 1710.3 | failed (E1: timeout) | 503.4 (timeout) | – | 3102.1 (d+2.1) | 1713.5 | released | 0 |
| `E1F_T2B t02` | delay 800 ms | 1710.5 | failed (E1: timeout) | 502.9 (timeout) | – | 3102.2 (d+2.2) | 1714.2 | released | 0 |
| `E1F_T2B t01` | delay 800 ms, timer 1200 ms | 1710.0 | confirmed | – | 2516.2 | – | 1713.6 | new | 0 |
| `E1F_T2B t02` | delay 800 ms, timer 1200 ms | 1712.8 | confirmed | – | 2518.0 | – | 1716.3 | new | 0 |
| `E1F_T3 t01` | timer 1200 ms | 1713.3 | failed (E1: timeout) | 1201.9 (timeout) | – | 3102.8 (d+2.8) | – | released | 0 |
| `E1F_T3 t02` | timer 1200 ms | 1710.3 | failed (E1: timeout) | 1202.2 (timeout) | – | 3101.1 (d+1.1) | – | released | 0 |
| `E1F_T4 t01` | timer 1200 ms | 1711.0 | failed (E1: timeout) | 1200.9 (timeout) | – | 3100.3 (d+0.3) | 1714.6 | released | 0 |
| `E1F_T4 t02` | timer 1200 ms | 1712.1 | failed (E1: timeout) | 1201.3 (timeout) | – | 3101.6 (d+1.6) | 1715.6 | released | 0 |

## b: timer 2000 ms (ends after d), echo probe every 2 ms

| Run | Options | E1 request sent | Ended by | E1 failure (reason), ms after the request | Key confirmed | Record failed | CU-UP applied the new key | CU-UP key at d | Old-key DL after d |
|---|---|---|---|---|---|---|---|---|---|
| `E1F_T2A b01` | timer 2000 ms, probe 2 ms | 1714.2 | failed (E1: refresh_ended) | 1391.3 (refresh_ended) | – | 3103.5 (d+3.5) | – | old | 0 |
| `E1F_T2A b02` | timer 2000 ms, probe 2 ms | 1712.1 | failed (E1: refresh_ended) | 1392.8 (refresh_ended) | – | 3103.7 (d+3.7) | – | old | 0 |
| `E1F_T3 b01` | timer 2000 ms, probe 2 ms | 1712.6 | failed (E1: refresh_ended) | 1392.6 (refresh_ended) | – | 3102.7 (d+2.7) | – | old | 1, latest d+1.5 |
| `E1F_T3 b02` | timer 2000 ms, probe 2 ms | 1714.4 | failed (E1: refresh_ended) | 1392.3 (refresh_ended) | – | 3104.8 (d+4.8) | – | old | 0 |
| `E1F_T3 b03` | timer 2000 ms, probe 2 ms | 1714.2 | failed (E1: refresh_ended) | 1392.1 (refresh_ended) | – | 3104.9 (d+4.9) | – | old | 1, latest d+1.5 |

