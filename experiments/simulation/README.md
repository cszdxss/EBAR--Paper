# Simulations

Simulations of the CU's resource account on synthetic request traces. A trace generator draws UEs, keys, handover
requests, service times and faults. An event executor plays them and asks the account, whose C code is compiled into
a shared library and called through `ctypes`. There is no radio and no OpenAirInterface process. Every scheme sees
the true end of each procedure, so what is compared are the admission and execution policies.

| Directory | What it studies |
|---|---|
| `traces/` | EBAR's forms, TC and RC on the same traces in nine regimes; further starts and the immediate refresh ED-S; a burst of fresh NHs; where a refresh is carried by a handover |
| `corridor/` | groups of UEs that enter the CU together and hand over along a corridor of cells (a train or a convoy); the planned start swept below the latest for EBAR and the timer; the waiting time of handover requests |
| `deadline_share/` | WC, TC and ED-S for deadlines from 1.6 to 30 s at four shares of keys with a qualifying request, and its figure |
| `synthetic/` | the waiting modes on held-out traces: a waiting grid, MR and MR-flex, sensitivity to the deadline and the service reserve, reopening and the number of permits |
| `certificates/` | release certificates against CU timers, release at an association drop and a reference, under DU and association faults |
| `account_code/` | the account code (`nr_ebar_deadline.c`, `nr_ebar_deadline.h`) and the re-planning of reservations (`nr_ebar_room.c`, `nr_ebar_room.h`) that the simulations compile |
| `contrast_results/` | WC-SB with re-planning off, and with moving first off as well, against the stored results (`contrast.py`) |
| `spread_timer/` | TC-ST, the timer with spread starts, beside TC and WC-SB: the corridor's centre cell and its planned-start sweep, phase B of the corridor, the nine regimes of random arrivals |

## Account code

Every simulation compiles `account_code/`: the account code of the evaluated build (`openair2/RRC/NR/` of the tree
that `src/oai/apply.sh` creates) with its comments removed. The executor's bridge
(`synthetic/common/executor/bridge.c`) compiles `nr_ebar_room.c` in and calls it through `model_room_admit`.
`certificates/` takes the account code from `$EBAR_SIM_CORE` when that is set. `certificates/`, `corridor/` and
`deadline_share/` raise `EBAR_DL_MAX` / `EBAR_DL_ORD_MAX` in the build directory (1024 / 256 and 128 / 32).

As in the evaluated build (`OAI_EBAR_ARMED_FAILURE_FREE=1`), the bridges set the account's
`collect_unauthorized_failed` after `ebar_dl_init()`: a record whose task failed before its authorization and that
holds nothing is collected at the next installation. The recorded handover sequences of `../real_traces` are replayed
on this account code and these schemes.

## Terms

- A *key* is a fresh {NH, NCC} that arrives at instant $o$ and must be confirmed by the UE by the deadline $d$.
- The *latest authorization* $d-B_{\mathrm{svc}}$ is the last instant at which the refresh may still be started
  (authorized).
- A *qualifying request* is a handover request of the key's UE that may carry the refresh (an intra-CU handover,
  inter-DU or inter-cell). A handover that carries it replaces the dedicated synchronization.
- A *target* is the cell a handover request asks for. It is *satisfied* when the UE ends up there (by its own
  handover, another completion, or an idle position check).
- The *contract* is what the CU commits to for a key it has accepted: the refresh is started and confirmed by $d$,
  or the refresh fails, and its holding comes back only on release evidence.
