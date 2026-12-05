# Trace-driven comparison

EBAR's forms WC, WC-S, WC-SB and ED-S on the account code (`../account_code`), and TC and RC written in Python
(`bench/schemes.py`), all on the same traces. The schemes and the two rules for handover requests (moving first and
re-planning) are defined in `../README.md`.

Each regime has 20 training traces (seeds 8100001-8100020) and 40 test traces (8200001-8200040). A scheme's setting
is chosen on the training traces and evaluated on the test traces. The base regime offers 60 keys for six UEs per
trace. Setting rule: most keys confirmed by $d$ plus satisfied targets, then fewer procedures, then the smaller
setting. Nine regimes and the planned starts 40, 100, 300, ..., 2300 and 2580 ms that fit before the latest
authorization (14 for $D=3.1$ s, 9 for 2.1 s, 6 for 1.6 s) give 113 configurations. Intervals are 95% percentile
intervals of 10,000 bootstrap resamples of whole traces, scaled to totals over 40 traces.

| Directory | Content |
|---|---|
| `bench/` | the runner, regimes and searches, the schemes TC (`NoReservation`), RC (`Reserving`) and the account code (`CoreScheme`), self-checks |
| `comparison/` | the nine regimes: per-trace archives `data/archives/<regime>.json.gz`, `data/wc_s/`, `data/wc_sb/` (with `VALIDATE.txt`: the WC-SB runner against the WC-S records), the emulation of the contract `data/contract_emulation.json`; `results/` |
| `candidate_due/` | ED, ED-S, WD, MR, MR-flex and WC with further starts: `data/per_trace.json`, `data/paired_stats.json`, `data/key_level_R0.json`, `data/totals_*.json`; `results/EDS_TABLES.md` |
| `burst/` | N UEs that arrive by Xn handover at one instant: `data/burst.json.gz` (the tables use N = 12, no further handover, no spread) |
| `carried_refreshes/` | the outcome of every refresh WC accepted, `data/bench_funnel.json` |
| `tradeoff_figure/` | confirmation delay against dedicated synchronizations, keys and targets |

Data keys and regime names:

| Key | Meaning |
|---|---|
| `S2` | TC |
| `S3` with setting `[due, 1]`, `S3s` | RC |
| `S3` with setting `[due, 0]`, `S3n` | RC without further starts |
| `S3wc` | RC with EBAR's handling choices (no retry after the planned start, refusal of a key whose UE is executing a procedure, admission against all claims, failure of a refresh still held at start plus $L$, the record kept after a failure) |
| `S3core` | RC without planning for a busy UE |
| `S4`, `WC` | WC |
| `WCS`, `WC-S`, `S4S` | WC-S |
| `WCSB`, `WC-SB` | WC-SB |
| `S0` | ED-S |
| `S1a`, `S1b`, `L0`-`L6`, `DEC:*` | further variants of the bench |
| `R0` / `R0_bounded` | base regime: bounded service times, $K=C_{\mathrm{start}}=2$, $D=3.1$ s, a key every 600 ms |
| `R1` / `R1_tail` | service times with a long tail |
| `R2_K1`, `K4` | $K=C_{\mathrm{start}}=1$, $=4$ |
| `R3_load` | a key every 400 ms (nine UEs) |
| `P10`, `P04` | the qualification flag of a request kept with probability 0.14535 and 0.06508 (the field `q` of the archives), so that 11% and 5% of the keys have a qualifying request |
| `D2100`, `D1600` | $D=2.1$ s and 1.6 s |

Per-trace fields:

- `timely_keys`: keys confirmed by $d$
- `misses`: why a key was not confirmed (`replaced_by_newer_nh`: a newer key of the same UE replaced it)
- `procedures`, `dedicated`, `rides` (carried by a handover), `satisfied_targets`, `requests_delayed`, `stop`
- `mf_moves`: moves of a UE before its refresh; `mf_refused`: refused moves by reason
- `nv_all`: requests neither authorized nor at their target; `req_wait`: arrival to authorization
- `mk_moves`, `mk_keys_moved`: re-planned reservations and keys
- `mk_admitted_ride`, `mk_admitted_ord`: takeovers and bookings admitted by re-planning
- `mk_refused_ride`, `mk_refused_ord`: refused for capacity and not admitted by re-planning
- `mk_moved_confirmed`, `mk_moved_carried`, `mk_moved_dedicated`: what became of the re-planned keys

Outcomes in `carried_refreshes`: `1` no handover before $d$; `2` a handover only after the latest authorization; `7`
after the refresh was committed or completed; `Qx` request not qualified (including a request that moved the UE
first); `5` validity too short; `6` the account refused the replacement.

A UE whose committed refresh failed gets no further refresh and no ordinary handover, and its FAILED record is never
collected (except a record that failed before its authorization and holds nothing, see `../README.md`; the UE's
later bookings are then admitted like any other). For WC and WC-S the runner refuses a key whose UE is executing a
procedure or has an open key before asking the account; WC-SB admits the key of an executing UE.

## Commands

```
python3 -B run_all.py --check            # every check.py, one line per table; about 30 s
python3 -B run_all.py --tables OUTDIR    # the tables as Markdown and, with matplotlib, the figure
```

Each `check.py` recomputes its tables from the per-trace data and compares every value of its `table_values.json`.
The table scripts write `comparison/results/SAME_DUE_TABLE.md` (the same planned start, eight regimes),
`comparison/results/COMPARISON_TEXT.md` (every comparison table with the counts stated with them) and
`candidate_due/results/EDS_TABLES.md` (ED, ED-S and the waiting modes, with the key-by-key changes of ED-S);
`tradeoff_figure/fig_tradeoff.py` writes `tradeoff.png` and `tradeoff.pdf`. `comparison/scripts/compare_cost.py
[OUTDIR]` (about 2.5 min) rewrites `comparison.json`.

Re-runs (Linux, gcc). They build in `$COORD_BUILD` (default `/tmp/ebar_traces_build`); `bench/run.sh` runs a script
at low priority:

```
bash comparison/scripts/reproduce.sh          # the nine regimes, WC-S, WC-SB, the emulation, the summaries; about 18 min on one core
bash candidate_due/scripts/reproduce.sh       # about 6 min on one core
bash burst/scripts/reproduce.sh               # about 3 min
bash carried_refreshes/scripts/reproduce.sh   # about 9 min on one core for all regimes
cd bench && python3 -B selfcheck_schemes.py   # about 10 s: the bench reproduces the stored totals
```

The `reproduce.sh` scripts rewrite the `data/` and `results/` files of their directory (`candidate_due/` writes its
per-trace data to an OUTDIR, default `candidate_due/scripts/rerun/`). `candidate_due/scripts/run_eds_study.py
--paired` rewrites `candidate_due/data/paired_stats.json` from the stored `per_trace.json` without a re-run.

## Tables

| Table | File |
|---|---|
| the same planned start, all regimes | `comparison/results/SAME_DUE_TABLE.md`, `COMPARISON_TEXT.md` |
| own settings, long tails, the burst | `comparison/results/COMPARISON_TEXT.md` |
| ED, ED-S, WD, MR, MR-flex and WC | `candidate_due/results/EDS_TABLES.md` |
