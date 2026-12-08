# Runs on OpenAirInterface with an emulated radio

453 runs of the evaluated build on the first RAN stack: the main series and five further series. The stack is the
OpenAirInterface CU, DU and UE with an Open5GS core over RFsim, all on one host, every control-plane interface inside
IPsec. The runs measure what the takeover saves against the dedicated refresh (synchronizations, interruption, key
delay), what the account admits when permits are contended, how a handover the UE does not complete and a failed
refresh are settled, and what the E1 completion rule costs and catches. Test bed, launcher and scenario descriptions
(`SCENARIOS.md`) are in `testbed/oai/`.

| Series (`series` in `plan.tsv`) | Runs | Scenarios | Build |
|---|---|---|---|
| `main` | 377 | the four modes, the contention, failure and E1 fault scenarios (below) | `EVAL` |
| `refresh_offered_again` | 10 | `RESUBMIT`: a refused refresh offered again at a later planned start | `EVAL` |
| `deadline_15s` | 16 | `LW_ED`, `LW_WD`, `LW_MR`, `LW_WC`, 4 rounds | `DEADLINE_15S` |
| `setup_answer_held` | 10 | `SETUPLATE`: the setup answer of UE1's handover target held back until after the booking's time-out (fixture `RFX_SETUPHOLD`) | `EVAL` |
| `no_takeover` | 20 | `MF7`, `MF3`, alternating: UE2's request is made unable to take the refresh over (fixtures `RFX_NORIDE`, `RFX_NORIDE99`) | `EVAL` |
| `replanning` | 20 | `MK1`, `MK0`, alternating: UE1's ordinary handover overlaps UE2's reservation; `MK0` with re-planning switched off (`OAI_EBAR_T_NO_MAKE_ROOM=1`, fixture `RFX_NOMKROOM`) | `EVAL` |

The other first-stack runs are in six more directories: `experiments/stack_directed/` (directed runs of the user-plane
answer), `experiments/stack_variants/` (builds with one check changed), `experiments/stack_reest/`
(re-establishment), `experiments/stack_du_release/` (the DU removes a context itself), `experiments/stack_xn/` (outgoing
Xn handover) and `experiments/stack_reoffer/` (refresh offered again after a failure before authorization). The seven
directories hold one run for each of the 706 lines of `testbed/oai/plans/plan.tsv`. Which runs count, and what the `r`
at the end of some run labels means, is in `testbed/oai/README.md`.

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in the order of the lines of `testbed/oai/plans/plan.tsv`: run id, series, scenario, label, build symbol, options, start and end (UTC), the host's load average at start and end |
| `runs/<run id>/` | the stored files of each run (below) |
| `analysis/` | the scripts that write `results/` from `runs/` and `plan.tsv`; `run_all.py` runs them in order |
| `results/` | the tables, per-run records and figures the scripts write |

## Regenerating the results

The scripts run on Python 3.10 or later. Steps 6 and 7 (figures) need matplotlib; everything else uses the standard library.
With matplotlib 3.11.1 the PNG files in `results/figures/` come out byte for byte as stored. The SVG files differ
between regenerations in matplotlib's element ids, the PDF files in their creation date.

```
cd experiments/stack_directed && python -B analysis/run_all.py
cd ../stack_variants && python -B analysis/run_all.py
cd ../stack && python -B analysis/run_all.py
```

The last command takes about 20 minutes and prints one line per step with its exit code; the other two take a few
seconds. Steps 1 to 19 read this directory's `plan.tsv` and `runs/`; step 18 also counts the `EBAR_ROOM` lines of
every stored run of `stack`, `stack_directed` and `stack_variants`. Steps 20 to 24 also read the runs of those two
directories, steps 20 and 22 the runs of all seven, and step 24 the `results/` of `stack_directed` and
`stack_variants`; that is why those two go first. The scripts import `testbed/oai/driver/endpoints.py`.

