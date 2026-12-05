# Directed runs of the user-plane answer

14 runs on the test bed of `testbed/oai/` in which the target CU-UP does not update the DRB that a key-changing E1
Bearer Context Modification Request asked it to re-establish. They have the same structure, fixed parameters, IPsec
protection and stored files as the runs of `experiments/stack/` (see its README); the E1 completion rule is on in every
run. The scenarios are described in `testbed/oai/SCENARIOS.md`.

| Fault | What the CU-UP does with UE2's DRB |
|---|---|
| T5 | does not re-establish it and reports it in the failed-to-modify list of the Response |
| T6 | does not re-establish it and reports it in no list |
| T7 | its PDCP entity is removed before the request is applied; the CU-UP then reports the DRB failed to modify |

| Labels | Runs | Build | Scenarios |
|---|---|---|---|
| p01, p02 | 12 | `EVAL` | `E1F_T5`, `E1F_T6`, `E1F_T7` (refresh executed by a dedicated reconfiguration at the due time) and `E1F_WC_T5`, `E1F_WC_T6`, `E1F_WC_T7` (refresh carried by UE2's handover), twice each |
| c01 | 2 | `CUUP_ORIGINAL_ANSWER` | `E1F_T7`, `E1F_WC_T7` |

On the build with the CU-UP's original answer, the CU-UP builds the Bearer Context Modification Response as the
OpenAirInterface CU-UP does: it writes every requested DRB into the modified list and fills no failed-to-modify list,
so a bearer that was not re-established is reported as modified. Its CU-UP log does not print the lists; the CU-CP's
line "modified N bearers" records what the Response carried.

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in the order of the lines 404-417 of `testbed/oai/plans/plan.tsv`: run id, scenario, label, build symbol, options, start and end (UTC), load average |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` |
| `analysis/run_all.py` | runs `../stack/analysis/e2e_summarize.py` (per-run records), `../stack/analysis/e1_summary.py` (E1 side) and `../stack/analysis/ipsec_runs.py` on these runs, then `analysis/make_index.py` |
| `results/` | what the four scripts write |

## Regenerating the results

```
cd experiments/stack_directed
python -B analysis/run_all.py
```

A few seconds. `make_index.py` reads every event it reports from the run logs and compares the values of the runs of
the evaluated build with `results/e1_summary.jsonl`; it prints the number of values compared and of disagreements.

| File | Content |
|---|---|
| `results/DIRECTED_INDEX.md`, `results/DIRECTED_INDEX.csv` | per run: the request, the answer, the CU-UP's log about the DRB, the lists of the Response, the CU-CP's decision, the key confirmation, the E1 release, the record, the CU-UP's key at d, old-key downlink PDUs after d; every event with `logfile:line` |
| `results/runs.jsonl`, `results/RUNS.csv`, `results/checks.json` | the per-run records and checks of `e2e_summarize.py`, as for `experiments/stack/` |
| `results/e1_summary.jsonl` | the E1 side of the runs, as for `experiments/stack/` |
| `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv` | the IPsec record of the runs |

## Results

From `results/DIRECTED_INDEX.csv` (times in ms from o; d = o + 3100 ms):

| Run | Build | Fault | Executor | CU-CP's E1 decision | Key confirmed | E1 release cause | Record failed (ms after d) | CU-UP key at d | Old-key DL PDUs after d |
|---|---|---|---|---|---|---|---|---|---|
| `E1F_T5_p01_20261125T100049Z` | EVAL | T5 | dedicated reconfiguration | `UP_FAILED drb_failed` | no | e1x4_connection_end | 3.1 | released | 0 |
| `E1F_WC_T5_p01_20261125T100206Z` | EVAL | T5 | handover | `UP_FAILED drb_failed` | no | e1x4_connection_end | 4.3 | released | 0 |
| `E1F_T6_p01_20261125T100324Z` | EVAL | T6 | dedicated reconfiguration | `UP_FAILED drb_not_modified` | no | e1x4_connection_end | 2.8 | released | 0 |
| `E1F_WC_T6_p01_20261125T100442Z` | EVAL | T6 | handover | `UP_FAILED drb_not_modified` | no | e1x4_connection_end | 4.6 | released | 0 |
| `E1F_T7_p01_20261125T100600Z` | EVAL | T7 | dedicated reconfiguration | `UP_FAILED drb_failed` | no | e1x4_connection_end | 3.6 | released | 0 |
| `E1F_WC_T7_p01_20261125T100717Z` | EVAL | T7 | handover | `UP_FAILED drb_failed` | no | e1x4_connection_end | 3.8 | released | 0 |
| `E1F_T5_p02_20261125T100835Z` | EVAL | T5 | dedicated reconfiguration | `UP_FAILED drb_failed` | no | e1x4_connection_end | 2.8 | released | 0 |
| `E1F_WC_T5_p02_20261125T100953Z` | EVAL | T5 | handover | `UP_FAILED drb_failed` | no | e1x4_connection_end | 1.6 | released | 0 |
| `E1F_T6_p02_20261125T101111Z` | EVAL | T6 | dedicated reconfiguration | `UP_FAILED drb_not_modified` | no | e1x4_connection_end | 3.8 | released | 0 |
| `E1F_WC_T6_p02_20261125T101228Z` | EVAL | T6 | handover | `UP_FAILED drb_not_modified` | no | e1x4_connection_end | 2.2 | released | 0 |
| `E1F_T7_p02_20261125T101345Z` | EVAL | T7 | dedicated reconfiguration | `UP_FAILED drb_failed` | no | e1x4_connection_end | 4.2 | released | 0 |
| `E1F_WC_T7_p02_20261125T101503Z` | EVAL | T7 | handover | `UP_FAILED drb_failed` | no | e1x4_connection_end | 2.6 | released | 0 |
| `E1F_WC_T7_c01_20261125T095813Z` | CUUP_ORIGINAL_ANSWER | T7 | handover | `UP_EVIDENCED` at 866.5, `UP_COMPLETED` at 1169.3 | yes, at 1169.3 | – | – | no PDCP entity | 0 |
| `E1F_T7_c01_20261125T095931Z` | CUUP_ORIGINAL_ANSWER | T7 | dedicated reconfiguration | `UP_EVIDENCED` at 1716.5, `UP_COMPLETED` at 2002.6 | yes, at 2002.6 | – | – | no PDCP entity | 0 |
