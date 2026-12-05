# Deadline-by-share grid

WC, TC and the immediate refresh ED-S on the base generator of `../traces/`, for deadlines D = 1.6, 3.1, 5, 10, 20
and 30 s and four shares of keys whose UE has a qualifying request before the latest authorization. Policies,
runner, seeds and setting rule are those of `../traces/`; names and rules in `../README.md`.

## Set-up

The generator is that of the base regime of `../traces/`: a key every 600 ms, 60 keys per trace, K = C_start = 2,
B_svc = 500 ms, bounded service times, 20 training and 40 test traces. The deadline is d = o + D and the latest
authorization o + D - 500 ms. The number of UEs grows with D, n_ue = max(6, ceil((D + 500) / 600)) (6, 6, 10, 18, 35
and 51 UEs), so that a UE's next key arrives after its current deadline; the key and request rates of the cell stay
the same. Built with `EBAR_DL_MAX` 128 / `EBAR_DL_ORD_MAX` 32.

The four share settings thin the qualification flag of the requests as `run_study.thin` of `../traces/` does: each
qualifying request keeps its flag with probability q.

| Setting | q | Share at D = 3.1 s |
|---|---|---|
| base | 1 | 59% |
| S30 | 0.46713 (`run_study.thin_q(0.30)` on the training traces) | 30% |
| P10 | 0.14535 (as in the regime P10 of `../traces/`) | 11% |
| P04 | 0.06508 (as in the regime P04 of `../traces/`) | 5% |

Planned starts: the grid of `../traces/` where start + J <= D - 500 ms, plus 0.25, 0.5, 0.75 and 1.0 of D - 500 ms -
J. Each cell is reported twice: with the planned start of WC and of TC chosen on the training traces ("tuned"), and
with the latest start D - 500 ms - J ("latest"). ED-S has no planned start and appears under both.

## Files and commands

| File | Content |
|---|---|
| `grid.py` | generator settings, build, runs and tables |
| `fig_sensitivity.py` | the figure from `results/grid.csv` (needs matplotlib) |
| `results/grid.csv` | one row per deadline (`wait_s`), share setting, start choice (`due_choice`) and policy: share, number of UEs, planned start (`due_ms`), keys offered / accepted / confirmed by d / refused at o / accepted and not confirmed, dedicated synchronizations, satisfied targets, refreshes carried by a handover, procedures, mean and 95th percentile of the key delay |
| `results/GRID.md` | WC's and TC's saving against ED-S and WC's mean key delay per cell |
| `results/GRID_CHECK.txt` | WC at 1100 ms for D = 3.1 s; for base, P10 and P04 these are the WC rows of the regimes R0, P10 and P04 of `../traces/` at the same planned start |
| `results/sensitivity.png`, `.pdf` | the figure |

```
python3 -B grid.py [OUTDIR]                       # Linux, gcc; about 2 minutes; default OUTDIR results/
python -B grid.py --md [DIR]                      # any OS; GRID.md from DIR/grid.csv
python3 -B fig_sensitivity.py [grid.csv [OUTDIR]] # any OS; default results/grid.csv and results/
```

Builds go to `$COORD_BUILD` (default `/tmp/ebar_deadline_share_build`).

## Results

| Result | File |
|---|---|
| the figure of WC's saving by deadline at the four shares | `results/sensitivity.png`, `results/sensitivity.pdf` (from `results/grid.csv` by `fig_sensitivity.py`) |
| WC's saving and mean delay at the 59% level, TC at the latest start | `results/grid.csv`, `results/GRID.md` |
