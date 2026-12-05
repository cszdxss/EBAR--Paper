# Corridor scenario

Groups of UEs that enter one CU's area together, as on a train or in a convoy, and then hand over along a corridor
of cells. Each UE arrives by Xn handover with a fresh key and later requests two handovers inside the CU. What is
counted: how many dedicated synchronizations the refreshes need when arrivals come in groups. Policies, runner and
account code are those of `../traces/`, names and rules are in `../README.md`, and the generator is `corridor.py`.

## Scenario

A trace holds groups of N UEs (5, 3 or 1 groups for N = 12, 24 or 48, so 2400, 2880 or 1920 keys on the 40 test
traces). The UEs of a group arrive by Xn handover at instants spread uniformly over S seconds, each with a fresh key
whose deadline is d = o + D. A UE requests a first handover T1 after its arrival and a second one T2 later; T1 and T2
are T0 (1 + 0.1 Z), Z standard normal truncated to [-2, 2]. A request qualifies (stays inside the CU and may carry the
refresh) with probability q. Groups do not overlap in time. Request validity, service times, the 20 training and 40
test seeds and the setting rule are those of `../traces/`. Every policy, K, D, q and T0 sees the same random draws.
K = C_start.

Policies: ED-S, WD, TC, RC, WC and WC-SB, with the two rules of `../README.md` in RC, WC and WC-SB. Two start rules:
(a) the planned start is the latest one, D - 0.5 s - J; (b) it is chosen on the training traces by the setting rule
of `../traces/` from the planned-start grid of `../traces/` that fits, 0.25, 0.5, 0.75 and 1.0 of D - 0.5 s - J, and
the starts 0.5, 1, 2, 3, 5 and 8 s before the latest.

- Phase A: N = 24, S = 5 s, all combinations of T0 = 11.3, 19.3, 30 s, q = 1, 0.8, 0.5, K = 2, 4, 8, 16 and
  D = 15, 25, 40 s; start rule (a). 108 cells.
- Phase B: one parameter at a time around the centre cell N = 24, S = 5 s, T0 = 11.3 s, q = 1, K = 4, D = 15 s;
  start rules (a) and (b). 13 cells.
- Planned-start sweep (`sweep.py`): the centre cell with K = 2 and 4 and T0 = 11.3 and 19.3 s, planned start 0, 0.5,
  1, 2, 3, 5 and 8 s before the latest, for ED-S, TC, TC-U (TC with each key's start drawn uniformly between that
  start and the latest), WC-SB and WC.
- Waiting time (`waiting.py`): distribution of the waiting time of handover requests and the cause of every refusal,
  at the centre cell with q = 1 and 0.5 and in the base regime of `../traces/` at each policy's own setting.

Built with `EBAR_DL_MAX` 128 / `EBAR_DL_ORD_MAX` 32 (`common.big_account`); `results/ROUTE_CHECK.txt` is the output of `check_route.py`.

## Files

| File | Content |
|---|---|
| `corridor.py` | generator, policies, runner and aggregation; phases `smoke`, `A`, `B` |
| `sweep.py` | planned-start sweep -> `results/sweep.json`, `results/sweep.csv`; checks that the latest start reproduces phase A |
| `waiting.py` | waiting-time distribution and refusal causes -> `results/waiting.json`, `results/waiting.csv` |
| `common.py` | imports of the trace bench, the build of the bridge and of the account code with larger tables |
| `analyze.py` | `results/A.json.gz`, `results/B.json.gz` -> `results/corridor_cells.csv` (one row per phase, cell, policy and start rule) |
| `summarize.py` | `results/corridor_cells.csv` -> `results/CORRIDOR_TABLES.md` |
| `check.py` | reduced re-run: four cells, compared value by value with the stored results |
| `check_route.py` | the base regime of `../traces/` through the route of `corridor.py` and through that of `../traces/` |
| `classify_dedicated.py` | the dedicated synchronizations that remain at the centre cell for WC-SB at the latest start, key by key and classified -> `results/CENTRE_DEDICATED.json`, `results/CENTRE_DEDICATED.txt` |
| `results/` | `A.json.gz`, `B.json.gz` (aggregates per cell, policy and start rule, and the training scores of rule (b)), `corridor_cells.csv`, `CORRIDOR_TABLES.md`, `sweep.json`, `sweep.csv`, `waiting.json`, `waiting.csv`, `ROUTE_CHECK.txt`, `CENTRE_DEDICATED.json`, `CENTRE_DEDICATED.txt` |

## Commands

Commands that run cells (`check.py`, `check_route.py`, `classify_dedicated.py` without `--text`, `corridor.py`,
`sweep.py`, `waiting.py`) build the account code and need Linux and gcc. Builds go to `$COORD_BUILD` (default
`/tmp/ebar_corridor_build`). For a quick test run `check.py`: four cells, compared with the stored results.

```
python3 -B check.py              # under a minute; prints one line per cell and policy
python3 -B check_route.py OUTDIR # a few seconds; OUTDIR/ROUTE_CHECK.txt (without OUTDIR: stops, the file is stored in results/)
python3 -B classify_dedicated.py # a few seconds; writes results/CENTRE_DEDICATED.json and .txt (--text: the .txt from the .json)
python3 -B corridor.py A OUTDIR  # about 8 minutes; OUTDIR/A.json.gz (without OUTDIR: results/)
python3 -B corridor.py B OUTDIR  # about 9 minutes; OUTDIR/B.json.gz
python3 -B sweep.py OUTDIR       # about a minute with CNN_WORKERS=2; OUTDIR/sweep.json, sweep.csv
python3 -B waiting.py OUTDIR     # a few seconds; OUTDIR/waiting.json, waiting.csv
python3 -B analyze.py [DIR]      # any OS; corridor_cells.csv from A.json.gz and B.json.gz in DIR (default results/)
python3 -B summarize.py [DIR]    # any OS; CORRIDOR_TABLES.md
```

## Results

| Table | File |
|---|---|
| all 108 cells of phase A, all policies | `results/corridor_cells.csv` (rows `phase` A, `rule` a), `results/CORRIDOR_TABLES.md` |
| the latest planned start in the centre and one-factor cells | `results/CORRIDOR_TABLES.md` (phases A and B, rule (a)), `corridor_cells.csv` |
| starts chosen on the training traces, 13 cells | `results/CORRIDOR_TABLES.md` (phase B, rule (b), with the chosen starts) |
| ED-S's span after a group arrival and the time with all permits held | `corridor_cells.csv` (`grp_span_*`, `grp_sat_*`), `CORRIDOR_TABLES.md` |
| planned-start sweep (TC-U) | `results/sweep.csv` |
| waiting of handover requests and causes of refusal | `results/waiting.csv` |
| the dedicated synchronizations left at the centre | `results/CENTRE_DEDICATED.txt` |
| without re-planning and without moving first | `../contrast_results/` |

`CORRIDOR_TABLES.md` ends with the capacity checks and the rows with accepted keys not confirmed by d.
