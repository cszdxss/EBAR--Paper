# Stack facts

377 runs. Per scenario: COMPLETING 10, DROPCONF_FB 10, DROPCONF_WC 10, E1F_T0 5, E1F_T1 5, E1F_T2A 11, E1F_T2B 6, E1F_T3 10, E1F_T4 4, E1F_WC_T0 2, E1F_WC_T1 5, E1F_WC_T2A 2, E1F_WC_T2B 2, E1F_WC_T3 5, E1F_WC_T4 2, ED 6, ED_Q 36, FAILSETTLE 10, FALLBACK 10, HELD 20, HELD2 10, MR 6, MR_Q 36, NONCOMPLETE 10, R1K2 10, R1REFUSE 10, R1RETRY 10, RESERVED 10, RESERVED2 10, RESET 10, WC 6, WC_Q 36, WD 6, WD_Q 36.

Times in ms from o (the instant the CU records for sending UE2's Path Switch Request). UE2 = the refreshed UE (arrives by Xn), UE1 = the other UE. Every value is in `stack_facts.jsonl` with the file:line it came from.

## 1. Failure records per refresh

CU `EBAR_DL event=OBLIGATION_FAILED` lines after o with the refresh's `operation=`. Expected: exactly one in the scenarios whose refresh fails by design (FAILSETTLE, RESET, DROPCONF_WC, DROPCONF_FB), none in runs whose key is confirmed.

| Scenario | Class | Runs with the expected count / runs | Records per run | Records of other operations |
|---|---|---|---|---|
| COMPLETING | confirmed | 10 / 10 | 0: 10 runs | 0 |
| DROPCONF_FB | fails by design | 10 / 10 | 1: 10 runs | 0 |
| DROPCONF_WC | fails by design | 10 / 10 | 1: 10 runs | 0 |
| E1F_T0 | confirmed | 5 / 5 | 0: 5 runs | 0 |
| E1F_T1 | reserved, neither confirmed nor failing by design | no expectation | 1: 5 runs | 0 |
| E1F_T2A | confirmed | 2 / 2 | 0: 2 runs | 0 |
| E1F_T2A | reserved, neither confirmed nor failing by design | no expectation | 1: 9 runs | 0 |
| E1F_T2B | confirmed | 2 / 2 | 0: 2 runs | 0 |
| E1F_T2B | reserved, neither confirmed nor failing by design | no expectation | 1: 4 runs | 0 |
| E1F_T3 | reserved, neither confirmed nor failing by design | no expectation | 1: 10 runs | 0 |
| E1F_T4 | reserved, neither confirmed nor failing by design | no expectation | 1: 4 runs | 0 |
| E1F_WC_T0 | confirmed | 2 / 2 | 0: 2 runs | 0 |
| E1F_WC_T1 | reserved, neither confirmed nor failing by design | no expectation | 1: 5 runs | 0 |
| E1F_WC_T2A | reserved, neither confirmed nor failing by design | no expectation | 1: 2 runs | 0 |
| E1F_WC_T2B | reserved, neither confirmed nor failing by design | no expectation | 1: 2 runs | 0 |
| E1F_WC_T3 | reserved, neither confirmed nor failing by design | no expectation | 1: 5 runs | 0 |
| E1F_WC_T4 | reserved, neither confirmed nor failing by design | no expectation | 1: 2 runs | 0 |
| ED | confirmed | 6 / 6 | 0: 6 runs | 0 |
| ED_Q | confirmed | 36 / 36 | 0: 36 runs | 0 |
| FAILSETTLE | fails by design | 10 / 10 | 1: 10 runs | 0 |
| FALLBACK | confirmed | 10 / 10 | 0: 10 runs | 0 |
| HELD | refresh not reserved | no expectation | 0: 20 runs | 0 |
| HELD2 | confirmed | 10 / 10 | 0: 10 runs | 0 |
| MR | confirmed | 6 / 6 | 0: 6 runs | 0 |
| MR_Q | confirmed | 36 / 36 | 0: 36 runs | 0 |
| NONCOMPLETE | confirmed | 10 / 10 | 0: 10 runs | 0 |
| R1K2 | confirmed | 10 / 10 | 0: 10 runs | 0 |
| R1REFUSE | confirmed | 10 / 10 | 0: 10 runs | 0 |
| R1RETRY | confirmed | 10 / 10 | 0: 10 runs | 0 |
| RESERVED | confirmed | 10 / 10 | 0: 10 runs | 0 |
| RESERVED2 | confirmed | 10 / 10 | 0: 10 runs | 0 |
| RESET | fails by design | 10 / 10 | 1: 10 runs | 0 |
| WC | confirmed | 6 / 6 | 0: 6 runs | 0 |
| WC_Q | confirmed | 36 / 36 | 0: 36 runs | 0 |
| WD | confirmed | 6 / 6 | 0: 6 runs | 0 |
| WD_Q | confirmed | 36 / 36 | 0: 36 runs | 0 |

Exceptions: none.

## 2. E1 requests per handover

Each `Handover triggered for UE n/…` line of the target CU, with the CU's `EBAR_E1 event=HO_E1_REQUEST ue=n requests=… key_change=…` lines between it and the UE's next handover (at most 2 s). A UE2 handover carries the refresh when the CU logs `ORDINARY_HO_RIDE` for the refresh within 20 ms of the trigger. The incoming Xn handover is identified by the `XNAP_EVENT handover-request rx` line that precedes its trigger.

| Kind | Phase | Handovers | With one request line and requests=1 | key_change |
|---|---|---|---|---|
| UE1 handover | before o | 50 (runs: 50) | 50 of 50 | 0: 50 |
| UE1 handover | observation | 194 (runs: 194) | 194 of 194 | 0: 194 |
| UE2 handover carrying the refresh | observation | 120 (runs: 120) | 120 of 120 | 1: 120 |
| UE2 handover without the refresh | after the observation (admission probe) | 10 (runs: 10) | 10 of 10 | 0: 10 |
| UE2 handover without the refresh | observation | 126 (runs: 126) | 126 of 126 | 0: 126 |
| Xn handover into the target CU | before o | 377 (runs: 377) | 0 of 377 | no line: 377 |
| admission probe handover | after the observation (admission probe) | 183 (runs: 183) | 183 of 183 | 0: 183 |

Per scenario (handovers in the observation window, kind: count):

- COMPLETING: UE2 handover carrying the refresh: 10
- DROPCONF_FB: none
- DROPCONF_WC: UE2 handover carrying the refresh: 10
- E1F_T0: none
- E1F_T1: none
- E1F_T2A: none
- E1F_T2B: none
- E1F_T3: none
- E1F_T4: none
- E1F_WC_T0: UE2 handover carrying the refresh: 2
- E1F_WC_T1: UE2 handover carrying the refresh: 5
- E1F_WC_T2A: UE2 handover carrying the refresh: 2
- E1F_WC_T2B: UE2 handover carrying the refresh: 2
- E1F_WC_T3: UE2 handover carrying the refresh: 5
- E1F_WC_T4: UE2 handover carrying the refresh: 2
- ED: UE2 handover without the refresh: 6
- ED_Q: UE1 handover: 36; UE2 handover without the refresh: 36
- FAILSETTLE: none
- FALLBACK: none
- HELD: none
- HELD2: UE2 handover carrying the refresh: 10
- MR: UE2 handover without the refresh: 6
- MR_Q: UE1 handover: 36; UE2 handover without the refresh: 36
- NONCOMPLETE: UE2 handover carrying the refresh: 10
- R1K2: UE1 handover: 10; UE2 handover carrying the refresh: 10
- R1REFUSE: UE1 handover: 10
- R1RETRY: UE1 handover: 10; UE2 handover carrying the refresh: 10
- RESERVED: UE1 handover: 10
- RESERVED2: UE1 handover: 10
- RESET: none
- WC: UE2 handover carrying the refresh: 6
- WC_Q: UE1 handover: 36; UE2 handover carrying the refresh: 36
- WD: UE2 handover without the refresh: 6
- WD_Q: UE1 handover: 36; UE2 handover without the refresh: 36

Exceptions (intra-CU handovers without exactly one request line with requests=1 and key_change 1 for the handover carrying the refresh, 0 otherwise): none.

## 3. UE2's key derivations: Xn handover and refresh

UE2 log: `Received masterKeyUpdate (nextHopChainingCount n)` and the following `EBAR-H1-UE KEYDERIV … received_ncc=n branch=…`. Xn handover = the last update before o; refresh = the updates in (o, o+5 s]. Expected: Xn handover NCC 0, horizontal; refresh NCC 2, `vertical_after_nh_sync`.

| Scenario | Xn handover NCC 0 horizontal / runs | Runs with a key update after o | Of these, first update NCC 2 vertical_after_nh_sync | Updates after o per run |
|---|---|---|---|---|
| COMPLETING | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| DROPCONF_FB | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| DROPCONF_WC | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| E1F_T0 | 5 / 5 | 5 | 5 / 5 | 1: 5 runs |
| E1F_T1 | 5 / 5 | 5 | 5 / 5 | 1: 5 runs |
| E1F_T2A | 11 / 11 | 11 | 11 / 11 | 1: 11 runs |
| E1F_T2B | 6 / 6 | 6 | 6 / 6 | 1: 6 runs |
| E1F_T3 | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| E1F_T4 | 4 / 4 | 4 | 4 / 4 | 1: 4 runs |
| E1F_WC_T0 | 2 / 2 | 2 | 2 / 2 | 1: 2 runs |
| E1F_WC_T1 | 5 / 5 | 5 | 5 / 5 | 1: 5 runs |
| E1F_WC_T2A | 2 / 2 | 2 | 2 / 2 | 1: 2 runs |
| E1F_WC_T2B | 2 / 2 | 2 | 2 / 2 | 1: 2 runs |
| E1F_WC_T3 | 5 / 5 | 5 | 5 / 5 | 1: 5 runs |
| E1F_WC_T4 | 2 / 2 | 2 | 2 / 2 | 1: 2 runs |
| ED | 6 / 6 | 6 | 6 / 6 | 1: 6 runs |
| ED_Q | 36 / 36 | 36 | 36 / 36 | 1: 36 runs |
| FAILSETTLE | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| FALLBACK | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| HELD | 20 / 20 | 0 | 0 / 0 | 0: 20 runs |
| HELD2 | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| MR | 6 / 6 | 6 | 6 / 6 | 1: 6 runs |
| MR_Q | 36 / 36 | 36 | 36 / 36 | 1: 36 runs |
| NONCOMPLETE | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| R1K2 | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| R1REFUSE | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| R1RETRY | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| RESERVED | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| RESERVED2 | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| RESET | 10 / 10 | 10 | 10 / 10 | 1: 10 runs |
| WC | 6 / 6 | 6 | 6 / 6 | 1: 6 runs |
| WC_Q | 36 / 36 | 36 | 36 / 36 | 1: 36 runs |
| WD | 6 / 6 | 6 | 6 / 6 | 1: 6 runs |
| WD_Q | 36 / 36 | 36 | 36 / 36 | 1: 36 runs |

Exceptions: none.

## 4. Xn handover requests at the target CU

Target CU log, `XNAP_EVENT {"event":"handover-request","direction":…}`. Expected: none transmitted; the request that brings UE2 is received.

| Scenario | Runs with none transmitted / runs | Received per run |
|---|---|---|
| COMPLETING | 10 / 10 | 1: 10 runs |
| DROPCONF_FB | 10 / 10 | 1: 10 runs |
| DROPCONF_WC | 10 / 10 | 1: 10 runs |
| E1F_T0 | 5 / 5 | 1: 5 runs |
| E1F_T1 | 5 / 5 | 1: 5 runs |
| E1F_T2A | 11 / 11 | 1: 11 runs |
| E1F_T2B | 6 / 6 | 1: 6 runs |
| E1F_T3 | 10 / 10 | 1: 10 runs |
| E1F_T4 | 4 / 4 | 1: 4 runs |
| E1F_WC_T0 | 2 / 2 | 1: 2 runs |
| E1F_WC_T1 | 5 / 5 | 1: 5 runs |
| E1F_WC_T2A | 2 / 2 | 1: 2 runs |
| E1F_WC_T2B | 2 / 2 | 1: 2 runs |
| E1F_WC_T3 | 5 / 5 | 1: 5 runs |
| E1F_WC_T4 | 2 / 2 | 1: 2 runs |
| ED | 6 / 6 | 1: 6 runs |
| ED_Q | 36 / 36 | 1: 36 runs |
| FAILSETTLE | 10 / 10 | 1: 10 runs |
| FALLBACK | 10 / 10 | 1: 10 runs |
| HELD | 20 / 20 | 1: 20 runs |
| HELD2 | 10 / 10 | 1: 10 runs |
| MR | 6 / 6 | 1: 6 runs |
| MR_Q | 36 / 36 | 1: 36 runs |
| NONCOMPLETE | 10 / 10 | 1: 10 runs |
| R1K2 | 10 / 10 | 1: 10 runs |
| R1REFUSE | 10 / 10 | 1: 10 runs |
| R1RETRY | 10 / 10 | 1: 10 runs |
| RESERVED | 10 / 10 | 1: 10 runs |
| RESERVED2 | 10 / 10 | 1: 10 runs |
| RESET | 10 / 10 | 1: 10 runs |
| WC | 6 / 6 | 1: 6 runs |
| WC_Q | 36 / 36 | 1: 36 runs |
| WD | 6 / 6 | 1: 6 runs |
| WD_Q | 36 / 36 | 1: 36 runs |

Exceptions: none.

## 5. Time of UE2's key update after o

First `Received masterKeyUpdate (nextHopChainingCount 2)` in UE2's log in (o, o+5 s], in runs where the CU sent the refresh's command (`RRC_SENT_BOUND`). The driver's own reading (`result.json` endpoints.E1_ue_key_updates) is compared.

| Scenario | Runs with the update / runs with the command sent | Key update at UE2 | Runs where the driver's reading differs by > 0.1 ms |
|---|---|---|---|
| COMPLETING | 10 / 10 | median 862.9 ms, range 860.6–866.4 ms, n=10 | 0 |
| DROPCONF_FB | 10 / 10 | median 1714.8 ms, range 1713.1–1721.3 ms, n=10 | 0 |
| DROPCONF_WC | 10 / 10 | median 862.7 ms, range 859.8–869.8 ms, n=10 | 0 |
| E1F_T0 | 5 / 5 | median 1711.3 ms, range 1707.8–1712.2 ms, n=5 | 0 |
| E1F_T1 | 5 / 5 | median 1717.0 ms, range 1712.6–1720.8 ms, n=5 | 0 |
| E1F_T2A | 11 / 11 | median 1712.9 ms, range 1708.0–1730.9 ms, n=11 | 0 |
| E1F_T2B | 6 / 6 | median 1714.1 ms, range 1709.5–1725.0 ms, n=6 | 0 |
| E1F_T3 | 10 / 10 | median 1713.2 ms, range 1709.1–1716.3 ms, n=10 | 0 |
| E1F_T4 | 4 / 4 | median 1715.8 ms, range 1710.3–1723.6 ms, n=4 | 0 |
| E1F_WC_T0 | 2 / 2 | median 863.2 ms, range 861.3–865.1 ms, n=2 | 0 |
| E1F_WC_T1 | 5 / 5 | median 864.0 ms, range 858.8–867.7 ms, n=5 | 0 |
| E1F_WC_T2A | 2 / 2 | median 862.0 ms, range 859.4–864.7 ms, n=2 | 0 |
| E1F_WC_T2B | 2 / 2 | median 861.9 ms, range 861.8–862.0 ms, n=2 | 0 |
| E1F_WC_T3 | 5 / 5 | median 861.0 ms, range 858.6–874.7 ms, n=5 | 0 |
| E1F_WC_T4 | 2 / 2 | median 863.5 ms, range 863.0–864.0 ms, n=2 | 0 |
| ED | 6 / 6 | median 40.3 ms, range 37.8–42.4 ms, n=6 | 0 |
| ED_Q | 36 / 36 | median 40.0 ms, range 35.3–55.6 ms, n=36 | 0 |
| FAILSETTLE | 10 / 10 | median 1713.2 ms, range 1708.5–1717.0 ms, n=10 | 0 |
| FALLBACK | 10 / 10 | median 1713.8 ms, range 1710.3–1717.3 ms, n=10 | 0 |
| HELD2 | 10 / 10 | median 863.6 ms, range 860.4–872.5 ms, n=10 | 0 |
| MR | 6 / 6 | median 1163.5 ms, range 1132.0–1204.2 ms, n=6 | 0 |
| MR_Q | 36 / 36 | median 1185.0 ms, range 1117.2–1296.0 ms, n=36 | 0 |
| NONCOMPLETE | 10 / 10 | median 862.4 ms, range 859.5–867.2 ms, n=10 | 0 |
| R1K2 | 10 / 10 | median 862.3 ms, range 859.3–878.1 ms, n=10 | 0 |
| R1REFUSE | 10 / 10 | median 1713.0 ms, range 1709.3–1714.5 ms, n=10 | 0 |
| R1RETRY | 10 / 10 | median 1115.0 ms, range 1060.4–1169.1 ms, n=10 | 0 |
| RESERVED | 10 / 10 | median 1714.3 ms, range 1710.0–1720.1 ms, n=10 | 0 |
| RESERVED2 | 10 / 10 | median 1712.7 ms, range 1708.7–1720.9 ms, n=10 | 0 |
| RESET | 10 / 10 | median 1712.5 ms, range 1707.8–1723.7 ms, n=10 | 0 |
| WC | 6 / 6 | median 863.2 ms, range 859.4–865.7 ms, n=6 | 0 |
| WC_Q | 36 / 36 | median 863.4 ms, range 857.5–880.4 ms, n=36 | 0 |
| WD | 6 / 6 | median 1712.0 ms, range 1709.4–1714.4 ms, n=6 | 0 |
| WD_Q | 36 / 36 | median 1714.0 ms, range 1708.5–1725.2 ms, n=36 | 0 |

Per run with its log line: `stack_facts.jsonl` (`ue2_key_update`).

Exceptions: none.

## 6. Interface protection

From the configuration that each CU prints at start-up (`ciphering_algorithms`, `integrity_algorithms`, `drb_ciphering`, `drb_integrity`), the CUs' `Selected security algorithms` lines for UE2 (source CU at attach, target CU at the Xn handover) and UE2's `Security algorithm is set to` / `Integrity protection algorithm is set to` lines. `drb_integrity = "no"` means user-plane (DRB) integrity protection is off. `staged_fixture.json` lists the fixture files the run used; it holds no security setting.

| Target CU configuration | Source CU configuration | Source CU selected for UE2 | Target CU selected for UE2 | UE2 set | User-plane integrity | Runs |
|---|---|---|---|---|---|---|
| ciphering_algorithms=("nea2"); drb_ciphering="yes"; drb_integrity="no"; integrity_algorithms=( "nia2", "nia0" ) | ciphering_algorithms=("nea2"); drb_ciphering="yes"; drb_integrity="no"; integrity_algorithms=( "nia2", "nia0" ) | NEA2/NIA2 | NEA2/NIA2 | nea2/nia2 | off | 377 |

Sources in `ED_Q_q01_20261125T000629Z`: ciphering_algorithms target-cucp:69, drb_ciphering target-cucp:78, drb_integrity target-cucp:79, integrity_algorithms target-cucp:74; target CU selection target-cucp:16738; source CU selection source-cucp:255; UE2 ue2:150, ue2:151.