Two helpers look at a single run:

- `python -B analysis/trace_run.py results WC_Q_q01` computes the four-mode quantities of a run from its logs, with
  file and line of every event, and compares them with `results/runs.jsonl`.
- `python -B analysis/show_events.py WC_Q_q01` lists the account's events of a run in time order.

Three modules are used by the other directories: `runs.py` (stored runs as records), `task_runs.py` (reads a run of
`stack_du_release`, `stack_xn` and `stack_reoffer`) and `run_check.py` (checks each run of the four group directories
against the outcome its scenario is designed to produce).

## The main series

Scenarios, fixed parameters and expected outcomes: `testbed/oai/SCENARIOS.md`. The plan by label group (counts from
`plan.tsv`):

| Labels | Lines | Scenarios | Options |
|---|---|---|---|
| q01–q24 | 96 | `ED_Q`, `WD_Q`, `MR_Q`, `WC_Q`; 24 rounds | query interval/phase 50/0, 25/0, 50/25 or 25/12 ms, 6 rounds each |
| p01–p04 | 16 | the same, 4 rounds | `--pause-before-s 45` (the run starts after a 45 s pause) |
| u01–u08 | 32 | the same, 8 rounds | `--probe-interval-ms 20` |
| c01–c06 | 24 | `ED`, `WD`, `MR`, `WC`; 6 rounds | none |
| s01–s10 | 140 | the 14 scenarios from `FALLBACK` to `RESET`, 10 runs each | none |
| l01–l10 | 10 | `HELD` | `--obs-ms 65000` |
| f01–f02 | 24 | `E1F_T0` … `E1F_T4`, `E1F_WC_T0` … `E1F_WC_T4` | none |
| d01–d03 | 18 | `E1F_T0`, `E1F_T1`, `E1F_WC_T1`, `E1F_T2A`, `E1F_T3`, `E1F_WC_T3` | `--probe-interval-ms 2` |
| t01–t02 | 12 | `E1F_T2A`, `E1F_T2B`; the same; `E1F_T3`, `E1F_T4` (4 lines each) | `--e1-delay-ms 800`; `--e1-delay-ms 800 --e1-t-ms 1200`; `--e1-t-ms 1200` |
| b01–b03 | 5 | `E1F_T3`, `E1F_T2A` | `--e1-t-ms 2000 --probe-interval-ms 2` (the timer ends after d) |

The rounds `q01`–`q24` are the main design. In `results/SUMMARY.md`, `c01`–`c06` (one moving UE, $K=1$) are under
"3. Four modes, one moving UE", `p01`–`p04` under "4. Four modes with a 45 s pause before each run" and `u01`–`u08`
under "4a".

## The stored files of a run

| File | Content |
|---|---|
| `result.json` | the driver's record: scenario, configuration, timing, the switches read back from the running containers (`target_cucp_env`, `target_cuup_env`, `source_cucp_env`, `e1_readback`, `containers`), the CU-CP's policy lines, the refresh's events, endpoints and account snapshots, the set-up instant (`set_up`, `set_up_at`) |
| `ipsec.json` | the IPsec guard's record of the run: transform, per pair and direction the SPI and the ESP packets sent and received, replay windows and errors, the capture's counts at the two CU-CPs, the guard's result (`verdict`) |
| `ipsec_guard.txt` | the guard's console: one line per container start, security-association installation, release and kill |
| `counting.txt` | the driver's status, whether the run was set up, the IPsec result and the driver's exit code |
| `ebarxn-target-cucp.log.gz`, `ebarxn-target-cuup.log.gz` | target CU-CP and CU-UP |
| `ebarxn-target-du.log.gz`, `ebarxn-target-du2.log.gz`, `ebarxn-target-du3.log.gz` | the three DUs of the target gNB |
| `ebarxn-source-cucp.log.gz`, `ebarxn-source-du.log.gz` | the Xn source gNB |
| `ebarxn-ue.log.gz`, `ebarxn-ue2.log.gz` | UE1 and UE2 |
| `probe_raw.txt` | the output of the echo probe from the UPF to UE2 |
| `driver_console.txt` | the driver's console output |
| `staged_fixture.json` | the names of the fixture files the run used |