- A *stop* of the account is the state in which it refuses new claims until release evidence reopens it.
- $K$: number of permits (procedures that may execute at once); $C_{\mathrm{start}}$: start credits per slot;
  $t_{\mathrm{due}}$: planned start of a refresh (the code's due time); $J$: its jitter; $B_{\mathrm{svc}}$: service
  reserve.

| Name | Label | Mode or scheme |
|---|---|---|
| | ED | dedicated refresh at the earliest planned start, $o+40$ ms |
| immediate refresh | ED-S | ED with further starts: the earliest planned start from $o+40$ ms, in 100 ms steps, that the account accepts |
| | WD | wait until the planned start, then a dedicated synchronization |
| EBAR with one planned start | WC | wait; a qualifying handover consumes the refresh, a request that cannot carry it moves the UE first, other UEs' reservations are re-planned to admit a refused handover (both below), otherwise a dedicated synchronization at the planned start (one planned start; the form that ran on the test bed) |
| | WC-S | WC with further starts at admission |
| EBAR with further offers | WC-SB | WC-S, also for a key whose UE is executing a procedure |
| | MR | WD in which a handover request moves the UE first with its current key, then the refresh is requalified; no handover carries the refresh |
| | MR-flex | MR without the rule that the 800 ms movement must end by the current planned start: a movement is admitted when the refresh can be re-reserved at a start between $now+800$ ms plus two guards and $d-B_{\mathrm{svc}}-J$ with all claims feasible (the movement included, the old reservation excluded); the first such start, in 1 ms steps, replaces the reservation together with the movement booking, otherwise the request is refused and retried as after an MR refusal |
| timer without reservation | TC | takes every key and reserves nothing; admits a start on the number of procedures executing and the start credit: starts the refresh at the planned start if a permit and a start credit are free, retries every 10 ms until the latest authorization; a qualifying handover carries the refresh and cancels the timer; each of its procedures frees its permit at its true end in the trace |
| | TC-ST | TC whose start is staggered by arrival order: from the planned start downward in 100 ms steps to $o+40$ ms, the first candidate at which fewer than $K$ timers already set for other keys start within $L+J$ (820 ms) of it, otherwise the planned start; nothing is reserved and the start is admitted by TC's gate (`traces/bench/schemes.py`, `SpreadTimer`) |
| | RC | a second implementation of the reservation design, written separately from the account code and used as a cross-check of it: reserves the start window and holding at $o$, admits every start against its reservations, lets a qualifying handover replace the reservation, moves a UE first and re-plans reservations as WC does |

WC, WC-S, WC-SB and RC apply two rules to handover requests.

*Move first.* If a UE has an accepted refresh and its handover request does not take that refresh over, the UE
moves first with its current key. The move is admitted as an ordinary procedure against every claim of the account,
the UE's own reservation included, and refused if it would end after the refresh's planned start (800 ms envelope).
The refresh keeps its reservation and planned start and is requalified in the new cell once the move's holding has
been settled. The UE may then move again.

*Re-planning.* A reservation claims capacity inside its task's window, not at one instant. When a handover request (a
takeover of the UE's own refresh, a move of a UE whose refresh is pending, or an ordinary handover) is refused only
because of reservations of other UEs' accepted refreshes that have not started, those reservations are re-planned
inside their own windows and the request is admitted in the same step. The plan takes one minimal set of
reservations in order of planned start and moves each to the nearest other start in steps of 100 ms, later at most to
the latest start minus 800 ms (one holding interval), without revisiting a choice; the complete family is checked at
the end. If no plan is found the request is refused and nothing changes. A reservation about to start and the
requesting UE's own reservation are not re-planned. A re-planned task keeps its record, key, context and deadline. In
WC, WC-S and WC-SB the decision is made by `account_code/nr_ebar_room.c`; RC applies the same steps to its
reservations (`traces/bench/schemes.py`, `Reserving.mk_room`).

All stored results use both rules. Two environment variables turn one rule off in every run script:
`EBAR_MF=0` refuses a request that cannot carry the refresh instead of moving the UE, and `EBAR_MK=0` leaves a request
refused when only re-planning would admit it. The identifiers `MF_ON`/`mf_*` and `MK_ON`/`mk_*` in the code and the
result fields belong to these two rules. `contrast.py` puts WC-SB with the rules off next to the stored results and
writes `contrast_results/REPLANNING_OFF.md` and `contrast_results/MOVING_FIRST_OFF.md`. From this directory:

```
(cd corridor && EBAR_MK=0 python3 -B corridor.py A ../off_mk && EBAR_MK=0 python3 -B corridor.py B ../off_mk && python3 -B analyze.py ../off_mk)
(cd traces/comparison/scripts && EBAR_MK=0 WC_SB_OUT=../../../off_mk_ra python3 -B wc_sb_run.py)
python3 -B contrast.py replan off_mk off_mk_ra contrast_results/REPLANNING_OFF.md

(cd corridor && EBAR_MF=0 EBAR_MK=0 python3 -B corridor.py A ../off_both && python3 -B analyze.py ../off_both)
(cd traces/comparison/scripts && EBAR_MF=0 EBAR_MK=0 WC_SB_OUT=../../../off_both_ra python3 -B wc_sb_run.py R0 P10)
python3 -B contrast.py move off_both off_both_ra off_mk off_mk_ra contrast_results/MOVING_FIRST_OFF.md
```

The corridor runs take about 8 (phase A) and 9 (phase B) minutes on one core, the random-arrival runs about a minute
with four worker processes (`CNN_WORKERS`, default 4). Needs Linux and gcc.

*WC-SB without and with re-planning (`contrast_results/REPLANNING_OFF.md`; without -> with, one value where both are
equal). Never authorized: within the request's validity (corridor: 2.4 s; random arrivals: neither authorized nor at
the target). Wait: arrival to authorization, mean / 95th percentile (ms). Re-planned: keys whose reservation was
re-planned.*

