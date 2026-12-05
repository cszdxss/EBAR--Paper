# A re-establishment while the refresh waits

60 runs on the test bed of `testbed/oai/` (plan lines 547-606 of `testbed/oai/plans/plan.tsv`): ten rounds of six
cells in rotated order, fixture `RFX_REEST_UE` (UE2's nrUE with its CI telnet line). While UE2's refresh is ARMED for
o + 1700 ms (K = 1, d = o + 3100 ms), the driver forces a radio link failure of UE2 (`ciUE force_rlf`) and UE2 asks to
re-establish in its current cell.

Each scenario runs on two builds. The evaluated build (cell `<scenario> evaluated`, `EVAL`) requalifies the waiting
refresh for the UE's new DU context; the control (cell `<scenario> control`, `NO_REQUALIFY`) does not. Scenario
descriptions: `testbed/oai/SCENARIOS.md`.

| Scenario | What is done | Runs (evaluated / control) |
|---|---|---|
| `RE_DED` | `local=1`; link failure forced at o + 400 ms; UE2's handover request to cell B at o + 2300 ms | 10 / 10 |
| `RE_RIDE` | `local=3`; link failure forced at o + 400 ms; UE2's request to cell C at o + 1200 ms, which can take the refresh over | 10 / 10 |
| `RE_NEAR` | as `RE_DED` with the link failure forced at o + 1550 ms, so that the request falls close to the planned start | 10 / 10 |

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in plan order: run id, cell, scenario, label, build symbol, options, plan line, start and end (UTC) |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` (its README lists them) |
| `analysis/` | `reest_summary.py` (the tables; it uses `../stack/analysis/e2e_summarize.py` for UE2's interruption), `run_all.py` (entry point; it also runs `../stack/analysis/run_check.py` and `../stack/analysis/ipsec_runs.py`) |
| `results/` | what the scripts write (below) |

## Regenerating the results

```
cd experiments/stack_reest
python -B analysis/run_all.py
```

Python 3.10 or later, standard library; about a minute. It writes:

| File | Content |
|---|---|
| `results/REEST_GROUP.md` | the tables per cell: outcomes, times, UE2's echo replies, the steps of the requalification and of the collection |
| `results/reest_runs.jsonl`, `results/reest_runs.csv` | one row per run with every quantity of the tables |
| `results/RUN_CHECK.txt` | each run against the outcome its scenario is designed to produce (`RE_NEAR` recorded, not judged) |
| `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv` | the IPsec record of every run |

## Results

From `results/REEST_GROUP.md` (times in ms after o, median (range)):

| | RE_DED evaluated | RE_DED control | RE_RIDE evaluated | RE_RIDE control | RE_NEAR evaluated | RE_NEAR control |
|---|---|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 | 10 | 10 |
| Re-establishment | accepted with the UE context kept: 10 | accepted with the UE context kept: 9; not completed by the UE: 1 | accepted with the UE context kept: 10 | accepted with the UE context kept: 10 | not completed by the UE: 3; answered with RRC setup: 1; accepted with the UE context kept: 6 | answered with RRC setup: 8; accepted with the UE context kept: 2 |
| Refresh | key confirmed by the dedicated refresh: 10 | failed: armed invalidated: 10 | key confirmed by the handover: 10 | failed: armed invalidated: 10 | failed: invalidated: 10 | failed: invalidated: 7; failed: armed invalidated: 2; failed: occupancy overrun: 1 |
| Later request of UE2 | admitted as an ordinary handover: 10 | admitted as an ordinary handover: 10 | admitted; the handover takes the refresh over: 10 | refused: the request cannot take the refresh over while it is reserved: 10 | admitted as an ordinary handover: 1 | admitted as an ordinary handover: 2; refused: UE2's release was commanded: 1 |

| | RE_DED evaluated | RE_DED control | RE_RIDE evaluated | RE_RIDE control | RE_NEAR evaluated | RE_NEAR control |
|---|---|---|---|---|---|---|
| Key confirmation | 1961.2 (1861.4–2033.8) | – | 1520.5 (1510.4–1562.0) | – | – | – |
| Key confirmed before d | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| Re-establishment request | 535.0 (527.0–573.1) | 569.1 (533.2–598.1) | 572.5 (527.8–595.8) | 550.4 (528.3–598.5) | 1681.8 (1672.9–1728.6) | 1728.2 (1678.7–1749.0) |
| Requalified, after the request | 5.4 (4.2–8.3) | – | 6.2 (5.0–7.2) | – | 6.5 (5.2–7.1) | – |
| Failure record, after the planned start | – | 2.9 (-1064.2–5.1) | – | 2.2 (1.3–4.8) | 3.3 (0.3–216.7) | 215.0 (1.0–802.9) |

RE_DED and RE_RIDE (40 runs, failure forced at o + 400 ms): re-establishment request 527.0–598.5 ms after o; request to Complete 105.0 (83.0–255.1) over the 39 runs that kept the UE context; on the evaluated build the refresh is requalified 4.2–8.3 ms after the request, with the same material, deadline and planned start in 20 of 20; on the control the failure records come 19 at the planned start (0.2–5.1 ms after it) and 1 before it (-1064.2 ms).

RE_NEAR (20 runs, failure forced at o + 1550 ms): re-establishment request 1672.9–1749.0 ms after o; on the evaluated build 9 of 10 requests came before the planned start (12.6–27.1 ms before it).

| Step | Log event | Evaluated build | Control |
|---|---|---|---|
| requalification started at the re-establishment | `REESTABLISH_REQUALIFY_PENDING` | 29 of 30 | 0 of 30 |
| refresh requalified for the new DU context | `REESTABLISH_REQUALIFIED` | 29 of 30 | 0 of 30 |
| requalification failed | `REESTABLISH_QUALIFICATION_FAILED` | 0 of 30 | 0 of 30 |
| re-establishment of a UE whose refresh is not ARMED | `REESTABLISHED_NOT_REQUALIFIED` | 0 of 30 | 0 of 30 |
| record that failed before authorization removed | `UNAUTHORIZED_FAILURE_COLLECTED` | 0 of 30 | 22 of 30 |
| release toward the previous Xn source held back | `SOURCE_RELEASE_DEFERRED` | 0 of 30 | 0 of 30 |
| held-back release taken over by a new offer | `SOURCE_RELEASE_OWED_CLOSED` | 0 of 30 | 0 of 30 |
| held-back release sent | `SOURCE_RELEASE_OWED_SENT` | 0 of 30 | 0 of 30 |

`results/RUN_CHECK.txt`: MISMATCH 1, PASS 39, RECORD 20 (`RE_DED_z06_20261125T141335Z`: the re-establishment did not succeed). `results/IPSEC_RUNS.md`: Runs: 60; result of the IPsec guard: PROTECTED in 60.
