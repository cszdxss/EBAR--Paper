# Release certificates

How much a release certificate is worth against other ways of returning the holding of a failed procedure. A trace
simulation on the CU's account code (`../account_code`, with `ebar_dl_context_released()` and the collection of
FAILED records); UEs, DUs, F1 associations, release commands and their answers and the faults are
emulated by the executor, which delivers each release event to the claim it belongs to. The F1 lifecycle registry
and the OpenAirInterface adapter are not linked.

Grid: N in {4, 8, 16, 32} UEs, $K=C_{\mathrm{start}}$ in {2, 4}, fault probability p in {0, 0.01, 0.05, 0.1, 0.2},
the fault mix `mix` (F-a 40%, F-b 25%, F-c 25%, F-d 10%) or one fault type alone (`a`, `b`, `c`, `d`): 168 cells,
160 with faults; 14 policies; 40 traces each (seeds 9300001-9300040, 42 s per trace): 94,080 runs. F-a: the UE never
completes; F-b: the association is lost and the DU returns on a new association; F-c: the DU releases late; F-d: the
DU never returns.

| Data key | Policy |
|---|---|
| `P0` | the contract without certificates: no release command, failed holdings stay |
| `P3` | release certificates: the answer to the claim's Release Command on the claim's association, or the same DU completing F1 Setup on a new association (the emulated DU releases all its contexts at re-setup) |
| `P1_500`, `P1_1000`, `P1_2000`, `P1_5000` | a CU timer that returns the holding 0.5, 1, 2 or 5 s after the failure |
| `P2` | return of every holding toward a DU when its association drops |
| `ORACLE` | reference that returns each holding when the DU actually releases the context (reads the emulated DU state) |
| `P0d`, `P3d` | P0 and P3 with one account per DU |
| `P4_1000`, `P4_5000`, `P3_P4`, `P3d_P4` | a DU-enforced lease of 1 or 5 s, alone or with certificates |

Metrics: `adm_all` admitted keys and requests over offered, mean over 40 traces with a 95% t-interval;
`unsafe_share` share of the returns made while the DU context is still live; `never_total` / `failures_total` failed
holdings not returned by the end of the trace / failed holdings; `ret_median_ms` median time from failure to return;
`excess_traces` traces with more than K live DU contexts at one instant.

| File | Content |
|---|---|
| `results/AGG.json.gz` | aggregate of all 94,080 runs, one row per (N, K, p, mix, policy) (`src/analyze.py`) |
| `results/PAIRED.json.gz` | paired per-seed differences against P3 for the main metrics, one row per (N, K, p, mix, policy) (`src/analyze.py`) |
| `results/RESULTS_TABLE.md` | the tables of the two aggregates (`src/make_tables.py`) |
| `results/SELFCHECK.json` | output of `src/selfcheck.py` |
| `raw/main/results_N16_K2.jsonl.gz`, `raw/main/META.json` | per-trace records of the 11,760 runs with N = 16, K = 2 (`src/run_study.py` writes those of all eight (N, K) pairs); settings |
| `src/` | executor `Run_av.py`, generator `gen_av.py`, policies, runner, aggregation, tables, self-check, bridge additions |

## Commands

```
python3 check.py                      # seconds, standard library: re-aggregates N = 16, K = 2 and compares table_values.json
```

The tables from the stored aggregates (any OS, standard library, seconds); `make_tables.py` reads them from
`out/agg/main/`:

```
mkdir -p out/agg/main && cp results/AGG.json.gz results/PAIRED.json.gz out/agg/main/
python3 src/make_tables.py main       # out/agg/main/RESULTS_TABLE.md
```

Full re-run (Linux, gcc; about 25 minutes with 3 worker processes; output in `out/`, or
`$EBAR_RUNS/failure_safe_simulation`):

```
python3 src/selfcheck.py              # about 4 min: generator, held-out path and study path at p = 0
python3 src/run_study.py --tag main   # 94,080 runs, about 21 min
python3 src/analyze.py --tag main     # out/agg/main/AGG.json.gz, AGG.csv, PAIRED.json.gz
python3 src/make_tables.py main       # out/agg/main/RESULTS_TABLE.md
```

The self-check reads `../synthetic`; the core is `../account_code` (`EBAR_SIM_CORE`); a re-run writes `out/agg/main/`
(`AGG.json.gz`, `AGG.csv`, `PAIRED.json.gz`, `RESULTS_TABLE.md`) and `out/raw/main/`.

## Results

From `results/RESULTS_TABLE.md`, section "N = 16, K = 2, mix of faults, p = 0.05" (faults in 5% of the procedures;
means over 40 traces with 95% intervals; six of its 14 policies):

| policy | all admitted % | unsafe / trace | unsafe share | excess>0 traces (max) | return median ms | never returned |
|---|---|---|---|---|---|---|
| P0 | 34.9 [29.9, 40.0] | 0.00 [0.00, 0.00] | 0.000 | 0 (0) | 1313 | 75/101 |
| P1_500 | 63.4 [61.1, 65.7] | 4.40 [3.71, 5.09] | 0.561 | 39 (3) | 500 | 0/314 |
| P1_5000 | 56.9 [54.1, 59.7] | 1.20 [0.92, 1.48] | 0.175 | 24 (2) | 1402 | 1/275 |
| P2 | 62.8 [60.4, 65.2] | 3.42 [2.82, 4.03] | 0.432 | 38 (3) | 16 | 1/318 |
| P3 | 55.1 [50.8, 59.5] | 0.00 [0.00, 0.00] | 0.000 | 0 (0) | 881 | 28/250 |
| ORACLE | 55.7 [51.3, 60.0] | 0.00 [0.00, 0.00] | 0.000 | 0 (0) | 778 | 27/245 |

Columns: *unsafe* is a holding given back while the emulated DU context is still live; *excess* traces have more
than K live DU contexts at one instant; *return* is the time from the failure to the return of the holding, *never
returned* those still held at 42 s. The other sections of the file give the clean-UE admitted share across N and K,
the unsafe releases across N and K, the paired difference to P3 and the cost of waiting for evidence against ORACLE.
`results/AGG.json.gz` holds every metric of every cell, among them the clean-UE admitted share (`adm_clean`), the
share of time refused for capacity (`blocked`), keys on time (`ontime_all`), task records at the end
(`records_end`) and the UE contexts released by the cleanup (`cost`).

With release certificates no live DU context is released in any of the 168 cells. Over the 160 cells with faults the
ratio of the certificates' admission to the reference's has median 1.00 (range 0.84-1.17). When the DU never answers
(F-d alone, same N, K and p) certificates admit 29.0%, the contract without certificates 28.7% and the reference 29.6%.
