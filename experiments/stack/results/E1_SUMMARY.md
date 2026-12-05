# E1 side of the campaign

Runs: 377. Times in ms from $o$; d is the run's deadline (o + 3.1 s). Key generations are told apart by key tags.

Where PDUs are counted, **"at the CU-UP's PDCP"** means downlink PDUs that the target CU-UP's PDCP entity of UE2 sent (uplink: accepted) under the earlier key, and **"received by the UE"** means downlink PDUs that UE2's PDCP received while its own entity still used the earlier key. The diagnostics print at most 4000 PDU lines per second and entity and left no line out in these runs. "Stop" is the CU-UP's processing of the E1 release of UE2, with its own time. Every run is in `e1_summary.jsonl` with the file and line of each value.

## 1. No earlier-key user data at the CU-UP after the boundary (completion, or d), unless the CU-UP stopped first

Holds in 355 of 377 runs; does not hold in 2; in 20 no key change was requested on E1.

| Run | Ended by | Boundary | CU-UP key at d | Old-key DL at the CU-UP's PDCP after the boundary, before stop | Old-key UL accepted at the CU-UP's PDCP after the boundary, before stop | Old-key DL received by the UE after the boundary | Stop at the CU-UP (source) | Confirmation on E1 evidence |
|---|---|---|---|---|---|---|---|---|
| `E1F_T3_b01_20261125T090834Z` | failed (E1: refresh_ended) | deadline 3100.0 | old | 1, latest 3101.5 (d+1.5) `ebarxn-target-cuup.log.gz:666` | 0 | 0 | 3103.0 (d+3.0, handler_returned) | – |
| `E1F_T3_b03_20261125T091342Z` | failed (E1: refresh_ended) | deadline 3100.0 | old | 1, latest 3101.5 (d+1.5) `ebarxn-target-cuup.log.gz:662` | 0 | 0 | 3106.1 (d+6.1, handler_returned) | – |

## 2. The latest earlier-key PDU after d

| E1 timer $T_{E1}$ (ms) | Runs with a key-changing E1 request | … with an old-key DL PDU at the CU-UP's PDCP after d, before stop |
|---|---|---|
| 500 | 344 | 0 |
| 1200 | 8 | 0 |
| 2000 | 5 | 2 |

Runs in which the CU-UP held the earlier key after d or an earlier-key PDU was logged after d:

