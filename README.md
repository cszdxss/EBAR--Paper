# EBAR

EBAR lets an intra-CU handover that a UE needs anyway carry the key refresh that the CU accepted after an Xn
handover, in place of a dedicated intra-cell handover. This repository holds the OpenAirInterface patch, a partial
port to OCUDU, both test beds, the stored files of every run, the simulations, replays of recorded handover
sequences, the models and the host tests, with the scripts that compute every table from the stored data.

## What the evaluated build does

The central unit (CU) allows at most K procedures (refreshes and intra-CU handovers) at a time; each holds a permit.
A key refresh is accepted with a planned start and a deadline and gets a reservation. If an intra-CU handover of the
UE qualifies, that handover carries the refresh: the CU swaps the reservation for the handover's claim and rechecks
the other claims in the same step. Otherwise the CU runs a dedicated intra-cell handover at the planned start. The
new key is confirmed only after the UE has confirmed and the user plane has answered, and the permit comes back only
when the DU reports the release.

Further rules of the build:

- A handover request that cannot carry the refresh moves the UE first, with its current key.
- A request refused only because of other UEs' reservations that have not started is admitted if those reservations
  can be re-planned inside their own windows; otherwise it is refused and nothing changes.
- An outgoing Xn handover can carry a waiting refresh.
- A refresh that fails before authorization is collected and can be offered again.
- A waiting refresh survives an RRC re-establishment.
- The DU applies a release command only to the context that matches both F1AP identifiers.

The patch also takes in three corrections from later upstream tags (the shortMAC-I check of a re-establishment
request, the E1 security keys copied by length, two UE MAC corrections).

`src/oai/README.md` has the rules in full and the switches. It also describes the seven control builds, each the
evaluated build with one check changed or one rule removed.

## Requirements

- Python 3.10 or later; matplotlib and numpy for the figures.
- gcc under Linux for the host tests, the simulations and the replays.
- SPIN 6.5.2, ProVerif 2.05 and CryptoVerif 2.13 for the models.
- First-stack test bed: Linux with Docker and the compose plugin, kernel xfrm support, and NET_ADMIN for the helper
  containers of the IPsec guard. Second stack: Linux with Docker.

The stored first-stack runs were made on Ubuntu 24.04 under WSL2, on an Intel Core i5-12400F (6 cores, 12 threads)
with 28 GB of memory. The radio is emulated (RFsim on the first stack, ZMQ on the second) and everything runs on one
host.

On Windows the run directories give paths of about 230 characters; keep the repository close to the drive root or
enable long paths.

## Recomputing the tables

Every table of the run series comes from the stored logs; no test bed is needed. From the top directory:

```
python -B experiments/stack_directed/analysis/run_all.py    # a few seconds
python -B experiments/stack_variants/analysis/run_all.py    # a few seconds
python -B experiments/stack/analysis/run_all.py             # about 20 minutes; reads the results of the two above
python -B experiments/stack_reest/analysis/run_all.py       # under a minute
python -B experiments/stack_xn/analysis/run_all.py          # seconds
python -B experiments/stack_reoffer/analysis/run_all.py     # seconds
python -B experiments/stack_du_release/analysis/run_all.py  # seconds
python -B experiments/second_stack/analysis/make_s2_summary.py
python -B experiments/simulation/traces/run_all.py --check  # about 30 s
```

Each `run_all.py` rewrites the `results/` of its directory from its stored runs; `make_s2_summary.py` does the same
for the second stack. The last command recomputes the tables of `experiments/simulation/traces/` and
`experiments/simulation/certificates/`, compares them with the stored ones and prints one line per table; it writes
nothing. The other simulations, the replays in `experiments/real_traces/`, the host tests and the models have their
commands in their own READMEs.

## Rebuilding and running

```
sh src/oai/apply.sh                   # OpenAirInterface 2026.w35 with the patch, in src/oai/tree
sh src/oai/build.sh                   # the RAN image ebar-ran
bash experiments/host_tests/run.sh    # about 18 minutes
```

`testbed/oai/README.md` describes the topology and how to start a run. One run takes about 77 s and is enough to
check image, fixture and IPsec guard. For the second stack see `src/ocudu/README.md` and
`testbed/ocudu/README.md`; each model directory has its command in its README.

## The runs on the first stack

All control-plane interfaces of the first-stack test bed (F1-C, E1, Xn, N2) run inside IPsec: ESP in transport mode
with AES-GCM and anti-replay. Keys are generated for each run and not stored, and no RAN process starts before its
security associations are installed. Each run stores:

- `result.json`, the driver's record;
- `ipsec.json`, with the ESP packet counts per security association and the count of SCTP packets outside ESP at the
  two CU-CPs;
