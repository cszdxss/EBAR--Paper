# Held-out synthetic-workload studies

The waiting modes ED, WD, MR, MR-flex and WC on synthetic request traces that were not used to choose any parameter.

The account code (`../account_code`) runs inside a discrete-event executor: `common/executor/Run_heldout.py`, the
bridge `common/executor/bridge.c` with the two queries of `bridge_wc_additions.c`, and the generator
`common/executor/generator.py`. Service times are drawn in the traces and are never visible to a policy. Two laws:
`uniform` (bounded service times) and `near_boundary_tail` (adds 600-700 ms and 900-1100 ms services with
probabilities 0.10 and 0.03). Each trace offers 60 keys on six UE contexts, plus associated and background movement
requests with a validity of 2400 ms.

In mode WC the runner of every study (`Run_heldout.py`, `Run_mr.py`, `Run_mrflex.py`, `Run_sens.py`, `Run_rk.py`)
applies the two rules of `../README.md`, re-planning through `model_room_admit` of the bridge; `EBAR_MF=0` and
`EBAR_MK=0` turn them off. The run summaries hold the counters `mf` of the moves and, except in `holdout/` and
`waiting_grid/`, `mk` of the re-planning. ED, WD, MR and MR-flex do not depend on either rule.

*Held-out* traces are seeds that were not used to choose any parameter: planned starts are chosen on the training
traces (8100001-8100020) and evaluated on the test traces (8200001-8200040). `holdout/` and the "original held-out
seeds" of later studies are seeds 925001-925020. Paired differences use 10,000 bootstrap resamples of whole traces.

| Directory | Question | Runs |
|---|---|---|
| `holdout/` | ED (planned start 40 ms), WD and WC (900 ms) on 40 held-out traces (seeds 925001-925020, both laws), task isolation off and on | 240 |
| `waiting_grid/` | WD and WC at planned starts 40, 500, 900, 1700 and 2580 ms on three seeds (71801-71803) | 60 |
| `mr_holdout/` | MR added; planned starts chosen on 20 training traces (8100001-8100020), tested on 40 (8200001-8200040) | 6880 |
| `mr_flex/` | MR-flex added; sweeps of the share of requests that qualify (`inputs/sweep/`) | 11 520 |
| `sensitivity/` | deadline $d$ in {1600, 2100, 3100, 5100, 10100} ms and service reserve $B_{\mathrm{svc}}$ in {300, 800} ms; causes of deadline misses; cost per offered key | 77 400 |
| `reopening_k/` | reopening of a capacity stop off and on, $K=C_{\mathrm{start}}$ in {1, 2, 4, 8, 32} | 75 240 |

What each study directory holds (every study also has `scripts/`):