More fields of `result.json`:

- `ran_processes_at_end`: the state of the ten RAN containers (both CU-CPs, both CU-UPs, the four DUs, both UEs) at
  the end of the observation. `RESET` restarts UE1 and the radio client of the target DUs; the two DUs it does not
  restart count as running when their log ends with "Lost socket".
- `ran_processes_before_fault` (`FAILSETTLE` and `RESET`): the same, just before the fault.
- `no_ride_switch` (series `no_takeover`): the test switch read back from the target CU-CP.
- `mk` (series `replanning`): the scenario's arm, the switch `OAI_EBAR_T_NO_MAKE_ROOM` read back from the target
  CU-CP, the planned start and the instant UE1's first request left.

The logs of the AMF, SMF, UPF and source CU-UP are not stored. The CU-UP logs print an 8-hex tag of each user-plane key
(computed as `testbed/oai/README.md` describes); the analysis uses the tags to tell key generations apart and
writes them as `old` and `new`.

## How the analysis reads the runs

- K is the `cap_k` value on the CU's reservation line; query interval and phase are those of the queries the CU
  logged; UE1's role is what the driver sent for it. Runs are grouped by this configuration, not by label.
- A round enters a four-mode table when its four runs share one configuration and the same accepted refresh (deadline,
  generation and NCC of the material). Differences are taken within a round, with 95% paired t intervals
  (unadjusted).
- Times per refresh, from the target CU-CP's log:
  - `t_cp_ms`: the CU-CP has verified UE2's RRCReconfigurationComplete and handed it to the E1 bookkeeping
    (`EBAR_E1X4 UP_COMPLETED`, or `CP_WAITING_UP` when the E1 answer is not there yet);
  - `t_e1_ms`: the CU-UP's answer to the key-changing E1 request is attributed to the refresh (`UP_EVIDENCED`);
  - `t_done_ms`: the key is confirmed (`EBAR_DL KEY_CONFIRMED`), instant q; the key delay is q − o;
  - a: the CU-CP authorizes the refresh's execution (`OPPORTUNITY_AUTHORIZED` or `FALLBACK_AUTHORIZED`); `SUMMARY.md`
    and `key_numbers.json` report q − a;
  - `t_cuup_applied_ms`: the target CU-UP switches UE2's PDCP entity to the new key.
- Deadline outcomes are read at the run's own d: key confirmed by d or not, failure recorded after d or not, and UE2's
  state at d (refreshed, served on the earlier security context, stopped). The states at o + 2500 and o + 3000 ms are
  observation instants before d.
- A handover request of UE2 that neither takes the refresh over nor moves UE2 first is refused. The CU-CP logs it as
  `ORDINARY_HO_REFUSED_SOURCE_LOCK`, or in the takeover mode as `ORDINARY_REFUSED` of UE2; both are counted.
  `replacement_checks_refused` and `replacement_checks_passed` in `RUNS.csv` count the CU-CP's
  `EBAR_RIDE_CHECK stage=resource` lines, i.e. whether a request of UE2 could take the refresh over.
- `analysis/e2e_summarize.py` checks every run for the following. The E1 completion rule is on (read back, and the
  CU-CP's `EBAR_E1X4 event=POLICY` line). A confirmed key follows the attributed E1 answer (after an Xn handover: the
  other gNB's XnAP UE Context Release and the local CU-UP's release). At most one authorization and one command (after
  a refused Xn preparation: one for the Xn handover and at most one for the dedicated refresh). No DU answer to a
  release command for an unknown context (in `DUREL`: exactly one). Retirement, task isolation and the five settlement
  options are on. The CU-UP runs the scenario's E1 fault setting, the configuration in the logs is the scenario's, and
  the run's record names its scenario and label.
  `results/checks.json` lists every check of every run of the main series; `results/CHECKS_ALL_RUNS.md` and
  `checks_all_runs.json` cover all 706 runs.
