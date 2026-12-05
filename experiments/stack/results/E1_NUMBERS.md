# E1 completion rule: counts over the campaign

## 1. Confirmations and failures

- Runs: 377 (other scenarios g: 318, faults f: 24, dense d: 18, timer t: 12, bound b: 5).
- Confirmed refreshes: 269; confirmed on E1 evidence (UP_EVIDENCED, then UP_COMPLETED, not later than KEY_CONFIRMED): 269 of 269; of them with the Complete before the E1 answer: 4.
- Confirmed refreshes by executor: dedicated 175, handover 94.
- UE2's number was used by a second UE object (a new lifecycle) in 77 runs.
- E1 failures by reason (runs; time after the request was issued, `PROC_SENT`, min–max ms): failure_answer 10 (4.7–6.9); refresh_ended 45 (792.3–2245.9); timeout 33 (500.1–1202.2).

## 2. The earlier key after the boundary and after d

- No earlier-key user data at the CU-UP after the boundary (completion, or d) unless the CU-UP stopped first: holds in 355 of 357 runs in which a key change was requested on E1; does not hold in 2.
- faults, timer 500 ms: 24 runs; earlier-key user data after the boundary in 0; old-key DL PDUs at the CU-UP after d and before its stop: 0.
- faults, timer 500 ms, 2 ms probe: 18 runs; earlier-key user data after the boundary in 0; old-key DL PDUs at the CU-UP after d and before its stop: 0.
- timer comparison: 12 runs; earlier-key user data after the boundary in 0; old-key DL PDUs at the CU-UP after d and before its stop: 0.
- timer 2000 ms (ends after d), 2 ms probe: 5 runs; earlier-key user data after the boundary in 2; old-key DL PDUs at the CU-UP after d and before its stop: 2, latest d+1.5 ms; the CU-UP held the old key after d for 3.0–6.1 ms in 5 runs.
- other scenarios, gate on: 298 runs; earlier-key user data after the boundary in 0; old-key DL PDUs at the CU-UP after d and before its stop: 0.
- Healthy refresh retired (failed although the Complete was verified and the CU-UP had applied the new key): 32 runs: DROPCONF_FB ×10; DROPCONF_WC ×10; E1F_T2B ×2; E1F_T2B --e1-delay-ms 800 ×2; E1F_T4 ×2; E1F_T4 --e1-t-ms 1200 ×2; E1F_WC_T2B ×2; E1F_WC_T4 ×2.

## 3. Automatic checks and outcomes

- Automatic checks over the runs: all 20 checks pass in every run (377 runs).
- Other scenarios (runs): COMPLETING 10, DROPCONF_FB 10, DROPCONF_WC 10, ED 6, ED_Q 36, FAILSETTLE 10, FALLBACK 10, HELD 20, HELD2 10, MR 6, MR_Q 36, NONCOMPLETE 10, R1K2 10, R1REFUSE 10, R1RETRY 10, RESERVED 10, RESERVED2 10, RESET 10, WC 6, WC_Q 36, WD 6, WD_Q 36.
Outcome as designed in the runs of the other scenarios: 318 of 318; in all runs: 377 of 377.