- the logs of the CU-CPs, CU-UP, DUs and UEs, the echo probe and the driver's console.

`experiments/stack/README.md` lists the files. The 706 runs, one per line of `testbed/oai/plans/plan.tsv`, are filed
in seven directories (below); `testbed/oai/README.md` says which runs count and why some run labels end in `r`.

## Layout

| Path | Content |
|---|---|
| `src/oai/` | the patch for OpenAirInterface tag 2026.w35 (the evaluated build, RAN and UE), seven control patches, the files that fetch, patch and build the RAN image |
| `src/ocudu/` | the patches and build scripts of the second stack (OCUDU CU and DU, OpenAirInterface UE, Open5GS) |
| `testbed/oai/` | compose fixture and the fixtures derived from it, gNB configuration, IPsec guard, driver, launcher and the plan of the 706 runs; `SCENARIOS.md` describes every scenario, build symbol, fixture and test switch |
| `testbed/ocudu/` | the same for the second stack |
| `experiments/stack/` | 453 runs: the main series (377: one accepted refresh executed in four ways, contention for the permit, a handover that the UE does not complete, failure and settlement, faults of the user-plane answer), a refused refresh offered again (10), the four ways on the build with a 15 s deadline (16), the setup answer of a handover target held back (10), UE2's request unable to take the refresh over (20: in 10 runs it moves UE2 first, in 10 it is held until the dedicated refresh has run), and UE1's handover against UE2's reservation (20: in 10 runs the CU re-plans the reservation, in 10 the test switch turns re-planning off) |
| `experiments/stack_directed/` | 14 runs in which the CU-UP does not update a bearer it was asked to re-establish, 12 on the evaluated build and 2 on the build with the CU-UP's original answer |
| `experiments/stack_variants/` | 79 runs: 49 on the builds without the request check, that return the permit at the time-out, or that key bookings on the F1 identifier, with the runs of the evaluated build under the same fault; 30 on the build that returns the permit on the source's Complete alone and on the evaluated build |
| `experiments/stack_reest/` | 60 runs: UE2's radio link failure forced while its refresh waits, three scenarios, each on the evaluated build and on the build without the requalification after a re-establishment (10 runs per cell) |
| `experiments/stack_du_release/` | 10 runs in which the DU removes a UE context on its own and the CU's later release command finds no context |
| `experiments/stack_xn/` | 70 runs of an outgoing Xn handover of a UE whose refresh waits: taken over, refused early, refused after the planned start, not completed by the UE, a second handover toward the same cell after a refusal, and two cells with the takeover switched off (10 runs per cell) |
| `experiments/stack_reoffer/` | 20 runs of a refresh that fails before authorization and is offered again, with the collection of such a record on and off (10 each) |
| `experiments/second_stack/` | 21 runs of the key change after an Xn handover on OCUDU |
| `experiments/host_tests/` | 24 groups of host tests of the CU's C code and of the DU's release matching, without radio, and the timing of the account; `results/summary.txt` has one line per check (75 lines) |
| `experiments/simulation/` | simulations of the CU's resource account on request traces: `traces/`, `corridor/`, `deadline_share/`, `synthetic/`, `certificates/`, `spread_timer/`; `contrast.py` gives the tables with moving first (`EBAR_MF=0`) or re-planning (`EBAR_MK=0`) turned off |
| `experiments/real_traces/` | recorded handover sequences of public drive-test and deployment data sets: what happens first after an arrival, and the replay of the sequences on the account code and the schemes of `experiments/simulation` |
| `models/` | SPIN, ProVerif and CryptoVerif models, two explicit-state searches, and a bounded exhaustive exploration of the CU's own C code; `models/README.md` lists each directory with its counts |

Each directory has a README with its commands and tables. The plans and tables name each build by its image symbol:
`EVAL` for the evaluated build, and `NO_REQUALIFY`, `SOURCE_COMPLETE_ONLY`, `DEADLINE_15S`, `BOOKINGS_BY_F1_ID`,
`NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT` and `CUUP_ORIGINAL_ANSWER` for the seven controls (`src/oai/README.md`,
Controls). The controls of the Xn takeover and of the collection are switches of the evaluated build.

## Terms

