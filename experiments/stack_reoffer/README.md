# A refresh that fails before authorization and is offered again

20 runs on the test bed of `testbed/oai/` (plan lines 687-706 of `testbed/oai/plans/plan.tsv`): ten rounds of two
cells, `ARMFAIL_REOFFER` and `ARMFAIL_REOFFER_CTRL`, K = 1, fixture `RFX_HOLDXN`.

UE2's refresh is planned for o + 900 ms. The test switch `OAI_EBAR_T_HOLD_DISPATCH_UE=2` holds its dedicated
activation, so the refresh fails before authorization. At o + 1000 ms UE2 asks for a handover to cell B; after its
release the driver offers the refresh again with the same material and deadline. In `ARMFAIL_REOFFER_CTRL` the
collection of the failed record is switched off (`OAI_EBAR_ARMED_FAILURE_FREE=0`). Scenario descriptions:
`testbed/oai/SCENARIOS.md`.

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in plan order: run id, scenario, label, build symbol, options, plan line, start and end (UTC) |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` (its README lists them) |
| `analysis/` | `armfail_summary.py` (the tables), `run_all.py` (entry point; it also runs `../stack/analysis/run_check.py` and `../stack/analysis/ipsec_runs.py`); the reading of a run is in `../stack/analysis/task_runs.py` |
| `results/` | what the scripts write (below) |

## Regenerating the results

```
cd experiments/stack_reoffer
python -B analysis/run_all.py
```

Python 3.10 or later, standard library; a few seconds. It writes `results/ARMFAIL.md` and `results/ARMFAIL.json` (per
cell: the outcome class, UE2's chain, the times in ms after o; per run in the JSON file), `results/RUN_CHECK.txt` and
`results/IPSEC_RUNS.md`, `results/ipsec_runs.csv`.

## Results

From `results/ARMFAIL.md`:

| Quantity | Control (ARMED_FAILURE_FREE=0) | Evaluated build | Records |
|---|---|---|---|
| the failed record collected | 0 of 10 | 10 of 10 | UNAUTHORIZED_FAILURE_COLLECTED |
| UE2's own handover admitted | 0 of 10 | 10 of 10 | ORDINARY_BOOKED / ORDINARY_REFUSED reason=material_locked of UE2 |
| second offer of the same material accepted | 0 of 10 | 10 of 10 | PREPARED (code 1 and the failed operation in the control), then ARMED / INSTALL_REJECTED |
| the NH used (taken for a refresh) | 0 of 10 | 10 of 10 | EBAR-H1 FRESH_NH_TAKEN |
| key confirmed by d | 0 of 10 | 10 of 10 | KEY_CONFIRMED |
| UE2 derives one key from the NH | 0 of 10 | 10 of 10 | UE2 KEYDERIV |
| the failed record still listed at the end | 10 of 10 | 0 of 10 | EBAR_V76_RECORD phase=4 |

`results/RUN_CHECK.txt`: PASS 20. `results/IPSEC_RUNS.md`: Runs: 20; result of the IPsec guard: PROTECTED in 20.
