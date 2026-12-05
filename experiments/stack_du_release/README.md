# A UE context that the DU removed on its own

10 runs of the scenario `DUREL` on the test bed of `testbed/oai/`, plan lines 607-616 of
`testbed/oai/plans/plan.tsv`, fixture `RFX_DUCI` (the three target DUs with their CI telnet line). As in `NONCOMPLETE`,
UE1 is booked for a handover to cell B and ignores the command; 300 ms after the booking the driver sends
`ci force_ue_release <RNTI>` to UE1's DU, which removes UE1's context without telling the CU. At the booking's time-out
the CU commands the release of that context; the DU answers for a context it no longer holds and removes nothing.
UE2's refresh is then taken over by its F1 handover. The scenario is described in `testbed/oai/SCENARIOS.md`.

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in plan order: run id, scenario, label, build symbol, options, plan line, start and end (UTC) |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` (its README lists them) |
| `analysis/` | `durel_summary.py` (the table), `run_all.py` (entry point; it also runs `../stack/analysis/run_check.py` and `../stack/analysis/ipsec_runs.py`); the reading of a run is in `../stack/analysis/task_runs.py` |
| `results/` | what the scripts write (below) |

## Regenerating the results

```
cd experiments/stack_du_release
python -B analysis/run_all.py
```

Python 3.10 or later, standard library; a few seconds. It writes `results/DUREL.md`, `results/DUREL.json` (per run in
the JSON file), `results/RUN_CHECK.txt` and `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv`.

## Results

From `results/DUREL.md` (UE1's part in ms after UE1's booking, UE2's part in ms after o; median (range)):

| Quantity | Value |
|---|---|
| UE1's booking, before o | 1296.6 (1255.0–1317.5) |
| DU: the removal command received (UL_FAILURE_DROP), after the booking | 301.9 (301.2–304.1) |
| DU: UE1's context removed on its own (CLEANUP_COMPLETE ul_failure_self_release) | 303.1 (302.2–304.8) |
| DU: UE Context Release Request sent to the CU between its removal and the command | 0: 10 |
| CU: UE1's booking timed out (ORDINARY_TIMEOUT) | 802.4 (801.2–805.3) |
| CU: time-out reason | no_release_evidence: 10 |
| CU: Release Command for UE1's context at this DU transmitted (tracked) | 802.7 (801.4–805.6) |
| DU: the command received (REL_CMD_RECEIVED), context known | 803.0 (801.8–805.8); context_known 0: 10 |
| DU: answered for an unknown context (REL_UNKNOWN_UE_ECHO), Release Complete enqueued | 803.0 (801.9–805.9); enqueued 1: 10 |
| DU: anything removed at the command (100 ms after it) | 0 of 10 |
| CU: release evidence routed (tracked), branch | 803.9 (802.5–807.3); ordinary_release: 10 |
| CU: the release of the handover's target context waited for (ORDINARY_RELEASE_DEFERRED) | 803.9 (802.5–807.3) |
| CU: ORDINARY_RELEASED, reason | 804.9 (802.9–811.1); release_complete_late: 10 |
| CU: UE1's claim settled (HOLDING_SETTLED) | 804.9 (802.9–811.2) |
| CU: settled minus the command's arrival at the DU | 2.0 (1.1–6.2) |
| CU: UE1's context removed | 806.3 (804.4–811.3) |
| the stale RNTI given to another UE at that DU between the removal and the command | 0: 10 |
| UE2 arrives with UE1's former CU UE number | 10 of 10 |
| UE2: authorization (ms after o) | 851.3 (850.8–853.0) |
| UE2: executor of the key | F1 handover: 10 |
| UE2: key confirmed (ms after o) | 1139.8 (1094.3–1154.7) |
| UE2: key confirmed by d | 10 of 10 |
| UE2: permit returned (ms after o), record | 1141.4 (1095.5–1155.6); RESOURCE_RELEASED: 10 |
| UE2: derivations from the arrival's NH | 1: 10 |

`results/RUN_CHECK.txt`: PASS 10. `results/IPSEC_RUNS.md`: Runs: 10; result of the IPsec guard: PROTECTED in 10.