| study | cell | keys confirmed | accepted, not confirmed | dedicated | never authorized | delayed | wait mean / p95 | targets | mean confirmation delay | re-planned (keys) |
|---|---|---|---|---|---|---|---|---|---|---|
| corridor | centre (latest start) | 2880 | 0 | 267 -> 226 | 1 -> 0 | 549 -> 291 | 30.9 / 200 -> 8.4 / 100 | 5759 -> 5760 | 11513.8 -> 11500 | 170 |
| corridor | T0 19.3 s (latest start) | 2880 | 0 | 2880 | 3 | 356 | 25.4 / 100 -> 25.4 / 100 | 5757 | 14000.7 | 0 |
| corridor | K 2 (latest start) | 2880 | 0 | 1680 -> 904 | 834 -> 78 | 3756 -> 2875 | 390 / 1600 -> 204.2 / 900 | 4926 -> 5682 | 10813.6 -> 10371.7 | 450 |
| corridor | T0 19.3 s, K 2 (latest start) | 2880 | 0 | 2880 | 50 | 2156 | 145.8 / 800 -> 145.8 / 800 | 5710 | 11405.4 | 0 |
| corridor | K 8 (latest start) | 2880 | 0 | 0 | 0 | 0 | 0 / 0 -> 0 / 0 | 5760 | 11599.2 | 0 |
| corridor | K 16 (latest start) | 2880 | 0 | 0 | 0 | 0 | 0 / 0 -> 0 / 0 | 5760 | 11599.2 | 0 |
| corridor | q 0.8, D 15 s (latest start) | 2880 | 0 | 780 -> 738 | 9 -> 2 | 737 -> 449 | 46.1 / 300 -> 18.4 / 100 | 5751 -> 5758 | 12013.1 -> 12007.8 | 201 |
| corridor | q 0.8, D 25 s (latest start) | 2880 | 0 | 197 -> 196 | 0 | 315 -> 293 | 11 / 100 -> 9.7 / 100 | 5760 | 13785.4 -> 13787.6 | 15 |
| corridor | q 0.8, D 40 s (latest start) | 2880 | 0 | 96 | 0 | 217 | 5.8 / 0 -> 5.8 / 0 | 5760 | 14336.7 | 0 |
| corridor | q 0.5, D 15 s (latest start) | 2880 | 0 | 1606 -> 1555 | 67 -> 30 | 1181 -> 894 | 100 / 700 -> 66.7 / 400 | 5693 -> 5730 | 12846.3 -> 12871.1 | 234 |
| corridor | q 0.5, D 25 s (latest start) | 2880 | 0 | 886 -> 881 | 4 -> 3 | 705 -> 638 | 41.9 / 300 -> 36.4 / 200 | 5756 -> 5757 | 17509 -> 17517.7 | 60 |
| corridor | q 0.5, D 40 s (latest start) | 2880 | 0 | 712 | 0 | 217 | 5.8 / 0 -> 5.8 / 0 | 5760 | 21307.9 | 0 |
| corridor | N 48 (latest start) | 1920 | 0 | 1036 -> 530 | 443 -> 11 | 2300 -> 1491 | 361.2 / 1600 -> 128.3 / 600 | 3397 -> 3829 | 10888.5 -> 10399.4 | 311 |
| corridor | N 12 (latest start) | 2400 | 0 | 0 | 0 | 16 | 0.5 / 0 -> 0.5 / 0 | 4800 | 11603.3 | 0 |
| corridor | S 1 s (latest start) | 2880 | 0 | 981 -> 429 | 192 -> 1 | 2401 -> 1260 | 253.5 / 1300 -> 54.6 / 300 | 5568 -> 5759 | 11712.6 -> 11461.8 | 677 |
| random arrivals | Base, start 1100 ms | 2400 | 0 | 1864 -> 1893 | 6 -> 1 | 933 -> 527 | 230.0 / 900 -> 78.5 / 400 | 2358 -> 2363 | 1197.8 -> 1275.9 | 556 |
| random arrivals | Base, start 2580 ms | 2400 | 0 | 1425 | 0 | 738 | 162.2 / 800 -> 162.2 / 800 | 2364 | 2294.8 | 0 |
| random arrivals | Long-tailed, start 1100 ms | 1950 -> 1882 | 74 -> 86 | 1556 -> 1518 | 228 -> 198 | 959 -> 668 | 223.0 / 1000 -> 92.7 / 500 | 2136 -> 2166 | 1238.8 -> 1302.9 | 367 |
| random arrivals | Long-tailed, start 2580 ms | 1282 | 160 | 802 | 464 | 839 | 111.1 / 600 -> 111.1 / 600 | 1899 | 2233.8 | 0 |
| random arrivals | K=1, start 1100 ms | 1817 -> 1820 | 0 | 1155 -> 1163 | 543 -> 541 | 1341 -> 1336 | 693.7 / 1800 -> 696.0 / 1800 | 1821 -> 1823 | 2052.9 -> 2029.5 | 47 |
| random arrivals | K=1, start 2580 ms | 1531 -> 1553 | 0 | 934 -> 930 | 289 -> 281 | 1348 -> 1321 | 647.6 / 1700 -> 611.4 / 1700 | 2075 -> 2083 | 2199.1 -> 2163.8 | 64 |
| random arrivals | K=4, start 1100 ms | 2400 | 0 | 1930 | 0 | 283 -> 282 | 37.4 / 300 -> 37.4 / 300 | 2364 | 1212.2 | 1 |
| random arrivals | K=4, start 2580 ms | 2400 | 0 | 1438 | 0 | 266 | 33.6 / 300 -> 33.6 / 300 | 2364 | 2259.0 | 0 |
| random arrivals | Key every 400 ms, start 1100 ms | 3568 -> 3559 | 0 | 2425 -> 2401 | 531 -> 405 | 1899 -> 1772 | 590.2 / 1800 -> 504.2 / 1600 | 3044 -> 3170 | 1687.7 -> 1803.4 | 266 |
| random arrivals | Key every 400 ms, start 2580 ms | 3199 -> 3195 | 0 | 2016 -> 2003 | 61 -> 64 | 1572 -> 1515 | 400.8 / 1400 -> 361.5 / 1300 | 3514 -> 3511 | 2044.6 -> 2045.9 | 91 |
| random arrivals | 11% qualifying, start 1100 ms | 2400 | 0 | 2302 -> 2307 | 67 -> 12 | 1317 -> 921 | 477.4 / 1400 -> 297.8 / 1200 | 2297 -> 2352 | 1287.7 -> 1408.0 | 856 |
| random arrivals | 11% qualifying, start 2580 ms | 2400 | 0 | 2230 | 68 | 1254 | 439.0 / 1400 -> 439.0 / 1400 | 2296 | 2707.9 | 0 |
| random arrivals | 5% qualifying, start 1100 ms | 2400 | 0 | 2358 -> 2363 | 77 -> 12 | 1362 -> 975 | 509.8 / 1500 -> 326.2 / 1200 | 2287 -> 2352 | 1296.3 -> 1420.8 | 875 |
| random arrivals | 5% qualifying, start 2580 ms | 2400 | 0 | 2325 | 77 | 1329 | 479.7 / 1500 -> 479.7 / 1500 | 2287 | 2749.7 | 0 |
| random arrivals | D=2.1 s, start 1100 ms | 2400 | 0 | 1864 | 6 | 933 | 230.0 / 900 -> 230.0 / 900 | 2358 | 1197.8 | 0 |
| random arrivals | D=2.1 s, start 1500 ms | 2400 | 0 | 1740 | 2 | 858 | 208.8 / 900 -> 208.8 / 900 | 2362 | 1533.1 | 0 |
| random arrivals | D=1.6 s, start 900 ms | 2400 | 0 | 1960 | 10 | 962 | 240.8 / 900 -> 240.8 / 900 | 2354 | 1031.6 | 0 |

