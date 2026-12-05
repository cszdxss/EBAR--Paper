# An outgoing Xn handover takes the refresh over

70 runs on the test bed of `testbed/oai/` (every control-plane interface inside IPsec), plan lines 617-686 of
`testbed/oai/plans/plan.tsv`: ten rounds of seven cells. UE2 arrives by Xn with a waiting refresh (K = 1, planned start
o + 1700 ms, d = o + 3100 ms). While the refresh is ARMED, the target CU-CP hands UE2 back to the other gNB, the source
of its arrival (PCI 0). Scenarios, switches and fixtures: `testbed/oai/SCENARIOS.md`.

| Scenario | What is done | Runs |
|---|---|---|
| `XNT_TAKEN` | the Xn handover back to the other gNB at o + 850 ms, before the planned start | 10 |
| `XNT_REFUSED_EARLY` | the other gNB refuses the Handover Request at once (fixture `RFX_XNREFUSE`) | 10 |
| `XNT_REFUSED_LATE` | the hand-back at o + 1600 ms; the refusal comes 400 ms later, after the planned start | 10 |
| `XNT_NO_ARRIVAL` | UE2 ignores the handover command (fixture `RFX_XNNOARRIVAL`), observation to o + 8 s | 10 |
| `XNT_SAME_CELL` | as `XNT_REFUSED_EARLY`, then a second hand-back toward the same cell at o + 1100 ms | 10 |
| `XNT_TAKEN_C0` | as `XNT_TAKEN` with the takeover and the vertical derivation at an Xn handover switched off | 10 |
| `XNT_REFUSED_EARLY_C1` | as `XNT_REFUSED_EARLY` with the takeover switched off | 10 |

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in plan order: run id, scenario, label, build symbol, options, plan line, start and end (UTC) |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` (its README lists them) |
| `analysis/` | `xn_takeover_summary.py` (the tables), `run_all.py` (entry point; it also runs `../stack/analysis/run_check.py` and `../stack/analysis/ipsec_runs.py` on these runs); the reading of a run is in `../stack/analysis/task_runs.py` |
| `results/` | what the scripts write (below) |

## Regenerating the results

```
cd experiments/stack_xn
python -B analysis/run_all.py
```

Python 3.10 or later, standard library; a few seconds. It writes:

| File | Content |
|---|---|
| `results/XN_TAKEOVER.md`, `results/XN_TAKEOVER.json` | per scenario: the outcome class of each run, the ordered chain of UE2's records and of the target CU-CP's XnAP messages, the times (ms after o, median and range), the key tags compared as booleans; the controls against the evaluated build; per run in the JSON file |
| `results/RUN_CHECK.txt` | each run against the outcome its scenario is designed to produce (`../stack/analysis/run_check.py`) |
| `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv` | the IPsec record of every run |

## Results

From `results/XN_TAKEOVER.md` (key confirmation in ms after o, median (range)). In the tables, "our CU" is the target
CU-CP of UE2's arrival, the CU-CP that hands UE2 back; "our DU" is the DU under it that serves UE2 (the target DU,
cell 1), whose UE Context Release Complete settles the handover.

| Scenario | Outcome class: runs | Key confirmed by d | Key confirmed |
|---|---|---|---|
| `XNT_TAKEN` | taken over by the Xn handover: command dispatched, key confirmed after the other gNB's UE Context Release, settled on our DU's Release Complete: 10 | 10 of 10 | 1145.5 (1120.2–1186.7) |
| `XNT_REFUSED_EARLY` | refused before the commit point, re-armed (start kept), key confirmed by the dedicated refresh: 10 | 10 of 10 | 1979.0 (1849.2–2043.2) |
| `XNT_REFUSED_LATE` | refused before the commit point, re-armed (start reinstalled), key confirmed by the dedicated refresh: 10 | 10 of 10 | 2319.2 (2215.1–2365.1) |
| `XNT_NO_ARRIVAL` | command dispatched, no arrival: one failure after commit (occupancy_overrun), context retired, no key: 10 | 0 of 10 | – |
| `XNT_SAME_CELL` | refused before the commit point, re-armed (start kept), key confirmed by the dedicated refresh; the second trigger refused by the pair check (no second Handover Request): 10 | 10 of 10 | 1996.0 (1844.2–2042.3) |
| `XNT_TAKEN_C0` | the outgoing Xn handover refused at the trigger (XN_HO_NOT_VERTICAL), no Handover Request; key confirmed by the dedicated refresh: 10 | 10 of 10 | 1945.2 (1840.7–2045.3) |
| `XNT_REFUSED_EARLY_C1` | the refused preparation failed the task with its authorization (invalidated); no key: 10 | 0 of 10 | – |

| Pair | Quantity | Control | Evaluated build | Records |
|---|---|---|---|---|
| XNT_TAKEN_C0 vs XNT_TAKEN | outgoing Xn handover of UE2 sent (Handover Request tx) | 0 of 10 | 10 of 10 | XnAP_EVENT handover-request tx; XN_HO_NOT_VERTICAL |
|  | UE2 handed to the other gNB (RRCReconfigurationComplete there) | 0 of 10 | 10 of 10 | source CU-CP log |
|  | key confirmed by d | 10 of 10 | 10 of 10 | KEY_CONFIRMED |
|  | executor of the key | dedicated refresh: 10 | Xn handover: 10 | last of XN_HO_RIDE / FALLBACK_AUTHORIZED before KEY_CONFIRMED |
|  | key confirmed (ms after o) | 1945.2 (1840.7–2045.3) | 1145.5 (1120.2–1186.7) | KEY_CONFIRMED |
|  | permit returned | 10 of 10 | 10 of 10 | permit-return records |
|  | UE1's later handover booked | 10 of 10 | 10 of 10 | ORDINARY_BOOKED ue=UE1 |
| XNT_REFUSED_EARLY_C1 vs XNT_REFUSED_EARLY | task kept after the refusal (re-armed) | 0 of 10 | 10 of 10 | XN_REARMED; control: ROLLBACK_BLOCKED, XN_HO_NOT_DISPATCHED, OBLIGATION_FAILED |
|  | key confirmed by d | 0 of 10 | 10 of 10 | KEY_CONFIRMED |
|  | NH restored after the refusal | 0 of 10 | 10 of 10 | EBAR-H1 FRESH_NH_TAKEN / FRESH_NH_RESTORED |
|  | UE2 derives one key from the NH | 0 of 10 | 10 of 10 | UE2 EBAR-H1-UE KEYDERIV |
|  | permit returned | 0 of 10 | 10 of 10 | permit-return records |
|  | UE1's later handover booked | 0 of 10 | 10 of 10 | ORDINARY_BOOKED / ORDINARY_REFUSED reason ue=UE1 |
|  | UE1's later handover answer | ORDINARY_REFUSED/busy: 10 | ORDINARY_BOOKED/admitted: 10 |  |
|  | UE2's context kept at our CU (not removed during the run) | 0 of 10 | 10 of 10 | 'Remove UE context' of UE2's CU UE id |
|  | UE2's context removed at (ms after o) | 997.8 (993.4–1005.0) | - |  |
|  | a new RRC connection of a UE at our CU after UE2's removal (RRCSetupComplete) | 2 of 10 | - |  |
|  | that RRC Setup Complete at (ms after o) | 3108.6 (2429.4–3787.8) [n=2] | - |  |
|  | failure (ms after o) / condition | 855.8 (854.0–859.7) / invalidated | - | OBLIGATION_FAILED |

`results/RUN_CHECK.txt`: PASS 70. `results/IPSEC_RUNS.md`: Runs: 70; result of the IPsec guard: PROTECTED in 70.