- The expected outcome of each scenario (`SCENARIOS.md`) is coded in `analysis/e2e_summarize.py` (`e1f_outcome` for
  the E1 faults), `analysis/further_series.py`, `analysis/setup_answer_held.py`, `analysis/no_takeover.py`,
  `analysis/replanning.py`, and for the four group directories in their summary scripts and `analysis/run_check.py`.

## Results

`analysis/run_all.py` writes:

| File | Content |
|---|---|
| `results/runs.jsonl`, `results/RUNS.csv` | one record per run of the main series with every quantity the tables use |
| `results/SUMMARY.md` | the full tables of the main series: the four-mode sets, the further scenarios, the automatic checks |
| `results/FOUR_MODE_TABLE.md` | the four-mode table of the main design with the within-round differences and the runs of every round |
| `results/TABLE_TRACE.csv` | the value of every run in every cell of the four-mode tables |
| `results/four_modes.json`, `results/key_numbers.json` | the four-mode sets per round, means and differences; the numbers of the main design |
| `results/LIFECYCLE.md`, `results/lifecycle.jsonl` | release settlement, admission while a permit is held, failure scenarios, with file and line of every event |
| `results/STACK_FACTS.md`, `results/stack_facts.jsonl` | failure records per refresh, E1 requests per handover, UE2's key derivations and key update, interface protection settings; per run also the F1AP message sequences |
| `results/E1_SUMMARY.md`, `results/e1_summary.jsonl`, `results/E1_GROUPS.md`, `results/E1_NUMBERS.md`, `results/E1_GATE_COST.md` | the E1 side: earlier-key user data after the boundary and after d, the E1 fault runs per scenario and per run, counts over the series, the E1 times in runs without a fault |
| `results/PROBE_OUTAGE.md`, `results/PROBE_LOSS_LOCATION.md` | UE2's user-plane outage in the 20 ms probe rounds and where the lost echo requests fall |
| `results/checks.json`, `results/CAMPAIGN_MACHINE_SUMMARY.json` | every check of every run of the main series; a machine-readable summary |
| `results/figures/TIMELINE.*`, `results/figures/STRATIFIED_BLOCKS.*` | the four modes at the 50 ms query interval on one time axis; WC-minus-reference differences per round (values in `timeline_values.json`, `round_differences.json`) |
| `results/figures/FAILURE_CASE.*`, `results/figures/FAILURE_CASE.md` | UE1 does not complete its handover, and its booking, which took the only permit, has timed out when UE2 arrives: the source release not transmitted (`HELD`) against the evaluated build (`NONCOMPLETE`, named Prototype in the figure, with the lane of the target DU context), with the medians drawn (values in `failure_case_values.json`) |
| `results/REFRESH_OFFERED_AGAIN.md`, `results/DEADLINE_15S.md`, `results/further_series.jsonl` | the series `refresh_offered_again` and `deadline_15s`, one row per run |
| `results/SETUP_ANSWER_HELD.md`, `results/setup_answer_held.jsonl` | the series `setup_answer_held`, one row per run |
| `results/NO_TAKEOVER.md`, `results/no_takeover.jsonl` | the series `no_takeover`: per scenario and per run, the times and the outcome |
| `results/REPLANNING.md`, `results/replanning.jsonl` | the series `replanning`: per scenario and per run, UE1's answers, the re-planned reservation, the refresh's times and the outcome |
| `results/EBAR_ROOM_LINES.md` | the `EBAR_ROOM` lines of the target CU-CP over every stored run of `stack`, `stack_directed` and `stack_variants` |
| `results/RELEASE_CHECK.md`, `results/release_check.jsonl` | every run of this directory with a handover that UE1 does not complete: the permit's return against the release of both DU contexts |
| `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv` | the IPsec record of every run of this directory |
| `results/IPSEC_ALL_RUNS.md` | the IPsec record summed over the runs of the seven directories |
| `results/extra_quantities.json`, `results/all_runs.json` | quantities over the runs of `stack`, `stack_directed` and `stack_variants`: `HELD` observed for 65 s per build, Release Commands per DU context, confirmed refreshes with the attributed E1 answer, the answer delay, old-key downlink after d, keys and margins |
| `results/PROCEDURES.md`, `results/counts_all_runs.json` | counts over the 706 runs of the seven directories: completed procedures by kind, re-establishments of a UE released at the end of its holding interval, confirmed refreshes by executor and deadline and their evidence, the E1 answer delay, failure records by class, PDCP re-establishments per procedure, release commands and identifiers (`analysis/counts_all_runs.py` defines each count) |
| `results/CHECKS_ALL_RUNS.md`, `results/checks_all_runs.json` | the per-run checks over the 706 runs |
| `results/OUTCOMES.md`, `results/outcomes.jsonl` | the outcome of every run of `stack`, `stack_directed` and `stack_variants` against the expected outcome of its scenario |