`contrast_results/MOVING_FIRST_OFF.md` gives, for the corridor with q = 0.5 and 0.8 and for two random-arrival
regimes, the requests never authorized with both rules off, with moving first alone and with both rules: 1164, 67 and
30 at q = 0.5, D = 15 s, and up to 2164 per cell with both rules off.

## The timer with spread starts

`spread_timer/spread_timer.py` runs TC-ST beside TC and WC-SB on the traces of `corridor/` and `traces/`:

- `sweep`: the centre cell with K = 4 and 2 and T0 = 11.3 and 19.3 s at the planned starts of the corridor's sweep;
- `phaseB`: the 13 cells of phase B at the latest start and at the start chosen on the training traces;
- `random`: the nine regimes of random arrivals at every start of their grids and at the start chosen on training.

It prints how many TC and WC-SB results equal the stored ones of `corridor/results/` and `traces/comparison/data/`.
Each run writes `OUTDIR/<part>.json`; without OUTDIR it writes `results/<part>.json` and stops if that file exists.
`tables.py` writes `spread_timer/results/SPREAD_TIMER_TABLES.md` from the stored `results/sweep.json`, `phaseB.json`
and `random.json`. From `spread_timer/`:

```
python3 -B spread_timer.py sweep OUTDIR    # about 30 s on two cores; the three runs need Linux and gcc
python3 -B spread_timer.py phaseB OUTDIR   # about 2.5 minutes
python3 -B spread_timer.py random OUTDIR   # about 1.5 minutes
python3 -B tables.py                       # any OS, standard library
```

