# Recorded handover sequences

Public drive-test and deployment data in place of the synthetic mobility of `../simulation`, used for two questions.
First, once a UE has arrived at a CU by a handover from another CU, what comes first within the wait a refresh allows:
a handover inside the CU, a handover out of the CU, or nothing? Second, with these sequences instead of the synthetic
ones, how many dedicated synchronizations do the schemes of `../simulation` execute and how many keys do they confirm
by the deadline? For the second, the sequences are replayed on the account code, re-planning module and schemes of
`../simulation`.

## Data sets

| Name | Content used | Reference | Licence | Here |
|---|---|---|---|---|
| Vienna 4G/5G Drive-Test Dataset (TU Wien), version 1.0.5 | handset LTE log of three operators (about 2 Hz, cell and eNB identity), estimated cell positions | Zenodo, doi:10.5281/zenodo.21372657 (all versions: doi:10.5281/zenodo.18322065); W. Wiedner et al., "The Vienna 4G/5G Drive-Test Dataset", arXiv:2603.02638 | CC BY 4.0 | derived records |
| DoNext (TU Dortmund) | cell logs of phones in vehicles and of a modem on the H-Bahn suspension railway | TUDOdata, doi:10.17877/TUDODATA-2026-T6MYPO; H. Schippers, M. Geis, S. Böcker, C. Wietfeld, "DoNext: An Open-Access Measurement Dataset for Machine Learning-Driven 5G Mobile Network Analysis", IEEE TMLCN 3:585-604, 2025 | CC BY 4.0 | derived records |
| UCC 5G: Beyond Throughput, The Next Generation | driving and static logs, LTE anchor cell of 5G NSA, 1 s | github.com/uccmisl/5Gdataset; D. Raca, D. Leahy, C.J. Sreenan, J.J. Quinlan, ACM MMSys 2020, doi:10.1145/3339825.3394938 | GPL-3.0 (the repository's licence) | statistics only |
| SIGCOMM 2022 artifact, "Vivisecting Mobility Management in 5G Cellular Networks" | three labelled files with LTE handovers marked intra-eNB or inter-eNB at signalling instants (Minneapolis driving loops, a cloud-gaming drive, a walking loop) | github.com/SIGCOMM22-5GMobility/artifact; A. Hassan et al., ACM SIGCOMM 2022, doi:10.1145/3544216.3544217 | none stated | statistics only |
| OpenIreland: Mobility Dataset from a 7.2 O-RAN deployment | handover event files of one CU with four cells on four DUs, several UEs on one clock | Mendeley Data, doi:10.17632/khxgr6m8wz.1; M. Dzaferagic, M. Ruffini, 2024 | CC BY 4.0 | derived event list |

Derived records are the records defined below, computed by `derive/derive.py` and redistributed under the data set's
licence (CC BY 4.0, with the attribution above). For UCC 5G and SIGCOMM 2022 only the result tables are stored;
`derive/download.sh` and `derive/derive.py` rebuild their records from the public sources. `data/units.csv` lists the
units of every data set with their run and arrival counts, those of UCC 5G and SIGCOMM 2022 by number per class,
without file or run names.

All five are LTE (in 5G NSA the LTE anchor). None says which sites share a CU or whether a change between sites was
an X2/Xn or an S1/N2 handover, and apart from the SIGCOMM 2022 files the time of a change is known only to the
sampling step. OpenIreland is a four-cell testbed in which the experimenters set the UEs' movements.

## Definitions

A site is an eNB (the upper 20 bits of the cell identity; in the SIGCOMM 2022 files the measurement tool's label). A
CU holds N sites, N in {1, 3, 7, 19}; N = 1 is a gNB of one site. For N > 1, per data set and operator, the sites form
a graph with an edge for every observed change between two sites, weighted by the number of changes; the site with the
most changes starts a CU and the neighbour with the most changes toward the CU joins it, until the CU has N sites or
no unassigned neighbour is left. Five further partitions start from the sites in a random order and give the range
of each share (`results/q1/CU_MAPS.md`).

Every change between two sites of different CUs is an arrival at instant o. Its record holds, relative to o, the
instants of the following changes inside the CU, the instant of the next change to another CU (the UE leaves), and
the end of the observation. Variant `logged` keeps the changes as logged; variant `noreturns` drops every return
A -> B -> A within 5 s. Traces are split at gaps (10 s; DoNext vehicles 30 s, DoNext railway 20 s) and at 2G/3G rows.

Counted is what happens first within W = D - 0.5 s (D in {3.1, 10, 15, 30} s): a handover inside the CU, the UE
leaves, or nothing. An observation shorter than W without an event is left out, and a record is used for W only if the
sampling steps before the arrival and before the first event are at most W/3. Intervals resample the largest unit a
data set identifies: Vienna operator-day, DoNext vehicle recording, DoNext railway device-day, UCC 5G file, SIGCOMM
2022 run.

## The replay

A cell of the grid is a data set and class (Vienna LTE vehicle, DoNext vehicle and railway, UCC 5G vehicle, SIGCOMM
2022 vehicle and pedestrian), N, a variant, D in {3.1, 15, 30} s and K = C_start in {2, 4}. Keys, service times and
background load are those of the base regime of `../simulation/traces` (60 keys per trace). Every key has its own UE,
whose mobility is a record drawn with replacement from the cell's records; a record whose observation ends before d
without the UE leaving is not drawn. Handovers inside the CU are requests that may carry the refresh. At the record's
leave instant the UE requests an outgoing handover, admitted like any procedure and retried within its validity.

Records are split by unit into a training half and an evaluation half. The planned start is the latest (D - 520 ms) or
the one chosen on 20 training traces. Every cell is evaluated on 40 test traces (2,400 keys). Stage `A` holds the cells
with N = 1, 7, 19, stage `B` those with N = 3.

Schemes (defined in `../simulation/README.md`): ED-S, TC, TC-ST (the timer with starts spread by arrival order), WC
and WC-SB. Configurations, the identifiers of the result files:

- `on`: the evaluated configuration. An outgoing handover takes a waiting refresh over: for WC and WC-SB it is
  authorized against the account without re-planning and confirms the key when it completes; a refused takeover is
  retried. For the timers it carries the open key when the instantaneous gate admits it.
- `first`: the same with the takeover by an outgoing handover switched off. The outgoing handover is refused while the
  refresh waits and goes once the refresh has run (ED-S, WC, WC-SB).
- `off`: the timers with the takeover switched off. The outgoing handover goes at once and the UE leaves without the
  refresh (TC, TC-ST).

OpenIreland has one CU, so arrivals are assumed: every 40 s, the UEs that hand over both before and after that instant
count as a group that has just arrived, and their recorded handovers between the DUs follow. The corridor scenario of
`../simulation/corridor` runs on these groups as recorded, and again shuffled: each UE gets a sequence drawn from all
UE sequences of the same half of the files (`results/OPENIRELAND_TABLES.md`).

## Files

| Path | Content |
|---|---|
| `derive/download.sh` | fetches the five data sets into a directory DATA (about 1.4 GB) |
| `derive/sources.py`, `derive/derive.py` | readers and cleaning; CU maps, records, units, the OpenIreland event list, the statistics of what happens first |
| `derive/report.py` | `results/q1/Q1_SHARES.md`, `Q1_TIMES.md`, `CU_MAPS.md` |
| `data/records/` | `records_<dataset>_<class>_N<N>[_noreturns].jsonl.gz` for Vienna LTE and DoNext; fields: `inside` and `leave` as [offset s, sampling step s], `end`, `step_arrival`, `unit`, `trace`, `o_abs`, sites |
| `data/units.csv`, `data/openireland_events.csv` | units of every data set (UCC 5G and SIGCOMM 2022: `unit 1`, `unit 2`, ... per class, in name order); the OpenIreland handovers (file, instant ms, UE, target cell) |
| `replay/replay.py`, `replay_additions.c` | the runner with the outgoing handover, records, halves, the summary of a run |
| `replay/run_replay.py` | the grid -> `results/data/replay_<config>_<stage>.json` |
| `replay/start_sweep.py` | Vienna, vehicle, as logged, N 1 and 7: every planned start of a fixed grid -> `results/data/start_sweep.json`, `results/START_SWEEP_TABLES.md` |
| `replay/openireland.py` | -> `results/data/openireland.json`, `results/OPENIRELAND_TABLES.md` |
| `replay/make_tables.py`, `replay/digest.py` | `results/REPLAY_TABLES.md`; `results/REPLAY_DIGEST.md` and the cells behind its counts, `results/REPLAY_DIGEST_CELLS.md` |
| `replay/selftest.py` | hand-made records with outcomes stated in advance, the record tables, the sides of the units, determinism |
| `results/q1/` | `q1_shares.csv` (one row per data set, operator, class, N, D and variant), `q1_times.json`, `q1_totals.json`, `cu_maps.json` and the three tables |

Result fields of a scheme row (`results/data/replay_*.json`): `confirmed`, `dedicated`, `carried` (inside the CU),
`carried_out` (by the outgoing handover), `ended_by_leaving`, `not_confirmed_out_expired`, `refused_at_o`,
`accepted_not_confirmed`, `delayed`, `never` (not authorized within the validity), the same with prefixes `in_` and
`out_` for the requests inside the CU and the outgoing ones, `mean_conf_ms`, `p95_conf_ms`, and the account checks
`ms_above_K`, `slots_over_C`, `overlap`, `stop`. Scheme keys are `<scheme>|latest` and `<scheme>|trained`.

## Commands

`selftest.py`, `run_replay.py`, `start_sweep.py` and `openireland.py` without `--tables`, and `run_all.sh` build the
account code and need Linux, Python 3.10 or later and gcc. The table steps and `derive/` need only Python 3.10 or
later, on any OS. From `replay/`:

```
python3 -B selftest.py                        # about 20 s; prints one line per check
python3 -B make_tables.py                     # REPLAY_TABLES.md from the stored results, seconds
python3 -B start_sweep.py --tables            # START_SWEEP_TABLES.md
python3 -B openireland.py --tables            # OPENIRELAND_TABLES.md
python3 -B digest.py                          # REPLAY_DIGEST.md, REPLAY_DIGEST_CELLS.md
python3 -B run_replay.py --config on --stage A --only vienna_lte,vehicle,7,logged,15000,2 --out /tmp/r   # one cell, 20-30 s
bash run_all.sh                               # every step from the records; the grid takes most of the time
```

The replay builds its bridge in `$COORD_BUILD` (default `/tmp/ebar_replay_build`). `run_all.sh` and the UCC 5G and
SIGCOMM 2022 cells need their records; from `experiments/real_traces/`:

```
bash derive/download.sh DATA
python3 -I derive/derive.py DATA              # about 2 minutes; rewrites data/ and results/q1/
python3 -I derive/report.py
```

`derive.py` reproduces the stored record files, `units.csv`, the OpenIreland event list and the statistics of
`results/q1/`. It also adds the UCC 5G and SIGCOMM 2022 records to `data/records/`, with `units_referenced.csv`
naming their units; the replay takes the halves of the UCC 5G units from that file. `derive.py DATA OUT` writes into
another directory.

## Results

| File | Content |
|---|---|
| `results/q1/Q1_SHARES.md` | what happens first after an arrival, per data set, operator, class, N, D and variant, with intervals and the range over the partitions |
| `results/q1/Q1_TIMES.md` | quantiles of the time from the arrival to the first handover inside the CU and to leaving |
| `results/q1/CU_MAPS.md` | the CU partitions and the share of changes inside a CU |
| `results/REPLAY_TABLES.md` | every cell of the replay in the three configurations |
| `results/REPLAY_DIGEST.md` | counts over all cells: WC against ED-S, WC against TC, TC-ST against TC, WC-SB against WC, the start sweep, requests and outgoing handovers, the evaluated configuration against the takeover switched off, OpenIreland |
| `results/START_SWEEP_TABLES.md` | every start of the sweep |
| `results/OPENIRELAND_TABLES.md` | the corridor scenario on the OpenIreland groups |