The four modes of the main design (`results/FOUR_MODE_TABLE.md`):

| Query interval | Mode | Key delay $q-o$ | UE2 interruption | UE2 synchronizations | Procedures | UE2 target delay | UE2 context bytes | UE1 target delay |
|---|---|---|---|---|---|---|---|---|
| 50 | ED | 288.8 | 311 | 2 | 3 | 283.2 | 1748.1 | 302.5 |
| 50 | WD | 1966.3 | 315.5 | 2 | 3 | 1452.3 | 1746.4 | 306.3 |
| 50 | MR | 1413.2 | 302.6 | 2 | 3 | 273 | 1711.8 | 306.7 |
| 50 | WC | 1134.1 | 164.4 | 1 | 2 | 284 | 990.2 | 296.9 |
| 25 | ED | 333.4 | 328 | 2 | 3 | 266.4 | 1742.7 | 318 |
| 25 | WD | 1970.8 | 314.9 | 2 | 3 | 1451.4 | 1750.2 | 306.6 |
| 25 | MR | 1408 | 308.8 | 2 | 3 | 277.9 | 1711.4 | 312.7 |
| 25 | WC | 1129.7 | 160.3 | 1 | 2 | 279.6 | 988.1 | 299.1 |

Outcome against the expected outcome of each scenario (`results/OUTCOMES.md`): 546 of the 546 runs of `stack`, `stack_directed` and `stack_variants` show the outcome their scenario is designed to produce.

Completed procedures over the 706 runs (`results/PROCEDURES.md`, ms from booking or authorization to the settlement of
the holding):

| Kind | Completed | Largest start to settlement | Run |
|---|---|---|---|
| ordinary F1 handover | 807 | 442.0 | `RE_DED_z09_20261125T143305Z` |
| F1 handover that took the refresh over | 200 | 363.3 | `RE_RIDE_z02_20261125T132918Z` |
| Xn handover that took the refresh over | 10 | 336.4 | `XNT_TAKEN_x07_20261125T162034Z` |
| dedicated refresh | 366 | 380.3 | `WD_Q_p03_20261125T050334Z` |
| all | 1,383 | | |

IPsec over the 706 runs (`results/IPSEC_ALL_RUNS.md`): Runs: 706; result of the IPsec guard: PROTECTED in 706; pairs with both ends up per run: 9/9 in 706; ESP packets received, all runs, pairs and directions: 461459 (smallest per pair and direction in a run: 6); plain SCTP packets seen at the CU-CPs: 0; capture drops: 0; runs without ipsec.json: 0.