## Where each result is

[tables] is `python -B traces/run_all.py --tables OUTDIR` (from this directory).

| Result | File | Command |
|---|---|---|
| the corridor at the latest planned start: centre cell and one-factor cells, phases A and B | `corridor/results/CORRIDOR_TABLES.md` (phases A and B, rule (a)), `corridor/results/corridor_cells.csv` | `corridor/summarize.py`; runs `corridor/corridor.py A`, `B`, `analyze.py` |
| the corridor with the planned start swept below the latest | `corridor/results/sweep.csv` | `corridor/sweep.py` |
| random arrivals, each scheme at the setting chosen on the training traces; the nine regimes, long tails, the burst | `traces/comparison/results/COMPARISON_TEXT.md` | [tables] |
| random arrivals, every scheme at the same planned start | `traces/comparison/results/SAME_DUE_TABLE.md`, `COMPARISON_TEXT.md` | [tables] |
| ED, ED-S, WD, MR, MR-flex and WC with few qualifying requests | `traces/candidate_due/results/EDS_TABLES.md`, `COMPARISON_TEXT.md` | `traces/candidate_due/scripts/eds_tables.py`, [tables] |
| WC, TC and ED-S by deadline and share of keys with a qualifying request, and its figure | `deadline_share/results/grid.csv`, `deadline_share/results/sensitivity.png` | `deadline_share/fig_sensitivity.py`; runs `deadline_share/grid.py` |
| the dedicated synchronizations left at the corridor's centre | `corridor/results/CENTRE_DEDICATED.txt` | `corridor/classify_dedicated.py` |
| waiting of handover requests and requests never authorized in the corridor | `corridor/results/waiting.csv`, `CORRIDOR_TABLES.md` | `corridor/waiting.py` |
| WC-SB without re-planning, and without moving first | `contrast_results/REPLANNING_OFF.md`, `contrast_results/MOVING_FIRST_OFF.md` | `contrast.py` (above) |
| TC-ST beside TC and WC-SB | `spread_timer/results/SPREAD_TIMER_TABLES.md` | `spread_timer/tables.py` (above) |
| the waiting modes on held-out traces | `synthetic/` | `synthetic/README.md` |
| release certificates against CU timers | `certificates/results/RESULTS_TABLE.md` | `certificates/README.md` |
| confirmation delay against dedicated synchronizations | `traces/tradeoff_figure/tradeoff.png` | `traces/tradeoff_figure/fig_tradeoff.py` |

## Requirements

The checks and table scripts need Python 3.10 or later and run on any OS; the figure scripts also need matplotlib.
Re-runs need Linux, Python 3.10 or later and gcc (the stored data were made with Python 3.12 and gcc 13 on Ubuntu
24.04).

```
python3 -B traces/run_all.py --check        # every check of traces/ and certificates/, about 30 s
```
