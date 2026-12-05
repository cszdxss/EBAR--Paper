# Procedures, refreshes and failure records over all runs

706 runs: every stored run of experiments/stack, stack_directed, stack_variants, stack_reest, stack_du_release, stack_xn and stack_reoffer. Written by `analysis/counts_all_runs.py`; its header defines each count. Times in ms.

## Completed procedures (start to the settlement of the holding)

| Kind | Completed | Largest start to settlement | Run |
|---|---|---|---|
| ordinary F1 handover | 807 | 442.0 | `RE_DED_z09_20261125T143305Z` |
| F1 handover that took the refresh over | 200 | 363.3 | `RE_RIDE_z02_20261125T132918Z` |
| Xn handover that took the refresh over | 10 | 336.4 | `XNT_TAKEN_x07_20261125T162034Z` |
| dedicated refresh | 366 | 380.3 | `WD_Q_p03_20261125T050334Z` |
| all | 1,383 | | |

## Re-establishment of a UE released at the end of its holding interval

Runs with such a request: 119 (requests: 119; by scenario: NONCOMPLETE 16, HELD 40, HELD2 10, NONCOMPLETE2_DELAY 23, GAP 10, SETUPLATE 10, DUREL 10). Answer of the CU-CP: fallback to RRC setup 119. New PDU session: 119 of 119, 225.8–1077.5 ms after the request.

Other re-establishment requests: 71 in 70 runs (FAILSETTLE 10, RE_DED 21, RE_RIDE 20, RE_NEAR 20); answers: fallback to RRC setup 20, other 51.

## Confirmed refreshes

| Executor, deadline | Confirmed | On the evidence | After d |
|---|---|---|---|
| F1 handover inside the CU d=15.0s | 4 | 4 | 0 |
| F1 handover inside the CU d=3.1s | 164 | 164 | 0 |
| Xn handover d=3.1s | 10 | 10 | 0 |
| dedicated refresh d=15.0s | 12 | 12 | 0 |
| dedicated refresh d=3.1s | 306 | 306 | 0 |
| all | 496 | 496 | 0 |

On EVAL and DEADLINE_15S: F1 handover inside the CU 141, Xn handover 10, dedicated refresh 307 (458).

E1 answer delay (UP_PENDING to UP_EVIDENCED) of the confirming runs outside E1F_*, EVAL and DEADLINE_15S: n = 437, median 6.75 ms (4.76–13.84).
E1 answer delay (UP_PENDING to UP_EVIDENCED) of the confirming runs outside E1F_*, all builds: n = 473, median 6.74 ms (4.73–13.84).

Confirming runs of EVAL and DEADLINE_15S outside E1F_*, not executed by an Xn handover: 437; the attributed answer came before the UE's Complete in 437; a confirmation waited for the answer in 0.

Runs with a key-changing E1 request whose timer ends before d, EVAL and DEADLINE_15S: 544; with a downlink PDU under the old key after d: 0.
Runs with a key-changing E1 request whose timer ends before d, all builds: 590; with a downlink PDU under the old key after d: 0.
Runs whose request's timer ends after d: 5; with a downlink PDU under the old key after d: `E1F_T3_b01_20261125T090834Z` (1 PDU, d + 1.5 ms), `E1F_T3_b03_20261125T091342Z` (1 PDU, d + 1.5 ms).

## Failure records

| Class (condition, authorization, dispatch) | Records | After d (ms) | After the planned start (ms) | Scenarios |
|---|---|---|---|---|
| at d, authorized, dispatched | 80 | 0.1 to 6.0 | 1400.1 to 1406.0 | DROPCONF_WC 10, DROPCONF_FB 10, E1F_T1 5, E1F_WC_T1 5, E1F_T2A 9, E1F_WC_T2A 2, E1F_T2B 4, E1F_WC_T2B 2, E1F_T3 10, E1F_WC_T3 5, E1F_T4 4, E1F_WC_T4 2, E1F_T5 2, E1F_WC_T5 2, E1F_T6 2, E1F_WC_T6 2, E1F_T7 2, E1F_WC_T7 2 |
| occupancy_overrun, authorized, dispatched | 31 | -1448.0 to -590.2 | -48.0 to 809.8 | FAILSETTLE 10, RESET 10, RE_NEAR 1, XNT_NO_ARRIVAL 10 |
| invalidated, authorized, never dispatched | 9 | -1399.7 to -1395.0 | 0.3 to 5.0 | RE_NEAR 9 |
| armed_invalidated, not authorized, - | 22 | -2464.2 to -1394.9 | -1064.2 to 5.1 | RE_DED 10, RE_RIDE 10, RE_NEAR 2 |
| invalidated, authorized, dispatched | 18 | -2246.0 to -1165.1 | -846.0 to 234.9 | RE_NEAR 8, XNT_REFUSED_EARLY_C1 10 |
| armed_past_due_jitter, not authorized, - | 20 | -2179.7 to -2175.1 | 20.3 to 24.9 | ARMFAIL_REOFFER 10, ARMFAIL_REOFFER_CTRL 10 |
| all | 180 | | | |

## PDCP re-establishments per procedure of UE2

884 procedures in 706 runs (dedicated refresh 404, F1 handover 460, Xn handover 20); per procedure: 0: 81, 1: 803; largest 1. Procedures with none, by scenario: E1F_T1 5, E1F_WC_T1 5, E1F_T2A 9, E1F_WC_T2A 2, E1F_T3 10, E1F_WC_T3 5, E1F_WC_T7 3, E1F_T7 3, E1F_T5 2, E1F_WC_T5 2, E1F_T6 2, E1F_WC_T6 2, RE_NEAR 10, RE_DED 1, XNT_TAKEN 10, XNT_NO_ARRIVAL 10. Outside any procedure: RE_DED:RRC re-establishment 19, RE_RIDE:RRC re-establishment 20, RE_NEAR:RRC re-establishment 2.

## Release commands and identifiers

Runs with a non-completing UE1 (an ORDINARY_TIMEOUT of UE1): 139 (NONCOMPLETE 26, HELD 40, HELD2 10, NONCOMPLETE2_DELAY 23, GAP 20, SETUPLATE 10, DUREL 10); UE2 received UE1's former CU UE number in 116; Release Completes accepted in these runs: 386, for a context object other than that of their command: 0.
DU contexts that received a second UE Context Release Command: 0 runs; commands transmitted twice for one DU context at a CU-CP: 0 runs; runs with a DU's answer for a context it no longer held: DUREL 10.
Runs in which a dispatch waited for a pending setup (DISPATCH_DEFERRED): 0; DISPATCH_REFUSED: 0; ORDINARY_REFUSED for a pending setup or a full table: 0.