| Run | Old-key DL at the CU-UP's PDCP after d, before stop | after d, after stop | Old-key UL accepted at the CU-UP's PDCP after d | Old-key DL received by the UE after d | CU-UP held the old key after d (inferred) | Probe requests sent in that time (inferred) |
|---|---|---|---|---|---|---|
| `E1F_T2A_b01_20261125T090951Z` | 0 | 0 | 0 | 0 | 4.0 | 0 |
| `E1F_T2A_b02_20261125T091225Z` | 0 | 0 | 0 | 0 | 4.2 | 0 |
| `E1F_T3_b01_20261125T090834Z` | 1, latest 3101.5 (d+1.5) `ebarxn-target-cuup.log.gz:666` | 0 | 0 | 0 | 3.0 | 0 |
| `E1F_T3_b02_20261125T091108Z` | 0 | 0 | 0 | 0 | 5.1 | 0 |
| `E1F_T3_b03_20261125T091342Z` | 1, latest 3101.5 (d+1.5) `ebarxn-target-cuup.log.gz:662` | 0 | 0 | 0 | 6.1 | 0 |
| `HELD_l01_20261125T020916Z` | 0 | – | 0 | 23, latest 7648.2 (d+4548.2) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_l02_20261125T043037Z` | 0 | – | 0 | 23, latest 7669.9 (d+4569.9) `ebarxn-ue2.log.gz:499` | until the end of the log | 23 |
| `HELD_l03_20261125T064655Z` | 0 | – | 0 | 23, latest 7591.0 (d+4491.0) `ebarxn-ue2.log.gz:491` | until the end of the log | 23 |
| `HELD_l04_20261125T064917Z` | 0 | – | 0 | 23, latest 7663.8 (d+4563.8) `ebarxn-ue2.log.gz:495` | until the end of the log | 23 |
| `HELD_l05_20261125T065134Z` | 0 | – | 0 | 23, latest 7643.1 (d+4543.1) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_l06_20261125T065350Z` | 0 | – | 0 | 23, latest 7679.3 (d+4579.3) `ebarxn-ue2.log.gz:494` | until the end of the log | 23 |
| `HELD_l07_20261125T065607Z` | 0 | – | 0 | 23, latest 7633.0 (d+4533.0) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_l08_20261125T065824Z` | 0 | – | 0 | 23, latest 7628.2 (d+4528.2) `ebarxn-ue2.log.gz:491` | until the end of the log | 23 |
| `HELD_l09_20261125T070041Z` | 0 | – | 0 | 23, latest 7605.5 (d+4505.5) `ebarxn-ue2.log.gz:497` | until the end of the log | 23 |
| `HELD_l10_20261125T070258Z` | 0 | – | 0 | 23, latest 7629.9 (d+4529.9) `ebarxn-ue2.log.gz:497` | until the end of the log | 23 |
| `HELD_s01_20261125T002817Z` | 0 | – | 0 | 23, latest 7633.1 (d+4533.1) `ebarxn-ue2.log.gz:494` | until the end of the log | 23 |
| `HELD_s02_20261125T004505Z` | 0 | – | 0 | 23, latest 7597.4 (d+4497.4) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s03_20261125T014843Z` | 0 | – | 0 | 23, latest 7650.6 (d+4550.6) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s04_20261125T022810Z` | 0 | – | 0 | 23, latest 7660.1 (d+4560.1) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s05_20261125T024511Z` | 0 | – | 0 | 23, latest 7676.0 (d+4576.0) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s06_20261125T034908Z` | 0 | – | 0 | 23, latest 7611.1 (d+4511.1) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s07_20261125T041733Z` | 0 | – | 0 | 23, latest 7617.4 (d+4517.4) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s08_20261125T044156Z` | 0 | – | 0 | 23, latest 7622.1 (d+4522.1) `ebarxn-ue2.log.gz:497` | until the end of the log | 23 |
| `HELD_s09_20261125T054540Z` | 0 | – | 0 | 23, latest 7650.9 (d+4550.9) `ebarxn-ue2.log.gz:493` | until the end of the log | 23 |
| `HELD_s10_20261125T060859Z` | 0 | – | 0 | 23, latest 7648.2 (d+4548.2) `ebarxn-ue2.log.gz:495` | until the end of the log | 23 |

B (latest old-key DL PDU at the CU-UP's PDCP after d and before stop, over all runs) = d + 1.5 ms, run `E1F_T3_b03_20261125T091342Z`, `ebarxn-target-cuup.log.gz:662`. Runs with such a PDU: `E1F_T3_b01_20261125T090834Z`, `E1F_T3_b03_20261125T091342Z`.

## 3. How the earlier-key traffic ended

| Last old-key DL at the CU-UP's PDCP after the E1 request | Runs | x (ms) |
|---|---|---|
| no old-key DL PDU after the E1 request | 309 | – |
| old-key DL ended before d (last at d − x) | 46 | 0.5–2239.7 |
| old-key DL continued after d until the CU-UP processed the release (at d + x) | 2 | 3.0–6.1 |

In the 43 E1 fault runs that failed on E1 before d, the CU-UP processed the release 0.2–2.2 ms after the CU-CP had sent it and 186.2–2236.0 ms before d (per scenario: `E1_GROUPS.md`).

Healthy refresh retired (failed although UE2's Complete was verified and the CU-UP had applied the new key before the failure): 32 run(s): `DROPCONF_FB_s01_20261125T003208Z`, `DROPCONF_FB_s02_20261125T005407Z`, `DROPCONF_FB_s03_20261125T011603Z`, `DROPCONF_FB_s04_20261125T023207Z`, `DROPCONF_FB_s05_20261125T025412Z`, `DROPCONF_FB_s06_20261125T031111Z`, `DROPCONF_FB_s07_20261125T042126Z`, `DROPCONF_FB_s08_20261125T045054Z`, `DROPCONF_FB_s09_20261125T054932Z`, `DROPCONF_FB_s10_20261125T061803Z`, `DROPCONF_WC_s01_20261125T003051Z`, `DROPCONF_WC_s02_20261125T005250Z`, `DROPCONF_WC_s03_20261125T011447Z`, `DROPCONF_WC_s04_20261125T023050Z`, `DROPCONF_WC_s05_20261125T025255Z`, `DROPCONF_WC_s06_20261125T035142Z`, `DROPCONF_WC_s07_20261125T042008Z`, `DROPCONF_WC_s08_20261125T044430Z`, `DROPCONF_WC_s09_20261125T054815Z`, `DROPCONF_WC_s10_20261125T061645Z`, `E1F_T2B_f01_20261125T075407Z`, `E1F_T2B_f02_20261125T082101Z`, `E1F_T2B_t01_20261125T085310Z`, `E1F_T2B_t02_20261125T090052Z`, `E1F_T4_f01_20261125T081156Z`, `E1F_T4_f02_20261125T081549Z`, `E1F_T4_t01_20261125T085935Z`, `E1F_T4_t02_20261125T090716Z`, `E1F_WC_T2B_f01_20261125T075524Z`, `E1F_WC_T2B_f02_20261125T081943Z`, `E1F_WC_T4_f01_20261125T081313Z`, `E1F_WC_T4_f02_20261125T081431Z`.
Evidence attributed across UE lifecycles: 0 run(s).