| Term | Meaning |
|---|---|
| refresh | taking the fresh NH into use by a handover inside the gNB; *accepted* once the CU has admitted it with a due time and a deadline |
| o | the origin of all times: on the test bed, the instant the target CU sends the Path Switch Request whose acknowledgement carries the fresh NH; in the simulations, the arrival of the fresh NH |
| due time, deadline d | the planned start of the dedicated refresh; the instant by which the new key must be confirmed |
| permit, K | the CU's account lets at most K procedures (refreshes and intra-CU handovers) execute at once; each holds one permit |
| start credits, C_start | the number of procedures that may start in one time slot |
| reservation, booking, holding, claim | entries of the account: the interval reserved for an accepted refresh; the interval booked for an intra-CU handover; the entry of a procedure that is executing; a claim is any of these, and the claims that cover one instant may not exceed K |
| release evidence | the DU's message that ends a procedure at the DU: a UE Context Release Complete of each DU context the procedure holds, or the last response of the intra-cell exchange; for the contexts of a DU that returns on a new F1 association, its acknowledgement of the full F1 Reset that the CU sends after the F1 Setup |
| takeover mode | the installation of a refresh in which a qualifying handover takes it over and any other handover request moves the UE first (value 7 of the CI command `deadline`, `src/oai/README.md`) |
| ED, WD, MR, WC | four ways to execute one accepted refresh when the UE also needs a handover: dedicated refresh at once, then the handover (ED); dedicated refresh at the due time, then the handover (WD); handover first with the old key, refresh at the destination (MR); the handover carries the refresh (WC) |
| UE2, UE1 | on the test bed, the UE whose key is refreshed and the other UE |
| run id | `<scenario>_<label>_<UTC start>`, the directory of a run in `runs/`; an `r` at the end of the label marks the second run of a plan line (`testbed/oai/README.md`, Which runs count) |
| `q01`–`q24`, `p01`–`p04`, `u01`–`u08` | rounds of the four-mode scenarios `ED_Q`, `WD_Q`, `MR_Q`, `WC_Q` in `experiments/stack`: the main design; with a 45 s pause before each run; with an echo probe every 20 ms |
| `c01`–`c06`, `s01`–`s10`, `l01`–`l10` | in `experiments/stack`: rounds of `ED`, `WD`, `MR`, `WC` (K = 1); the ten runs of each contention, release and failure scenario; `HELD` observed for 65 s |
| `f`, `d`, `t`, `b` labels | the E1 fault runs of `experiments/stack`: without options; with an echo probe every 2 ms; with `--e1-delay-ms` or `--e1-t-ms`; with T_e1 = 2000 ms |
| `a01`–`a10`, `r01`–`r04`, `u01`–`u10`, `m01`–`m10`, `k01`–`k10` | the runs of `RESUBMIT`, the rounds of `LW_*` (an `r` at the start of the label, not the suffix above), the runs of `SETUPLATE`, the runs of `MF7` and of `MF3`, the runs of `MK1` and of `MK0` |
| `c01`, `p01`, `p02` in `experiments/stack_directed` | the runs on the build with the CU-UP's original answer and on the evaluated build |
| `S2N_`, `S1T_`, `S1AB_` | label prefixes of the series `variants`: the build without the request check (`n`: `HELD`, `i`: `NONCOMPLETE`), the build that returns the permit at the time-out (`t`: `HELD`, `i`: `NONCOMPLETE`), the comparison of bookings bound to the UE context with bookings keyed on the F1 identifier (`p` and `b1`: evaluated build, `b0`: `BOOKINGS_BY_F1_ID`, `i`: `NONCOMPLETE` on that build) |
| `f`, `g`, `h` in `experiments/stack_variants` | `NONCOMPLETE` and `GAP` on the build that returns the permit on the source's Complete alone; `GAP` on the evaluated build |
| `z01`–`z10`, `d01`–`d10`, `x01`–`x10`, `y01`–`y10` | the rounds of `experiments/stack_reest` (one run of each of its six cells per round), `experiments/stack_du_release`, `experiments/stack_xn` (one run of each of its seven cells per round) and `experiments/stack_reoffer` (one run of each of its two cells per round) |
| `x01`–`x05` in `experiments/second_stack` | the runs of the second stack |
| `ED_Q` … `WC_Q`, `ED` … `WC`, `LW_ED` … `LW_WC` | the four modes with K = 2 and the configuration queries of UE1; with K = 1, UE1 static; on the build with the 15 s deadline |
| `R1REFUSE`, `R1RETRY`, `R1K2` | contention for the permit: UE2's request to carry the refresh meets UE1's executing handover; not repeated, repeated every 100 ms, with two permits |
| `FALLBACK`, `RESERVED`, `RESERVED2`, `COMPLETING` | no request, the CU executes the refresh at the due time; UE1's request inside UE2's reservation (K = 1, K = 2); UE1 completes a handover before UE2 arrives |
| `NONCOMPLETE`, `NONCOMPLETE2_DELAY`, `HELD`, `HELD2` | UE1 does not complete its handover; the same with two permits and the first tracked Release Complete handled 0.9 s late; the Release Command of UE1's source DU context is not transmitted and the permit stays held, with K = 1 and K = 2 |
| `DROPCONF_*`, `FAILSETTLE`, `RESET` | failure of the refresh: the CU withholds the key confirmation; UE2's DU is paused; the DU is restarted |
| `E1F_<T>`, `E1F_WC_<T>`, T0–T7 | a fault of the CU-UP on the E1 request of UE2's key change (T0 none … T7, `testbed/oai/SCENARIOS.md`), with the refresh executed at the due time or carried by UE2's handover |
| `RESUBMIT`, `GAP`, `SETUPLATE` | a refused refresh offered again at later due times; UE2's handover requested at the time-out of UE1's booking; the setup answer of UE1's handover target held back until after the time-out |
| `MF7`, `MF3` | UE2's request is made unable to take the refresh over (series `no_takeover`): with the refresh in the takeover mode, so that the request moves UE2 first; with the refresh installed without the move, so that UE2's requests are refused until the dedicated refresh has run |
| `MK1`, `MK0` | with one permit, UE1's ordinary handover would overlap UE2's reservation (series `replanning`): with the re-planning of reservations; with the test switch `OAI_EBAR_T_NO_MAKE_ROOM=1` that turns it off |
| `RE_DED`, `RE_RIDE`, `RE_NEAR` | a re-establishment of UE2 while its refresh waits: the refresh then runs as a dedicated refresh; UE2's later request can take it over; the re-establishment falls close to the planned start |
| `DUREL` | UE1's DU removes UE1's context on its own; the CU's release command at the booking's time-out finds no context |
| `XNT_*`, `_C0`, `_C1` | the outgoing Xn handover of UE2 while its refresh waits; `_C0` with the takeover and the vertical derivation at an Xn handover switched off (`OAI_EBAR_XN_TAKEOVER=0`, `OAI_EBAR_XN_VERTICAL_NH=0`), `_C1` with the takeover switched off (`OAI_EBAR_XN_TAKEOVER=0`) |
| `ARMFAIL_REOFFER`, `ARMFAIL_REOFFER_CTRL` | UE2's refresh fails before authorization and is offered again; `_CTRL` with the collection of such a record switched off (`OAI_EBAR_ARMED_FAILURE_FREE=0`) |
| `S2_A`, `S2_B`, `S2_C`, `S2_EC`, `S2_EB` | the scenarios of the second stack (`experiments/second_stack`); unrelated to the prefix `S2N_` and to the policy label `S2` |
| R1–R4 | rules of the account: R1 the recheck of every other accepted procedure at authorization, R2 the settlement is keyed on the captured purpose (in the models: the step captured with the command), not on the current phase, R3 key confirmation does not settle the holding, R4 a task is re-armed only on evidence that no key derived from its NH was sent to the UE (an Xn preparation that ended before the handover command was dispatched) |
| `A1`, `A3` (`ABLATE_A1`, `ABLATE_A3`) | the core with R1 or R3 removed, in the host tests; the model directories use `A1`–`A3` for the removals of R1–R3 and label their further rows themselves (`models/README.md`) |
| `R0`, `R1_tail`, `R2_K1`, `R3_load` | regimes of the trace-driven simulation (`experiments/simulation/traces`), unrelated to R1–R4 |
| `S0`, `S1a`, `S1b`, `S2`–`S4`, `L0`–`L6` | policy labels of the trace bench in `experiments/simulation/traces`: `S0` ED-S, `S1a` and `S1b` further variants of the bench, `S2` TC (the timer with cancel), `S3` RC, the reservation calendar written separately from the account code, `S4` WC; `L0`–`L6` the seven steps of `LADDER` in `bench/schemes.py`, from `S2` (`L0`) to `S3` (`L6`), each adding one change |
| L1–L9 | the rules of the E1 evidence module (`src/oai/README.md`) |
| `L2`, `L3`, `L3S` | values of `OAI_EBAR_R_MODE`, the settlement of claims across F1 associations; unrelated to L1–L9 |
| `c5`, `code 5`, … | a refusal by the account, by the value of `ebar_dl_result` in `nr_ebar_deadline.h`: 5 `DL_CAPACITY`, 6 `DL_BAD_PLAN`, 7 `DL_FROZEN` (due time inside the guard zone), 8 `DL_BUSY`, 10 `DL_BROKEN` |

`src/oai/README.md` explains the prefixes of identifiers, switches and log lines (`mc`, `V720`, `H1`, `R5`, `ROOM`,
`PARTB`, …).

## License

The scripts, models, documentation and data written for this work are under the MIT License (`LICENSE`). The patches in
`src/` and the files copied or extracted from OpenAirInterface, OCUDU and Open5GS keep the license of the project they
come from; the records derived from public data sets in `experiments/real_traces/data/` are under the license of
their data set (CC BY 4.0). `NOTICE.md` lists them with their attribution, and `LICENSES/` holds the texts of those
licenses.