| Study | Files |
|---|---|
| `holdout/` | `plan.json` (seeds, profiles, modes), `inputs/` (the 40 traces), `runs.tar.gz` (the records of every run), `SUMMARY.json` (one row per run), `PAIRED_TRACE_ANALYSIS.json`, `AGGREGATES.json` and `.csv` (the totals) |
| `waiting_grid/` | `plan.json`, `saved_exploration/` (`inputs/`, `runs.tar.gz`, `SUMMARY.json`, `AGGREGATES.json`), `WAITING_GRID.json` and `.csv` (the grid), `waiting_tradeoff_*.png` and `.pdf` (its figures) |
| `mr_holdout/` | `study_plan.json`, `inputs/training/` and `inputs/test/`, `reproduction/REPRODUCTION.json` (the ED/WD/WC runs of `holdout/` reproduced by the held-out executor and by the MR study's executor), `differential/` (see below), `study/STUDY_DATA.json` (per-cell populations and per-seed rows), `study/TUNING.json` (planned starts chosen on the training traces), `study/SEARCH_BUDGET.json` (time of the MR search), `RESULTS.json`, `RESULTS_TABLE.md` |
| `mr_flex/` | `study_plan.json`, `inputs/sweep/` (the thinned test traces of the sweep), `selfcheck/DIRECTED_TESTS.json` and `SELFCHECK.json` (MR-flex with the flex admission disabled reproduces MR run by run), `study/STUDY_DATA.json`, `study/TUNING_MRFLEX.json` (planned starts chosen on the training traces), `study/REPRODUCTION_VS_MR_STUDY.json` (the ED/WD/MR/WC runs against `mr_holdout`'s records), `study/INVARIANTS.json`, `RESULTS.json`, `RESULTS_TABLE.md`, `figures/use_and_capacity.png` (the descriptive sweep of planned starts; `scripts/fig_use_and_capacity.py`) |
| `sensitivity/` | `study_plan.json`, `part1/DEADLINE_MISS_BREAKDOWN.json` (Part 1, below), `selfcheck/`, `study/STUDY_DATA.json.gz`, `study/TUNING.json`, `study/CHECKS.json` (the baseline setting against the `mr_flex` records, the Part 1 reconciliation, the accuracy of the reconstruction), `study_diag/INVARIANCE.json` and `FAILED_CAUSE.txt` (diagnostics, below), `figures/`, `RESULTS.json`, `RESULTS_TABLE.md` |
| `reopening_k/` | `study_plan.json` (with the arms), `selfcheck/`, `study/STUDY_DATA.json.gz`, `study/TUNING.json`, `study/CHECKS.json`, `figures/`, `RESULTS.json`, `RESULTS_TABLE.md` |

`mr_holdout/differential/` holds the comparison of the MR emulation with the adapter's relocation path in 3458
directed cases (`DIFFERENTIAL.json`, `DIFFERENTIAL_CASES.json.gz`). `holdout/runs.tar.gz` holds the records of all 240
runs of `holdout/`, `waiting_grid/saved_exploration/runs.tar.gz` those of the 60 runs of the grid, and
`saved_exploration/SUMMARY.json` their summaries (written by `scripts/rerun_exploration.py`); the run steps of the
other studies write the per-run records (`ALL_RUNS.jsonl.gz`, `details/`).

Names in the study files: `MRF` is MR-flex. A setting `d<d>_b<B>` of `sensitivity` has the deadline $d$ and the service
reserve $B_{\mathrm{svc}}=B$ ms with the request reserve at 500 ms; `_coupled` sets the request reserve equal to
$B_{\mathrm{svc}}$. Refusal reasons of a movement (MR, MR-flex, the move in WC): `relocation_core_<rc>` the account
refused the movement's booking with return code `rc` (5 no capacity in the claims, 8 $K$ procedures executing),
`relocation_near_due` the movement would end after the refresh's planned start, `relocation_pending` an earlier
movement of the refresh is not yet requalified, `relocation_used` the refresh has already been moved (MR moves it once),
`relocation_ineligible` the request does not qualify; `flex_no_plan` MR-flex found no new planned start, with the
cause `replacement_refused_rc<rc>` (the account's return code for the replacement reservation).

`sensitivity`: *Part 1* (`scripts/step0_part1_existing.py`) classifies every offered key of the `mr_flex` runs at
$d=3100$ ms by why it was or was not confirmed by $d$, without new runs; the study itself (steps 1-5) re-runs the modes
at the other settings. `study_diag/INVARIANCE.json` (step 8) counts, per setting, the cells whose runs equal those of
the baseline setting, and records that the parameter reached each run. `study_diag/FAILED_CAUSE.txt` (step 9) gives, for
the keys that were accepted, started and then failed in seven tail-law cells of `mr_flex` (ED at 40 ms, WD and WC at
900 ms, and WD, MR, MR-flex and WC at their training-selected starts of `mr_flex/study/TUNING_MRFLEX.json`), whether the service
draw exceeded the 800 ms holding bound and whether the run's first account stop came before the procedure ended.
Step 9 reads the per-run details of a re-run of `mr_flex/scripts/step3_run_study.py` under the same `EBAR_HELDOUT_OUT`.

`reopening_k` arms: `reopen_off_K<k>` and `reopen_on_K<k>` run with reopening off and on, $K=C_{\mathrm{start}}=k$.
`ref_K2` runs with reopening off and $K=2$, as `reopen_off_K2`, and is the arm compared with the records of
`sensitivity`; its library is compiled with `-DRK_NO_REOPEN_QUERIES`.

## Commands

Linux and gcc for the run steps; the analysis steps run on any OS from the stored study data. Outputs go to
`$EBAR_HELDOUT_OUT/<study>` (default `<study>/rerun/`).

```
python3 holdout/scripts/run_holdout.py            # 240 runs, about 10 s; compares with the stored records
python3 waiting_grid/scripts/rerun_exploration.py # 60 runs, about 3 s
python3 waiting_grid/scripts/reanalyze.py         # the grid and its figures from saved_exploration/ (--runs <dir> for a re-run)
(cd mr_holdout/scripts && python3 step4_analyze.py)           # about 40 s; RESULTS.json and RESULTS_TABLE.md from the stored study data
(cd mr_flex/scripts && python3 step4_analyze.py)              # about 2 minutes
(cd sensitivity/scripts && python3 step5_analyze.py --stored) # about 5 minutes
(cd reopening_k/scripts && python3 step5_analyze.py --stored) # about 5 minutes
python3 mr_flex/scripts/fig_use_and_capacity.py OUTDIR        # needs matplotlib; use_and_capacity.png from the RESULTS.json of mr_holdout and mr_flex (without OUTDIR: $EBAR_HELDOUT_OUT/mr_flex/figures/)
SENS_OUT=sensitivity python3 sensitivity/scripts/step6_figures.py   # needs matplotlib; the stored RESULTS.json drawn into sensitivity/figures/
(cd mr_flex/scripts && python3 smoke_test.py)                 # Linux and gcc; a few complete cells re-run in seconds
```

The run steps of each study are the numbered `scripts/step*_*.py`, run in order from the study's `scripts/` directory
(directed tests, self-check, inputs, the study, the analysis, then figures and diagnostics). `mr_flex` reads a re-run
of `mr_holdout`, `sensitivity` one of `mr_flex`, and `reopening_k` those of `mr_flex` and `sensitivity`, so run them
in that order with one `EBAR_HELDOUT_OUT`. The whole chain, with `holdout` and `waiting_grid`, takes about 35 minutes
on two cores. The figure steps (`sensitivity/scripts/step6_figures.py`, `reopening_k/scripts/step6_figures.py`) need
matplotlib; with `SENS_OUT=sensitivity` or `RK_OUT=reopening_k` (the study directory) they draw the stored
`RESULTS.json` into that study's `figures/`. `scripts/smoke_test.py` of `mr_holdout`, `mr_flex`, `sensitivity` and
`reopening_k` re-runs a few complete cells in seconds and compares them with `STUDY_DATA`. Files under
`common/executor/` and the traces are compared byte for byte; keep their line endings (CRLF in some files).

The analysis steps write `RESULTS.json` and `RESULTS_TABLE.md` and print whether they are identical to the stored
files. They write `\n` line ends on every OS; on Windows set `PYTHONUTF8=1`.

## Results

| Content | File |
|---|---|
| takeover opportunities in the held-out workloads (ED, WD and WC totals) | `holdout/AGGREGATES.json`, `holdout/AGGREGATES.csv` |
| the three-seed waiting grid | `waiting_grid/WAITING_GRID.json`, `waiting_grid/WAITING_GRID.csv` |
| MR against WC | `mr_holdout/RESULTS_TABLE.md`, `RESULTS.json` |
| MR-flex and the thinning of takeover opportunities; the sweep of planned starts | `mr_flex/RESULTS_TABLE.md` (section 14 for the thinning), `mr_flex/figures/use_and_capacity.png` |
| deadline and service reserve, failed accepted keys, cost view at $d=3100$ ms | `sensitivity/RESULTS_TABLE.md`, `sensitivity/study_diag/INVARIANCE.json`, `sensitivity/study_diag/FAILED_CAUSE.txt`, `sensitivity/figures/fig4_cost_view_d3100.png` |
| reopening and the number of permits | `reopening_k/RESULTS_TABLE.md` |
