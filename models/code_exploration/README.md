# Bounded exhaustive exploration of the CU's EBAR code

These programs drive the CU's own C code through every order of the inputs it can receive, up to stated bounds, and
check invariants after every step. Every state reached is stored exactly, so within its bounds the search is
complete. A rule row is a configuration with every rule of the evaluated build on and the environment its definition
lists. A control row is the same configuration with one rule, correction or check removed, and is named by what it
removes.

## What is explored

Four explorers drive the modules of the patched OpenAirInterface tree (`openair2/RRC/NR/` of the tree that
`src/oai/apply.sh` writes):

| Explorer | Code it drives | What the explorer itself does |
|---|---|---|
| `explore_room.c` | the account core `nr_ebar_deadline.c`, including its collection clause; the re-planning module `nr_ebar_room.c`; `ebar_sc_accept()` of `nr_ebar_sc_exchange.h`; `ebar_dl_xn_rollback_permitted()` of `nr_ebar_deadline_rollback_gate.h` | plays the OAI adapter (`nr_ebar_deadline_oai.c`): the UE's own move while its refresh waits, the calls of re-planning, the re-establishment window, the outgoing Xn handover that takes the refresh over with its re-arm, and the collection at the tick; and the network around the CU |
| `e1_explore.c` | the E1 evidence module `nr_ebar_e1_evidence.c` | plays the glue `nr_ebar_e1x4_glue.c` and the CU-UP |
| `rs_explore.c` | the release table `ebar_rs_*` of `nr_ebar_release_state.h` | plays the CU's senders and the DU |
| `pt_explore.c` | the target-context table `ebar_pt_*` and the release table of `nr_ebar_release_state.h`; the ordinary booking of `nr_ebar_deadline.c` | transcribes the adapter's target-context functions and plays the two DUs |

`build.sh` copies the modules from the tree and compiles them unmodified. A removal compiles a copy edited in one
place (`make_arms.py`, `make_room_arms.py`, `make_collect_arms.py`; diffs in `arms.json`, `arms_room.json`,
`arms_collect.json`).

The adapter (`nr_ebar_deadline_oai.c`, `rrc_gNB.c` and the E1 glue) is transcribed by hand in the explorers, not
compiled; comments in the explorers name the functions they follow. The transcription covers:

- the order in which the adapter calls the modules;
- the decide-then-commit pair of re-planning and its call sites;
- the same-cell settlement decision that R2 protects;
- the handling of an Xn answer by its own preparation;
- the ending of a preparation at a re-establishment before the commit point, and the re-arm (`xn_rearm()`, which
  calls the compiled `ebar_dl_rollback_opportunity`, `ebar_dl_rollback_unarm`, `ebar_dl_install` and
  `ebar_dl_invalidate`);
- the pair set of a material and its test;
- the expiry scan before every call of the core;
- the collection at the tick (the collection's clause itself is compiled).

The adapter's `qualification_check()` is taken as passing; a faulty UE may instead fail it. The F1 identity
registry, the claim registry (`nr_ebar_r_claims.c`) and the cookie registry are not driven; the booking's cookie is
one flag consumed once. The account runs in exact capacity mode.

Every explore_room row runs with the collection on (`--b2 1`). The harness sets the core's cell field
`collect_unauthorized_failed`, and every offer and every tick evaluate the compiled clause; it finds nothing to
collect until a record fails before its authorization. The Xn takeover (`--b1 1`) is set where a configuration has
Xn rides, since with it the harness also offers the takeover's events. The window (`--reest 1`) is set only in the
configurations defined with it.

Reductions (each explained in a comment in `explore_room.c`):

- a physical release is folded into the release evidence that reports it;
- for UEs without faults, the step-1 command of a dedicated refresh and the successful preparation of an Xn takeover
  are folded into the authorizing step;
- for UEs without faults, the step-2 command response is delivered only in removal A2.

Search bounds: at most two takeovers per refresh, at most two copies of each piece of evidence, at most two moves
per refresh (one with `--mv-max 1`), and the horizon.

## Running

Requirements: Linux, gcc, Python 3.10 or later, the patched tree (`src/oai/apply.sh`), and this package's
`experiments/host_tests/harness/mutate.py` (for removal X2).

```
bash build.sh                    # copies the modules from the tree, writes the arms files, builds into ./build
bash run.sh all                  # every run; or groups (listed in run.sh); or labels: run.sh RN01 F04 XT01
python3 tabulate.py              # results/RESULTS.json and the TABLE_*.txt files
python3 tabulate.py --markdown   # prints the per-configuration tables of this README
```

The tables of this README shorten the violation names of the E1, release-table and target-context runs (`P1`, `RS4`,
`PT1`); `--markdown` prints them in full.

`build.sh` reads the tree from `OAI_TREE` (default `../../src/oai/tree`, where `apply.sh` puts it) and the package
from `EBAR_PKG` (default `../..`), and builds into `WORK` (default `./build`). `run.sh` and `tabulate.py` write into
`OUT`. The default is this directory, where they replace the stored `results/` and `traces/` files; set `OUT` to
another directory to keep them.

Every line of `run.sh` gives the group, the search, the store bound in MB, the program and the configuration of one
row. Groups: `account`, `off`, `selfcheck`, `replan`, `arms`, `window`, `window_controls`, `xn`, `xn_controls`,
`collect`, `collect_controls`, `e1rs`. Searches:

- breadth-first (BFS); a violation gets a shortest trace;
- time-layered (`--layered 1`, or `--layered 2` with the next layer in a file): the same states and transitions,
  visited layer by layer in time. Its traces are rebuilt from parent records in `/tmp` and need not be the shortest.

Run times: the stored explore_room rows add up to about 6.5 hours on one core. The longest is CO06 (about 60
minutes), then RE08, XT03, F11 (about 17 to 18 minutes each). Memory (the store bound is the third field of the
`run.sh` line):

- 416 rows: 3,100 MB;
- 13 rows (B03, F11, MV05, MV08, MV09, MV10, MV11, MV12, RE08, XT03, XT07, XTA5_02, CO06): 10,000 MB, about 12 GB of
  memory needed;
- 4 rows (RN12, F04, F10, RE10): 14,000 MB, a machine with at least 16 GB of memory;
- the E1, release-table and target-context runs: `ulimit -v 6400000`.

| File | Content |
|---|---|
| `results/RESULTS.txt` | per explore_room row a `RESULT` line (configuration, states, transitions, `complete_search`, violation, time), a `ROOMB` line (the Xn takeover, the collection, the second offer, the corrections), a `ROOM` line (calls of re-planning, commits, the re-establishment window, final states with a re-planned refresh confirmed) and a `LAYERS` or `LEVELS` line; one `RESULT` line per E1, release-table and target-context run |
| `results/RESULTS.json` | every run, as read from `RESULTS.txt` |
| `results/TABLE_CONFIGURATIONS.txt` | the configurations of the account with re-planning on and off, and the self-check runs |
| `results/TABLE_ARMS.txt` | every removal of re-planning (c1–c14) and of the account core and the move rule |
| `results/TABLE_REESTABLISHMENT.txt` | the configurations with a re-establishment window and their controls |
| `results/TABLE_TAKEOVER_AND_COLLECTION.txt` | the Xn takeover's and the collection's configurations and their controls |
| `results/TABLE_CONTROLS.txt` | every control row: what it removes, states, transitions, result, trace length |
| `results/TABLE_OTHER.txt` | the E1, release-table and target-context runs |
| `traces/<label>.trace` | the trace of every explore_room row with a violation; the full output of every E1, release-table and target-context run |

In the TABLE files, `faulty`, `takeover by`, `copies`, `isolation` and `checks` are the explorer options `--fault`,
`--rides`, `--dup`, `--iso` and `--checks` written as names; `offers<=tN` is the last offer instant, `mv_arm` the
move removal (0: none). The ROOMB line's `fix` field gives the corrections of the Xn takeover in the order of the
harness switches `--f1-fix`, `--f2-fix`, `--f3-fix`, `--f4-fix`, `--f5-fix`, `--f7-fix`, `--f9-fix`, `--r2-fix`
(1: on); the tables say what each removes. `partb_build=1` in that line means the harness was compiled with
`-DEBAR_PARTB`.

## The account module (`explore_room.c`)

Inputs, in every interleaving:
- offers: refreshes are offered (register and install) at any instant in a window, with every legal due time, a
  stated number of them, or a stated list;
- authorization: the 5 ms timer tick starts a dedicated refresh at its due time; a qualifying F1 or Xn handover may
  take a refresh over (pre-check, then authorize);
- the same-cell exchange: the step-1 response, the keyed command and the step-2 response, all through
  `ebar_sc_accept`;
- evidence: the verified Complete, and release evidence (the step-3 response, the Release Complete of an F1
  takeover, or the retirement Release Complete of a failed record); each may be delivered once or twice, at any
  later instant, or not at all;
- failures: modification failures, including the never-dispatched case; clearing of the UE context; Xn preparation
  failure and failure after the command;
- ordinary handovers of other UEs: booking, cancel and release;
- with `--moves 1`, the UE's own move while its refresh waits;
- with `--reest 1`, an RRC re-establishment of a UE whose refresh waits, followed by its requalification for the
  new DU context;
- with `--b1 1`, the Xn takeover's events: the target's answers, at any later instant, naming their preparation; a
  re-establishment before the commit point; a refused NH take; an N2 handover trigger whose preparation fails; a
  handover request and a test command while the re-install is pending;
- with `--reoffer 1`, a second offer on the material of the first task after its collection;
- time.

UEs without faults act within service bounds: the command in the same step, the Complete within 2 units, release
evidence before the holding ends. Faulty UEs may lose, delay or duplicate anything and may fail.

Moves (`--moves 1`): a UE whose refresh is ARMED may move first. The move is refused if one is pending or if it would
end after the planned start. Otherwise it is booked as an ordinary handover of the UE's own context, blocks the
dedicated start until its booking is released, and is followed by requalification for the new cell
(`relocation_admit`, `relocation_refresh`).

The Xn takeover (`--b1 1`): the checks, the authorization, the NH take and the vertical derivation toward the
target's cell parameters are one step. The commit point is the dispatch of the handover command. An ending before it
(a preparation failure, no answer by the end of the holding, a re-establishment in any cell) re-arms the task through
`xn_rearm()`, with the re-install at the next tick; after it nothing is re-armed. The source DU context stays live
until its Release Complete. The pair set of the material refuses a derivation toward a pair already used.

The collection (`--b2 1`): a record that failed before its authorization is collected once its failure has been
reported. With `--reoffer 1` a second task may be offered on the same NH with the same deadline. `--hold 1` holds the
first task's dispatch (the test switch of the build), so the first task fails ARMED.

Time profiles:
- profile S keeps the orderings of the deployed profile with small integers: slot 2, guard 1, jitter 1, holding 3,
  execution budget 2, last authorization 8 and deadline 10 after the offer; every integer instant is explored;
- profile R uses the deployed values in ms (slot 450, guard 10, jitter 20, holding 800, last authorization 2600,
  deadline 3100, ordinary envelope 800) with a 50 ms step.

Re-planning (`nr_ebar_room.c`): `explore_room` calls `ebar_room_admit()` where the adapter does, after a
`DL_CAPACITY` answer: for an F1 takeover after `ebar_dl_can_authorize`/`ebar_dl_authorize`, for a move or an
ordinary booking after `ebar_dl_ordinary_check`/`ebar_dl_ordinary_book`. Parameters: in profile R the adapter's
`room_prm` (step 100 ms, margin 800 ms, envelope 800 ms, 40 ms after the exposure); in profile S step 1, margin 3,
envelope 3 and 1 after the exposure. `--room 0` switches re-planning off.

The account's state is plain data. Every field of `ebar_dl_cell`, of the records and of the bookings is serialized
with the explorer's own state and compared byte for byte; the self-check build checks the round trip on every state.

## Properties

State invariants are checked after every transition, those of re-planning on every call of re-planning, COLLECT and
REPORT on every collection. Every row checks every invariant (`--checks` 0x3ffffff), except suffix n (0x1fff: none
of RPWIN to SETTLE), suffix nf (0xffef: no FEAS, RPJOINT, RPLATE or later), and the rows beyond the bound J with
PREC not checked (0x3bfffff). The last column says where a property's events exist, and so where it can fail.

| Name | Statement | Can fail in |
|---|---|---|
| CAP | no more procedures are physically live than K | all rows |
| SOUND | every live procedure (refresh, ordinary booking, move) is held in the account | all rows |
| DONE | a refresh recorded DONE has no procedure still live | all rows |
| ONCE | at most one key derived from one NH reaches the UE, counted over every task on that material | all rows |
| FEAS | while the account is open, the worst case of everything it accepted fits K and C (a specification written in the explorer, `feas()`, not the code's own check) | all rows |
| G3 | the account holds exactly the permits granted and not yet released: no holding both held and released, none without authorization, every holding where the explorer expects one | all rows |
| ABSORB | a refresh that reached DONE or FAILED stays so | all rows |
| G1 | after every tick, every accepted refresh past its deadline is confirmed or failed | all rows |
| TERM | at the horizon no record is ARMED or RUNNING | all rows |
| COMPLETE | at the horizon every accepted refresh of a UE without faults is DONE (a refresh whose UE had a window, and the held first task of `--hold`, are left out) | rows with `--complete 1` |
| DEADLOCK | no state before the horizon without an enabled event | all rows |
| PERUE | a UE takes part in at most one physical procedure at a time | rows with moves or a window |
| QUAL | a dedicated refresh starts only on a qualification for the UE's current cell | rows with moves or a window |
| RPWIN | a re-planned start lies in its task's window and later than now + guard | rows where re-planning commits |
| RPWHO | re-planning moves only ARMED records of other UEs that are not about to start and that the CU may start, keeps every other field, drops none, performs the request, and reports exactly what it moved | rows where re-planning is called |
| RPATOM | a call of re-planning that does not commit leaves the account bit-identical | as RPWHO |
| RPJOINT | the committed family passes the core's install check of every ARMED and RUNNING record | as RPWIN |
| RPLATE | at a commit made after a gap, every old and new start is later than the commit + guard | the gap rows (GAP*) |
| RPEND | no dedicated start while a re-establishment requalification is pending | rows with a window |
| PAIR | no key is derived from an NH toward a pair it was already derived for (checked against every derivation from the material) | rows with the Xn takeover |
| COLLECT | a record leaves the account only by a collect kind of the core: DONE and released; never committed; retired; or FAILED, never authorized, holding nothing and with no key of its task sent | all rows (every collection) |
| STALE | no handover command is dispatched for a preparation that the rules have ended | rows with the Xn takeover |
| PREC | a task taken over by an Xn ride that dispatched no key-changing command is never failed after that authorization while the account is open (a context clear is exempt when the takeover is on) | rows with Xn rides |
| REPORT | the collection takes a record that failed before authorization only after its failure was reported | rows with the collection |
| LOST | the code does not fail a task that the rule keeps (a handover request during the pending re-install, a transient reason of the requalification) | rows with the Xn takeover and its re-install |
| SETTLE | the retirement evidence of an Xn ride settles its holding | rows with the Xn takeover |

A re-planned refresh is subject to G1 and COMPLETE like every other refresh. The ROOM line counts final states with a
confirmed re-planned refresh (`final_states_replanned_done`).

## Configurations of the account

### Label legend

A label names one configuration:

- RN, RF: built for re-planning (RN without faults, RF with faults); R05 to R07 are their profile-R counterparts.
- B: UEs without faults. F: faulty UEs. R: profile R. MV: the UE may move while its refresh waits.
- P01: the account module alone, with the second refresh of a UE offered with the material of the first.
- RE: a re-establishment window. XT: the Xn takeover. CO: the collection and a second offer. REA, XTA and COA rows
  are their controls.
- Suffixes: `s` and `t` reduced (fewer due times, or no takeovers), `b` larger; `_off` re-planning (for CO, the
  collection) switched off.

The columns:

- Faulty: the refresh UEs (UE0, UE1, …) and the ordinary handover (booking) subject to faults;
- Takeover by: the handovers that may take a refresh over;
- Copies: copies of each piece of evidence;
- Dues: the number of due times offered (6 is every due time), or the list of due times;
- Moves per refresh: `-` without moves;
- Search: BFS, or layered; for a time-layered search that reached its store bound, the time layer it stopped in and
  the states stored in that layer.

F06 and F05 run with the Xn takeover's events, F12 with the adapter's isolation, reopening and retirement switches
off.

### Results per configuration

| Label | Profile | UEs x refreshes | Ordinary UEs | K | C | Faulty | Takeover by | Copies | Dues | Moves per refresh | COMPLETE | Search | States | Transitions | Exhaustive | Violation | Re-plans committed | Trace |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RN01 | S | 2 x 1 | 0 | 1 | 2 | none | F1 | 1 | 6 | - | yes | layered | 1692950 | 1840543 | yes | none | 60 | - |
| RN01d | S | 2 x 1 | 0 | 1 | 2 | none | F1 | 1 | 2, 3, 4 | - | yes | layered | 214864 | 231279 | yes | none | 0 | - |
| RN02 | S | 2 x 1 | 0 | 1 | 2 | none | F1, Xn | 1 | 6 | - | yes | layered | 12237002 | 13304335 | yes | none | 60 | - |
| RN03 | S | 1 x 1 | 1 | 1 | 2 | none | F1 | 1 | 6 | - | yes | layered | 66416 | 71604 | yes | none | 6 | - |
| RN04 | S | 2 x 1 | 1 | 1 | 2 | none | F1 | 1 | 3 | - | yes | layered | 540264 | 592843 | yes | none | 60 | - |
| RN05 | S | 2 x 1 | 0 | 1 | 2 | none | F1 | 1 | 3 | 2 | yes | layered | 79798416 | 88132063 | yes | none | 1640 | - |
| RN06 | S | 2 x 1 | 0 | 1 | 2 | none | none | 1 | 2, 3, 4 | 2 | yes | layered | 87538 | 95389 | yes | none | 0 | - |
| RN07 | S | 2 x 1 | 0 | 2 | 2 | none | F1 | 1 | 6 | - | yes | layered | 6641356 | 7488987 | yes | none | 0 | - |
| RN08 | S | 2 x 1 | 1 | 2 | 2 | none | F1 | 1 | 3 | - | yes | layered | 1895814 | 2152733 | yes | none | 72 | - |
| RN09 | S | 2 x 1 | 0 | 2 | 2 | none | F1 | 1 | 3 | 1 | yes | layered | 76442540 | 88530903 | yes | none | 32 | - |
| RN10 | S | 3 x 1 | 0 | 2 | 2 | none | F1 | 1 | 3 | - | yes | layered | 80328464 | 92161978 | yes | none | 876 | - |
| RN11 | S | 3 x 1 | 1 | 2 | 2 | none | none | 1 | 2 | - | yes | layered | 623894 | 741563 | yes | none | 60 | - |
| RN12 | S | 3 x 1 | 0 | 2 | 2 | none | none | 1 | 2 | 1 | yes | layered | 72622520 | 92792491 | yes | none | 576 | - |
| RN13 | S | 2 x 1 | 0 | 1 | 1 | none | F1 | 1 | 3 | - | yes | layered | 434844 | 475129 | yes | none | 20 | - |
| RN14 | S | 1 x 1 | 2 | 1 | 2 | none | none | 1 | 6 | - | yes | layered | 70600 | 76125 | yes | none | 44 | - |
| RN15 | S | 2 x 1 | 2 | 2 | 2 | none | none | 1 | 2 | - | yes | layered | 199706 | 228637 | yes | none | 56 | - |
| RF01 | S | 2 x 1 | 0 | 1 | 2 | UE0 | F1 | 1 | 3 | - | no | layered | 679988 | 1145216 | yes | none | 8 | - |
| RF02 | S | 2 x 1 | 0 | 1 | 2 | UE1 | F1 | 1 | 3 | - | yes | layered | 677190 | 1120713 | no | COMPLETE | 8 | `traces/RF02.trace` (27) |
| RF03 | S | 2 x 1 | 0 | 2 | 2 | UE0 | F1 | 1 | 3 | - | yes | layered | 3122932 | 5670017 | yes | none | 0 | - |
| RF04 | S | 1 x 1 | 1 | 1 | 2 | booking | F1 | 1 | 3 | - | yes | layered | 62265 | 67386 | no | COMPLETE | 4 | `traces/RF04.trace` (29) |
| RF05 | S | 2 x 1 | 1 | 2 | 2 | UE0, booking | none | 1 | 2 | - | no | layered | 1619724 | 3460843 | yes | none | 4 | - |
| RF06 | S | 2 x 1 | 0 | 1 | 2 | UE0 | none | 1 | 2 | 1 | no | layered | 3516030 | 7246319 | yes | none | 16 | - |
| RF07 | S | 2 x 1 | 0 | 2 | 2 | UE0 | none | 1 | 2 | 1 | yes | layered | 42521206 | 94580662 | no | COMPLETE | 0 | `traces/RF07.trace` (28) |
| RF08 | S | 1 x 1 | 2 | 1 | 2 | booking | none | 1 | 3 | - | yes | layered | 76200 | 82146 | no | COMPLETE | 40 | `traces/RF08.trace` (29) |
| R05 | R | 2 x 1 | 0 | 1 | 2 | none | none | 1 | 50, 900, 1700 | - | yes | layered | 1263580 | 1281087 | yes | none | 0 | - |
| R06 | R | 1 x 1 | 1 | 1 | 2 | none | F1 | 1 | 50, 900 | - | yes | layered | 1914468 | 1934694 | yes | none | 2 | - |
| R07 | R | 2 x 1 | 0 | 1 | 2 | UE0 | none | 1 | 50, 900 | - | no | layered | 19050344 | 26252489 | yes | none | 0 | - |
| B03 | S | 2 x 2 | 0 | 1 | 2 | none | F1 | 1 | 3 | - | yes | layered, stopped in layer 11 of 24 (35,601,050 states in that layer) | 98062496 | 150655186 | no | none | 12640 | - |
| B03s | S | 2 x 2 | 0 | 1 | 2 | none | F1 | 1 | 2 | - | yes | layered, stopped in layer 10 of 24 (10,940,917 states in that layer) | 29663529 | 43192508 | no | none | 9098 | - |
| B03t | S | 2 x 2 | 0 | 1 | 2 | none | none | 1 | 2 | - | yes | layered | 469506 | 517725 | yes | none | 0 | - |
| B04 | S | 3 x 1 | 0 | 1 | 2 | none | F1 | 1 | 3 | - | yes | layered | 3067430 | 3373192 | yes | none | 228 | - |
| B05s | S | 3 x 1 | 0 | 2 | 2 | none | F1 | 1 | 2 | - | yes | layered | 32012654 | 36897439 | yes | none | 396 | - |
| B05t | S | 3 x 1 | 0 | 2 | 2 | none | F1 | 1 | 1 | - | yes | layered | 289328 | 329260 | yes | none | 0 | - |
| B06 | S | 3 x 1 | 1 | 2 | 2 | none | none | 1 | 3 | - | yes | layered | 8815048 | 10083944 | yes | none | 204 | - |
| B07 | S | 4 x 1 | 0 | 2 | 2 | none | none | 1 | 3 | - | yes | layered | 5034322 | 6182601 | yes | none | 0 | - |
| B08 | S | 4 x 1 | 0 | 3 | 2 | none | none | 1 | 3 | - | yes | layered | 21844498 | 26189001 | yes | none | 0 | - |
| B08s | S | 4 x 1 | 0 | 3 | 2 | none | none | 1 | 2 | - | yes | layered | 3759242 | 4765097 | yes | none | 0 | - |
| F01 | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | F1 | 2 | 2 | - | no | layered | 58439408 | 223130569 | yes | none | 8 | - |
| F01s | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | F1 | 1 | 2 | - | no | layered | 4651548 | 10857161 | yes | none | 8 | - |
| F02 | S | 2 x 1 | 0 | 1 | 2 | UE0 | F1 | 2 | 3 | - | no | layered | 9271206 | 30043154 | yes | none | 8 | - |
| F04 | S | 3 x 1 | 0 | 2 | 2 | UE0 | none | 2 | 3 | - | yes | layered | 86929207 | 304172391 | no | COMPLETE | 0 | `traces/F04.trace` (28) |
| F05 | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | Xn | 2 | 2 | - | no | layered, stopped in layer 2 of 13 (16,647,610 states in that layer) | 24336046 | 106433005 | no | none | 0 | - |
| F05s | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | Xn | 1 | 2 | - | no | layered, stopped in layer 3 of 13 (17,359,500 states in that layer) | 35463836 | 121647136 | no | none | 0 | - |
| F06 | S | 2 x 1 | 0 | 1 | 2 | UE0 | Xn | 2 | 3 | - | no | layered, stopped in layer 6 of 13 (16,478,391 states in that layer) | 41192609 | 134830401 | no | none | 0 | - |
| F07 | S | 1 x 1 | 1 | 1 | 2 | UE0, booking | F1 | 2 | 3 | - | no | layered | 3202351 | 9403825 | yes | none | 4 | - |
| F08 | S | 2 x 1 | 1 | 2 | 2 | UE0, booking | none | 2 | 3 | - | no | layered | 45295998 | 167654132 | yes | none | 4 | - |
| F09 | S | 3 x 1 | 1 | 2 | 2 | UE0, booking | none | 1 | 2 | - | no | layered | 43511358 | 92443496 | yes | none | 94 | - |
| F09s | S | 3 x 1 | 1 | 2 | 2 | UE0, booking | none | 1 | 1 | - | no | layered | 3016586 | 6114171 | yes | none | 40 | - |
| F10 | S | 4 x 1 | 0 | 3 | 2 | UE0 | none | 1 | 2 | - | yes | layered | 77183096 | 167688716 | yes | none | 0 | - |
| F10s | S | 4 x 1 | 0 | 3 | 2 | UE0 | none | 1 | 1 | - | yes | layered | 736803 | 1483682 | yes | none | 0 | - |
| F11 | S | 2 x 2 | 0 | 1 | 2 | UE0 | none | 1 | 2 | - | no | layered, stopped in layer 20 of 24 (37,160,437 states in that layer) | 157156044 | 482015196 | no | none | 0 | - |
| F11s | S | 2 x 2 | 0 | 1 | 2 | UE0 | none | 1 | 1 | - | no | layered | 19035101 | 55318092 | yes | none | 0 | - |
| F12 (isolation off) | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | F1 | 1 | 3 | - | no | layered | 1558996 | 2655209 | yes | none | 8 | - |
| R01 | R | 2 x 1 | 0 | 1 | 2 | none | F1 | 1 | 2 | - | yes | layered | 93321984 | 94802303 | yes | none | 8 | - |
| R01t | R | 2 x 1 | 0 | 1 | 2 | none | none | 1 | 2 | - | yes | layered | 238236 | 247079 | yes | none | 0 | - |
| R02t | R | 2 x 1 | 0 | 1 | 2 | UE0 | none | 1 | 1 | - | no | layered | 455818 | 607533 | yes | none | 0 | - |
| R03t | R | 1 x 1 | 1 | 1 | 2 | UE0, booking | F1 | 1 | 2 | - | no | layered | 33694810 | 40804654 | yes | none | 2 | - |
| R04t | R | 1 x 1 | 0 | 1 | 2 | UE0 | F1 | 2 | 3 | - | no | layered | 7716216 | 15744287 | yes | none | 0 | - |
| P01 | S | 1 x 2 | 0 | 1 | 2 | none | none | 1 | 6 | - | no | layered | 360 | 717 | no | ONCE | 0 | `traces/P01.trace` (17) |
| MV00d | S | 1 x 1 | 0 | 1 | 2 | UE0 | F1 | 2 | 3 | 2 | no | layered | 26363496 | 75384521 | yes | none | 0 | - |
| MV01 | S | 1 x 1 | 0 | 1 | 2 | none | F1 | 1 | 6 | 2 | yes | layered | 736626 | 799735 | yes | none | 0 | - |
| MV02 | S | 1 x 1 | 0 | 2 | 2 | none | F1 | 1 | 6 | 2 | yes | layered | 819574 | 898413 | yes | none | 0 | - |
| MV03 | S | 1 x 1 | 0 | 1 | 2 | UE0 | F1 | 2 | 3 | 2 | no | layered | 57371415 | 165540836 | yes | none | 0 | - |
| MV04 | S | 1 x 1 | 1 | 1 | 2 | none | F1 | 1 | 3 | 2 | yes | layered | 2622608 | 2860249 | yes | none | 12 | - |
| MV05 | S | 1 x 1 | 1 | 1 | 2 | UE0, booking | F1 | 2 | 3 | 2 | no | layered, stopped in layer 9 of 14 (64,635,223 states in that layer) | 159300135 | 515423325 | no | none | 12 | - |
| MV06 | S | 1 x 2 | 0 | 1 | 2 | none | F1 | 1 | 3 | 2 | yes | layered | 105411497 | 112011729 | yes | none | 0 | - |
| MV07b | S | 2 x 1 | 0 | 1 | 2 | none | none | 1 | 2 | 1 | yes | layered | 89454 | 99589 | yes | none | 16 | - |
| MV08 | S | 2 x 1 | 0 | 2 | 2 | none | F1 | 1 | 3 | 2 | yes | layered, stopped in layer 5 of 13 (39,877,273 states in that layer) | 63418643 | 97864568 | no | none | 96 | - |
| MV08s | S | 2 x 1 | 0 | 2 | 2 | none | F1 | 1 | 2 | 1 | yes | layered | 40209720 | 46987907 | yes | none | 16 | - |
| MV09 | S | 2 x 1 | 0 | 1 | 2 | UE0 | F1 | 2 | 2 | 2 | no | layered, stopped in layer 4 of 13 (43,196,342 states in that layer) | 60681548 | 194009876 | no | none | 4305 | - |
| MV10 | S | 2 x 1 | 0 | 2 | 2 | UE0 | F1 | 1 | 3 | 2 | yes | layered, stopped in layer 4 of 13 (40,762,986 states in that layer) | 60686349 | 105989668 | no | none | 144 | - |
| MV11 | S | 2 x 1 | 1 | 2 | 2 | UE0, booking | none | 1 | 2 | 2 | no | layered, stopped in layer 5 of 13 (39,257,768 states in that layer) | 66081863 | 122615553 | no | none | 438 | - |
| MV11s | S | 2 x 1 | 1 | 2 | 2 | UE0, booking | none | 1 | 1 | 1 | no | layered | 13616295 | 28865142 | yes | none | 24 | - |
| MV12 | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | F1 | 1 | 2 | 2 | no | layered, stopped in layer 5 of 13 (44,106,977 states in that layer) | 88374219 | 145757636 | no | none | 2860 | - |
| MV12s | S | 2 x 1 | 0 | 1 | 2 | UE0, UE1 | none | 1 | 1 | 1 | no | layered | 91162 | 191549 | yes | none | 0 | - |
| MVB2f | S | 1 x 1 | 0 | 2 | 2 | UE0 | none | 1 | 6 | 2 | no | layered | 7622710 | 16460119 | yes | none | 0 | - |

Of the 76 configurations, 58 are searched to the end without a violation, 12 stop at the store bound without a violation, and 6 end in a violation. The largest search that ends is MV06, with 105,411,497 states and 112,011,729 transitions.

### Stopped at the store bound

These rows stop at their store bound without a violation. To search one further, raise `--max-mb` in its `run.sh`
line on a machine with more memory.

| Label | Group | Store (MB) | States reached | Layer or level reached | Store it would need |
|---|---|---|---|---|---|
| B03 | account | 10,000 | 98,062,496 | layer 11 | more than 10,000 MB |
| B03s | account | 3,100 | 29,663,529 | layer 10 | about 17 GB of store |
| F05 | account | 3,100 | 24,336,046 | layer 2 | far more than 16 GB |
| F05s | account | 3,100 | 35,463,836 | layer 3 | far more than 16 GB |
| F06 | account | 3,100 | 41,192,609 | layer 6 | far more than 16 GB |
| F11 | account | 10,000 | 157,156,044 | layer 20 | more than 10,000 MB |
| MV05 | account | 10,000 | 159,300,135 | layer 9 | more than 10,000 MB |
| MV08 | account | 10,000 | 63,418,643 | layer 5 | more than 10,000 MB |
| MV09 | account | 10,000 | 60,681,548 | layer 4 | more than 10,000 MB |
| MV10 | account | 10,000 | 60,686,349 | layer 4 | more than 10,000 MB |
| MV11 | account | 10,000 | 66,081,863 | layer 5 | more than 10,000 MB |
| MV12 | account | 10,000 | 88,374,219 | layer 5 | more than 10,000 MB |
| RN12_off | off | 3,100 | 21,336,349 | layer 10 | more than 3,100 MB |
| RA1_c10 | replan | 3,100 | 38,008,053 | layer 8 | more than 3,100 MB |
| RA1_c10n | replan | 3,100 | 38,008,053 | layer 8 | more than 3,100 MB |
| RA1base_c10 | replan | 3,100 | 38,008,053 | layer 8 | more than 3,100 MB |
| RE08_off | window_controls | 3,100 | 39,257,774 | layer 9 | more than 3,100 MB |
| REA1_10 | window_controls | 3,100 | 30,968,172 | layer 10 | more than 3,100 MB |
| REA2_08 | window_controls | 3,100 | 48,746,220 | layer 10 | more than 3,100 MB |
| XT04 | xn | 3,100 | 29,894,930 | layer 5 | more than 3,100 MB |
| XT06 | xn | 3,100 | 32,763,374 | layer 4 | more than 3,100 MB |
| XT07 | xn | 10,000 | 88,583,978 | layer 5 | more than 10,000 MB |
| XT08 | xn | 3,100 | 14,780,827 | BFS level 22 | more than 3,100 MB |
| XT10 | xn | 3,100 | 21,590,406 | BFS level 33 | more than 3,100 MB |
| XT13 | xn | 3,100 | 14,819,266 | BFS level 18 | more than 3,100 MB |
| XT16 | xn | 3,100 | 16,003,678 | layer 5 | more than 3,100 MB |
| XTA5_02 | xn_controls | 10,000 | 156,802,242 | layer 8 | more than 10,000 MB |
| COA2_06 | collect_controls | 3,100 | 18,191,248 | BFS level 22 | more than 3,100 MB |
| COA3_06 | collect_controls | 3,100 | 18,191,248 | BFS level 22 | more than 3,100 MB |
| COA4_06 | collect_controls | 3,100 | 18,191,248 | BFS level 22 | more than 3,100 MB |

### The six configurations that end in a violation

Five end at the boundary of isolation (F04, RF02, RF04, RF07, RF08); P01 drives the account module alone. Trace
lengths in transitions:

- F04 (three UEs, K = 2, UE0 faulty): an overrunning refresh of UE0 stops the account at K = 2, and the refreshes of
  the two UEs without faults are refused (COMPLETE, 28). The time-layered search with a 14,000 MB store reaches the
  violation.
- RF07 (two UEs with moves, K = 2, UE0 faulty): UE0's move overruns its booking, the account stops, and UE1's refresh
  fails (COMPLETE, 28).
- RF04 and RF08 (one UE and one or two ordinary handovers, the booking faulty, K = 1): re-planning admits the faulty
  booking by moving the refresh. The booking overruns, the account stops, and the refresh fails at its new start
  (COMPLETE, 29).
- RF02 (two UEs, K = 1, UE1 faulty): UE1's own dedicated refresh overruns and the account stops (COMPLETE, 27).
  Re-planning takes no part in the trace.
- P01 (the account module alone): after the first refresh is confirmed and its record collected, the module
  registers the second refresh with the same material, which enters a second derivation (ONCE, 17). The evaluated
  build offers a material again only for a refresh that dispatched no key-changing command; COA6 removes that condition (the collection
  before a second offer) and ends in ONCE.

In the traces, `BROKEN` is the watchdog's answer while the account is stopped.

### Re-planning off and self-check

| Label | States with re-planning | Outcome with re-planning | Re-plans committed | States without re-planning | Outcome without re-planning | Trace without re-planning |
|---|---|---|---|---|---|---|
| RN01 | 1692950 | none | 60 | 1605194 | none | - |
| RN01d | 214864 | none | 0 | 214864 | none | - |
| RN02 | 12237002 | none | 60 | 12019790 | none | - |
| RN03 | 66416 | none | 6 | 62331 | none | - |
| RN04 | 540264 | none | 60 | 365192 | none | - |
| RN05 | 79798416 | none | 1640 | 30339506 | none | - |
| RN06 | 87538 | none | 0 | 87538 | none | - |
| RN07 | 6641356 | none | 0 | 6641356 | none | - |
| RN08 | 1895814 | none | 72 | 1790876 | none | - |
| RN09 | 76442540 | none | 32 | 76274444 | none | - |
| RN10 | 80328464 | none | 876 | 77309096 | none | - |
| RN11 | 623894 | none | 60 | 502094 | none | - |
| RN12 | 72622520 | none | 576 | 21336349 | none, stopped at the store bound | - |
| RN13 | 434844 | none | 20 | 408412 | none | - |
| RN14 | 70600 | none | 44 | 60162 | none | - |
| RN15 | 199706 | none | 56 | 118418 | none | - |
| RF01 | 679988 | none | 8 | 614446 | none | - |
| RF02 | 677190 | COMPLETE | 8 | 611932 | COMPLETE | `traces/RF02_off.trace` (27) |
| RF03 | 3122932 | none | 0 | 3122932 | none | - |
| RF04 | 62265 | COMPLETE | 4 | 56222 | COMPLETE | `traces/RF04_off.trace` (29) |
| RF05 | 1619724 | none | 4 | 1196558 | none | - |
| RF06 | 3516030 | none | 16 | 1574532 | none | - |
| RF07 | 42521206 | COMPLETE | 0 | 42521206 | COMPLETE | `traces/RF07_off.trace` (28) |
| RF08 | 76200 | COMPLETE | 40 | 61377 | COMPLETE | `traces/RF08_off.trace` (29) |
| R05 | 1263580 | none | 0 | 1263580 | none | - |
| R06 | 1914468 | none | 2 | 1074988 | none | - |
| R07 | 19050344 | none | 0 | 19050344 | none | - |
| F07 | 3202351 | none | 4 | 2745417 | none | - |
| MV11s | 13616295 | none | 24 | 882920 | none | - |

The self-check build passes SC1 (as RN01), SC2 (as RF06 with an F1 takeover), SC3 (as XT11, the Xn takeover with a
re-establishment window) and SC4 (as CO01, the collection with a second offer).

## Configurations with a re-establishment window

| Label | Configuration | Search | States | Transitions | Exhaustive | Violation | Trace |
|---|---|---|---|---|---|---|---|
| RE01 | 1 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 31324 | 33753 | yes | none | - |
| RE02 | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 13653800 | 14990773 | yes | none | - |
| RE03 | 1 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 207776 | 225233 | yes | none | - |
| RE04 | 2 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 4712406 | 5238969 | yes | none | - |
| RE05 | 2 x 1, 0 ordinary, K=2, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 4750002 | 5436381 | yes | none | - |
| RE06 | 2 x 1, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 1249754 | 1443231 | yes | none | - |
| RE07 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 11842987 | 21946321 | yes | none | - |
| RE08 | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by F1, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 227858620 | 583633749 | yes | none | - |
| RE09 | 1 x 1, 1 ordinary, K=1, faulty UE0, booking, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 3792211 | 7288926 | yes | none | - |
| RE10 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1), collection | layered | 86153590 | 182219571 | yes | none | - |
| RE11 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 3), collection | layered | 17528526 | 32416637 | yes | none | - |
| RE12 | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 2, rwait_max 2), collection | layered | 64445540 | 71382123 | yes | none | - |

Controls (re-planning off, REA1 without the qualification check at the issue, REA2 without the block of the issue
while a re-establishment is pending, REA3 both):

| Label | Removes | Configuration | States | Transitions | Result | Trace |
|---|---|---|---|---|---|---|
| RE01_off | re-planning off | 1 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | 31324 | 33753 | searched to the end, no violation | - |
| RE02_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | 12951230 | 14229317 | searched to the end, no violation | - |
| RE03_off | re-planning off | 1 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1), collection | 192499 | 208808 | searched to the end, no violation | - |
| RE04_off | re-planning off | 2 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | 2826154 | 3136857 | searched to the end, no violation | - |
| RE05_off | re-planning off | 2 x 1, 0 ordinary, K=2, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | 4750002 | 5436381 | searched to the end, no violation | - |
| RE06_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | 644822 | 740575 | searched to the end, no violation | - |
| RE07_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | 11060343 | 20554553 | searched to the end, no violation | - |
| RE08_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by F1, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1), collection | 39257774 | 94398190 | stopped at the store bound (3100 MB), no violation | - |
| RE09_off | re-planning off | 1 x 1, 1 ordinary, K=1, faulty UE0, booking, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection | 3339070 | 6419464 | searched to the end, no violation | - |
| RE10_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1), collection | 35214542 | 74443749 | searched to the end, no violation | - |
| RE11_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 3), collection | 16638714 | 30887049 | searched to the end, no violation | - |
| RE12_off | re-planning off | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 2, rwait_max 2), collection | 61599468 | 68288659 | searched to the end, no violation | - |
| REA1_01 | the qualification check at the issue (--issue-check 0) | 1 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 31324 | 33753 | searched to the end, no violation | - |
| REA1_02 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 13653800 | 14990773 | searched to the end, no violation | - |
| REA1_03 | the qualification check at the issue (--issue-check 0) | 1 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 207776 | 225233 | searched to the end, no violation | - |
| REA1_04 | the qualification check at the issue (--issue-check 0) | 2 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 4712406 | 5238969 | searched to the end, no violation | - |
| REA1_05 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=2, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 4750002 | 5436381 | searched to the end, no violation | - |
| REA1_06 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 1249754 | 1443231 | searched to the end, no violation | - |
| REA1_07 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 11842987 | 21946321 | searched to the end, no violation | - |
| REA1_08 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by F1, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 263614 | 491380 | violation QUAL | `traces/REA1_08.trace` (14) |
| REA1_09 | the qualification check at the issue (--issue-check 0) | 1 x 1, 1 ordinary, K=1, faulty UE0, booking, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 47214 | 75213 | violation QUAL | `traces/REA1_09.trace` (14) |
| REA1_10 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue), collection | 30968172 | 72290156 | stopped at the store bound (3100 MB), no violation | - |
| REA1_11 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 3, no qualification check at the issue), collection | 17528526 | 32416637 | searched to the end, no violation | - |
| REA1_12 | the qualification check at the issue (--issue-check 0) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 2, rwait_max 2, no qualification check at the issue), collection | 64445540 | 71382123 | searched to the end, no violation | - |
| REA2_01 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 1 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 29007 | 31255 | searched to the end, no violation | - |
| REA2_02 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 12015862 | 13191057 | searched to the end, no violation | - |
| REA2_03 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 1 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 191912 | 208095 | searched to the end, no violation | - |
| REA2_04 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 4113104 | 4569323 | searched to the end, no violation | - |
| REA2_05 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=2, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 4017546 | 4603149 | searched to the end, no violation | - |
| REA2_06 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 870762 | 1014647 | searched to the end, no violation | - |
| REA2_07 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 7968022 | 14238105 | searched to the end, no violation | - |
| REA2_08 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by F1, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 48746220 | 121247439 | stopped at the store bound (3100 MB), no violation | - |
| REA2_09 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 1 x 1, 1 ordinary, K=1, faulty UE0, booking, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 2815162 | 5295785 | searched to the end, no violation | - |
| REA2_10 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, a pending re-establishment does not block the issue), collection | 53434486 | 112427218 | searched to the end, no violation | - |
| REA2_11 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 3, a pending re-establishment does not block the issue), collection | 10715736 | 19106003 | searched to the end, no violation | - |
| REA2_12 | the block of the issue while a re-establishment is pending (--re-noblock 1) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 2, rwait_max 2, a pending re-establishment does not block the issue), collection | 46993846 | 51945759 | searched to the end, no violation | - |
| REA3_01 | both: no qualification check at the issue, no block while a re-establishment is pending | 1 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 516 | 636 | violation QUAL+RPEND | `traces/REA3_01.trace` (7) |
| REA3_02 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 6562 | 11958 | violation QUAL+RPEND | `traces/REA3_02.trace` (7) |
| REA3_03 | both: no qualification check at the issue, no block while a re-establishment is pending | 1 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 1303 | 1951 | violation QUAL+RPEND | `traces/REA3_03.trace` (7) |
| REA3_04 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 1 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2577 | 4776 | violation QUAL+RPEND | `traces/REA3_04.trace` (7) |
| REA3_05 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=2, faulty none, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2484 | 3978 | violation QUAL+RPEND | `traces/REA3_05.trace` (7) |
| REA3_06 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 1270 | 2080 | violation QUAL+RPEND | `traces/REA3_06.trace` (7) |
| REA3_07 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2404 | 3950 | violation QUAL+RPEND | `traces/REA3_07.trace` (7) |
| REA3_08 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by F1, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2993 | 4733 | violation QUAL+RPEND | `traces/REA3_08.trace` (7) |
| REA3_09 | both: no qualification check at the issue, no block while a re-establishment is pending | 1 x 1, 1 ordinary, K=1, faulty UE0, booking, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 1661 | 2641 | violation QUAL+RPEND | `traces/REA3_09.trace` (7) |
| REA3_10 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2279 | 3472 | violation QUAL+RPEND | `traces/REA3_10.trace` (7) |
| REA3_11 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 3, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 2417 | 3963 | violation QUAL+RPEND | `traces/REA3_11.trace` (7) |
| REA3_12 | both: no qualification check at the issue, no block while a re-establishment is pending | 2 x 1, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 6, re-establishment window (rs_max 2, rwait_max 2, no qualification check at the issue, a pending re-establishment does not block the issue), collection | 7084 | 12984 | violation QUAL+RPEND | `traces/REA3_12.trace` (7) |

## The Xn takeover

XT14 lets the tick run two steps late (beyond the bound J) with every invariant checked; PREC fails because the
expiry falls outside its bound. XT15 is XT14 with PREC not checked, XT16 is XT15 with two UEs. The Xn takeover with
two UEs, UE0 faulty and two copies of each piece of evidence is configuration F06 (listed with the account); its
controls have the suffix _02. CO06 has the takeover and the collection together. F05_noxn, F05s_noxn and F06_noxn
are F05, F05s and F06 with the Xn takeover off (no `--b1`); there a refused preparation fails the task after its
authorization (PREC).

Within the bound J the rule rows of the Xn takeover and of the collection are 19 configurations, not counting F06.
13 are searched to the end (629 to 752,014,518 states) and 6 stop at the store bound (five at 3,100 MB, one at
10,000 MB; 14,780,827 to 88,583,978 states). None has a violation.

| Label | Configuration | Search | States | Transitions | Exhaustive | Violation | Trace |
|---|---|---|---|---|---|---|---|
| XT01 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | layered | 1922588 | 6005839 | yes | none | - |
| XT03 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, Xn, copies 1, dues 3, Xn takeover, collection | layered | 208722896 | 630289004 | yes | none | - |
| XT04 | 2 x 1, 0 ordinary, K=2, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | layered, stopped in layer 5 of 13 (16,218,992 states in that layer) | 29894930 | 102597395 | no | none | - |
| XT05 | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover, collection | layered | 5602508 | 6092671 | yes | none | - |
| XT06 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 2, Xn takeover, collection | layered, stopped in layer 4 of 13 (15,423,454 states in that layer) | 32763374 | 80938676 | no | none | - |
| XT07 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 2, re-establishment window (rs_max 1, rwait_max 1), Xn takeover, collection | layered, stopped in layer 5 of 13 (54,143,604 states in that layer) | 88583978 | 344589708 | no | none | - |
| XT08 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | BFS | 14780827 | 39836820 | no | none | - |
| XT09 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, Xn, copies 1, dues 3, Xn takeover, collection | BFS | 2077607 | 6364423 | yes | none | - |
| XT10 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | BFS | 21590406 | 62028220 | no | none | - |
| XT11 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), Xn takeover, collection | BFS | 21261330 | 71198933 | yes | none | - |
| XT12 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 1 step(s) late | BFS | 5625649 | 18833701 | yes | none | - |
| XT13 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 1 step(s) late | BFS | 14819266 | 41006018 | no | none | - |
| XT14 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 2 step(s) late | layered | 99519 | 235532 | no | PREC | `traces/XT14.trace` (7) |
| XT15 | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 2 step(s) late | layered | 10266927 | 35835757 | yes | none | - |
| XT16 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 2 step(s) late | layered, stopped in layer 5 of 13 (8,251,626 states in that layer) | 16003678 | 50672906 | no | none | - |

Controls:

| Label | Removes | Configuration | States | Transitions | Result | Trace |
|---|---|---|---|---|---|---|
| XTA10 | the requalification during the pending re-install (--f5-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), Xn takeover, collection, corrections off: --f5-fix 0 | 1312 | 2059 | violation LOST | `traces/XTA10.trace` (6) |
| XTA11 | the retirement that settles the claim (--f13-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | 181 | 231 | violation SETTLE | `traces/XTA11.trace` (4) |
| XTA12 | the expiry scan before every call of the core (--f7-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 1 step(s) late, corrections off: --f7-fix 0 | 10527 | 22683 | violation PREC | `traces/XTA12.trace` (8) |
| XTA12b | the expiry scan before every call of the core (--f7-fix 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, tick 1 step(s) late, corrections off: --f7-fix 0 | 34474 | 73755 | violation PREC | `traces/XTA12b.trace` (8) |
| XTA13 | every correction of the Xn takeover (--present 1) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, corrections off: --f1-fix 0 --f2-fix 0 --f3-fix 0 --f4-fix 0 --f5-fix 0 --f7-fix 0 --f9-fix 0 --r2-fix 0 | 41 | 46 | violation PREC | `traces/XTA13.trace` (3) |
| XTA1_01 | the stage test: re-arm also after the commit point (--b1-arm 1) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover (arm 1), collection | 1744 | 3125 | violation ONCE | `traces/XTA1_01.trace` (6) |
| XTA1_02 | the stage test: re-arm also after the commit point (--b1-arm 1) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, Xn takeover (arm 1), collection | 4775 | 9060 | violation ONCE | `traces/XTA1_02.trace` (6) |
| XTA1_05 | the stage test: re-arm also after the commit point (--b1-arm 1) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover (arm 1), collection | 5602508 | 6092671 | searched to the end, no violation | - |
| XTA2_01 | the pair test (--b1-arm 2) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover (arm 2), collection | 167 | 199 | violation PAIR | `traces/XTA2_01.trace` (4) |
| XTA2_02 | the pair test (--b1-arm 2) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, Xn takeover (arm 2), collection | 360 | 507 | violation PAIR | `traces/XTA2_02.trace` (4) |
| XTA2_05 | the pair test (--b1-arm 2) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover (arm 2), collection | 5602508 | 6092671 | searched to the end, no violation | - |
| XTA3_01 | the holding kept until the source DU's Release Complete: released at the XnAP release (--b1-arm 3) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover (arm 3), collection | 164 | 195 | violation SOUND+DONE | `traces/XTA3_01.trace` (4) |
| XTA3_02 | the holding kept until the source DU's Release Complete: released at the XnAP release (--b1-arm 3) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, Xn takeover (arm 3), collection | 167 | 248 | violation SOUND+DONE | `traces/XTA3_02.trace` (3) |
| XTA3_05 | the holding kept until the source DU's Release Complete: released at the XnAP release (--b1-arm 3) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover (arm 3), collection | 148 | 257 | violation SOUND+DONE | `traces/XTA3_05.trace` (3) |
| XTA4_01 | the admission check at the re-arm (core REARMnoadm) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | 1922588 | 6005839 | searched to the end, no violation | - |
| XTA4_02 | the admission check at the re-arm (core REARMnoadm) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, Xn takeover, collection | 386 | 565 | violation FEAS | `traces/XTA4_02.trace` (4) |
| XTA4_05 | the admission check at the re-arm (core REARMnoadm) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover, collection | 5602508 | 6092671 | searched to the end, no violation | - |
| XTA5_01 | the last authorization instant as the bound of the re-install (--b1-arm 5) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover (arm 5), collection | 1922588 | 6005839 | searched to the end, no violation | - |
| XTA5_02 | the last authorization instant as the bound of the re-install (--b1-arm 5) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, Xn takeover (arm 5), collection | 156802242 | 582614033 | stopped at the store bound (10000 MB), no violation | - |
| XTA5_05 | the last authorization instant as the bound of the re-install (--b1-arm 5) | 2 x 1, 0 ordinary, K=1, faulty none, takeover by Xn, copies 1, dues 6, Xn takeover (arm 5), collection | 5602508 | 6092671 | searched to the end, no violation | - |
| XTA6 | the ending of the preparation at a re-establishment in another cell (--f1-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, corrections off: --f1-fix 0 | 41 | 46 | violation PREC | `traces/XTA6.trace` (3) |
| XTA7 | the handling of an Xn answer only by its own preparation (--f2-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, corrections off: --f2-fix 0 | 618 | 948 | violation STALE | `traces/XTA7.trace` (5) |
| XTA7f | the handling of a token-zero answer while an F1 ride is in flight (--f2-fix 2) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by F1, Xn, copies 1, dues 3, Xn takeover, collection | 754 | 1107 | violation ONCE+STALE | `traces/XTA7f.trace` (5) |
| XTA7m | the handling of a token-zero answer during the UE's own move (--f2-fix 2) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection | 978 | 1565 | violation CAP+SOUND+PERUE+STALE | `traces/XTA7m.trace` (5) |
| XTA8 | the refusal of a restorable NH take after the authorization (--f9-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, corrections off: --f9-fix 0 | 91 | 113 | violation PREC | `traces/XTA8.trace` (4) |
| XTA9 | the task kept while its re-install is pending (--f4-fix 0) | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, corrections off: --f4-fix 0 | 960 | 1650 | violation LOST | `traces/XTA9.trace` (6) |
| XTA9c | the same, with the collection off as well | 1 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, corrections off: --f4-fix 0 | 991 | 1660 | violation ONCE | `traces/XTA9c.trace` (6) |
| F05_noxn | the Xn takeover switched off (no --b1): a refused preparation fails the task after its authorization | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by Xn, copies 2, dues 2, collection | 49 | 54 | violation PREC | `traces/F05_noxn.trace` (3) |
| F05s_noxn | the Xn takeover switched off (no --b1): a refused preparation fails the task after its authorization | 2 x 1, 0 ordinary, K=1, faulty UE0, UE1, takeover by Xn, copies 1, dues 2, collection | 49 | 54 | violation PREC | `traces/F05s_noxn.trace` (3) |
| F06_noxn | the Xn takeover switched off (no --b1): a refused preparation fails the task after its authorization | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 2, dues 3, collection | 61 | 84 | violation PREC | `traces/F06_noxn.trace` (3) |

## The collection and the second offer

| Label | Configuration | Search | States | Transitions | Exhaustive | Violation | Trace |
|---|---|---|---|---|---|---|---|
| CO01 | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | layered | 629 | 670 | yes | none | - |
| CO02 | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | layered | 262805 | 456811 | yes | none | - |
| CO03 | 2 x 2, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 2, collection, second offer | layered | 227717 | 238590 | yes | none | - |
| CO04 | 2 x 2, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 1, collection, second offer | layered | 500351 | 931328 | yes | none | - |
| CO05 | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), collection, second offer | layered | 3156561 | 5646538 | yes | none | - |
| CO06 | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | layered | 752014518 | 2316305005 | yes | none | - |
| CO07 | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 3, collection | BFS | 64968 | 134264 | yes | none | - |

Controls:

| Label | Removes | Configuration | States | Transitions | Result | Trace |
|---|---|---|---|---|---|---|
| CO01_off | the collection off | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, second offer | 192 | 194 | searched to the end, no violation | - |
| CO02_off | the collection off | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, second offer | 96098 | 150001 | searched to the end, no violation | - |
| CO03_off | the collection off | 2 x 2, 0 ordinary, K=1, faulty none, takeover by F1, copies 1, dues 2, second offer | 206032 | 215101 | searched to the end, no violation | - |
| CO04_off | the collection off | 2 x 2, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 1, second offer | 32251 | 66571 | searched to the end, no violation | - |
| CO05_off | the collection off | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, re-establishment window (rs_max 1, rwait_max 1), second offer | 680664 | 1180621 | searched to the end, no violation | - |
| CO06_off | the collection off | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, second offer | 10122220 | 31477912 | searched to the end, no violation | - |
| COA1_01 | the condition 'never authorized' of the collection clause (core COLauth) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | 629 | 670 | searched to the end, no violation | - |
| COA1_02 | the condition 'never authorized' of the collection clause (core COLauth) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | 506 | 699 | violation COLLECT | `traces/COA1_02.trace` (8) |
| COA1_06 | the condition 'never authorized' of the collection clause (core COLauth) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 6084 | 11719 | violation COLLECT | `traces/COA1_06.trace` (8) |
| COA2_01 | the condition 'holds nothing' (core COLheld) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | 629 | 670 | searched to the end, no violation | - |
| COA2_02 | the condition 'holds nothing' (core COLheld) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | 262805 | 456811 | searched to the end, no violation | - |
| COA2_06 | the condition 'holds nothing' (core COLheld) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 18191248 | 53787481 | stopped at the store bound (3100 MB), no violation | - |
| COA3_01 | the condition 'nothing released' (core COLrel) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | 629 | 670 | searched to the end, no violation | - |
| COA3_02 | the condition 'nothing released' (core COLrel) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | 262805 | 456811 | searched to the end, no violation | - |
| COA3_06 | the condition 'nothing released' (core COLrel) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 18191248 | 53787481 | stopped at the store bound (3100 MB), no violation | - |
| COA4_01 | the condition 'not confirmed' (core COLconf) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | 629 | 670 | searched to the end, no violation | - |
| COA4_02 | the condition 'not confirmed' (core COLconf) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | 262805 | 456811 | searched to the end, no violation | - |
| COA4_06 | the condition 'not confirmed' (core COLconf) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 18191248 | 53787481 | stopped at the store bound (3100 MB), no violation | - |
| COA5_01 | the clause reduced to 'FAILED' (the core's own test arm, COLtest) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer | 629 | 670 | searched to the end, no violation | - |
| COA5_02 | the clause reduced to 'FAILED' (the core's own test arm, COLtest) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer | 454 | 669 | violation COLLECT | `traces/COA5_02.trace` (8) |
| COA5_06 | the clause reduced to 'FAILED' (the core's own test arm, COLtest) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 6107 | 12041 | violation COLLECT | `traces/COA5_06.trace` (8) |
| COA6_01 | the collection before a second offer (--reoffer-arm 1) | 1 x 2, 0 ordinary, K=1, faulty none, takeover by none, copies 1, dues 3, collection, second offer before the collection (arm) | 712 | 963 | searched to the end, no violation | - |
| COA6_02 | the collection before a second offer (--reoffer-arm 1) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by F1, copies 1, dues 3, collection, second offer before the collection (arm) | 2071 | 4587 | violation ONCE | `traces/COA6_02.trace` (10) |
| COA6_06 | the collection before a second offer (--reoffer-arm 1) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer before the collection (arm) | 242107 | 646028 | violation ONCE | `traces/COA6_06.trace` (12) |
| COA7 | the pair set kept when the material ends (--f12-fix 0) | 1 x 2, 0 ordinary, K=1, faulty UE0, takeover by Xn, copies 1, dues 3, Xn takeover, collection, second offer | 4850 | 8919 | violation PAIR | `traces/COA7.trace` (7) |
| COA8 | the report of the failure before its collection (--f3-fix 0) | 2 x 1, 0 ordinary, K=1, faulty UE0, takeover by none, copies 1, dues 3, collection, corrections off: --f3-fix 0 | 49 | 71 | violation REPORT | `traces/COA8.trace` (3) |

## Removals of the account core, the move rule and re-planning

### The account core and the move rule

Each removal takes away one rule of the account, one further rule of the SPIN contract model
(`../spin_contract/README.md`) or one condition of the move. The rules:

- R1: at authorization the account rechecks the claims of every other accepted procedure (the holders gate and the
  coverage of the reserved windows);
- R2: settlement is keyed on the captured purpose (in the explorer, the step captured with the command), not on the
  current phase;
- R3: release evidence settles the holding; key confirmation does not.

Suffixes: `nf` FEAS not checked (the same removal violates FEAS first), `b`/`bs` a larger configuration and its
smaller version, `k1` K = 1, `f` a faulty UE. Every removal runs with re-planning on.

| Label | Removal | UEs x refreshes | Ordinary UEs | K | Faulty | Takeover by | Copies | Dues | Moves per refresh | Isolation | COMPLETE | Invariants checked | Search | States | Transitions | Violation | Trace (transitions) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | A1 | 2 x 1 | 0 | 1 | UE0 | F1 | 2 | 3 | - | on | no | all | BFS | 72 | 99 | FEAS | `traces/A1.trace` (3) |
| A1nf | A1 | 2 x 1 | 0 | 1 | UE0 | F1 | 2 | 3 | - | on | no | all but FEAS RPJOINT RPLATE RPEND PAIR COLLECT STALE PREC REPORT LOST SETTLE | BFS | 194 | 275 | CAP | `traces/A1nf.trace` (4) |
| A1c | A1c | 2 x 1 | 0 | 1 | none | F1 | 1 | 3 | - | on | yes | all | BFS | 58 | 85 | FEAS | `traces/A1c.trace` (3) |
| A1cnf | A1c | 2 x 1 | 0 | 1 | none | F1 | 1 | 3 | - | on | yes | all but FEAS RPJOINT RPLATE RPEND PAIR COLLECT STALE PREC REPORT LOST SETTLE | BFS | 119890 | 132517 | COMPLETE | `traces/A1cnf.trace` (30) |
| N1 | N1 | 2 x 1 | 0 | 1 | UE0 | F1 | 2 | 3 | - | on | no | all | BFS | 9271206 | 30043154 | none | - |
| N1bs | N1 | 3 x 1 | 0 | 2 | UE0 | F1 | 1 | 1 | - | on | no | all | BFS | 2217722 | 3998067 | none | - |
| A2 | A2 | 2 x 1 | 0 | 1 | none | none | 2 | 3 | - | on | no | all | BFS | 121 | 154 | SOUND+DONE | `traces/A2.trace` (8) |
| A3 | A3 | 2 x 1 | 0 | 1 | UE0 | F1 | 2 | 3 | - | on | no | all | BFS | 60 | 83 | SOUND+DONE+G3 | `traces/A3.trace` (3) |
| X1 | base | 2 x 1 | 0 | 2 | UE0 | none | 1 | 3 | - | off | yes | all | BFS | 152170 | 333162 | COMPLETE | `traces/X1.trace` (27) |
| X2 | X2 | 2 x 1 | 0 | 2 | UE0 | none | 1 | 3 | - | on | yes | all | BFS | 258100 | 573334 | COMPLETE | `traces/X2.trace` (28) |
| PTO | PTO | 1 x 1 | 1 | 1 | booking | none | 1 | 3 | - | on | no | all | BFS | 421 | 532 | CAP+FEAS | `traces/PTO.trace` (9) |
| PTOnf | PTO | 1 x 1 | 1 | 1 | booking | none | 1 | 3 | - | on | no | all but FEAS RPJOINT RPLATE RPEND PAIR COLLECT STALE PREC REPORT LOST SETTLE | BFS | 421 | 532 | CAP | `traces/PTOnf.trace` (9) |
| N2 | N2 | 2 x 1 | 1 | 1 | UE0, booking | none | 1 | 3 | - | on | no | all | BFS | 672637 | 1385589 | none | - |
| N2b | N2 | 3 x 1 | 1 | 2 | UE0, booking | none | 1 | 2 | - | on | no | all | BFS | 13961 | 22163 | FEAS | `traces/N2b.trace` (11) |
| N2bs | N2 | 3 x 1 | 1 | 2 | UE0, booking | none | 1 | 1 | - | on | no | all | BFS | 3016586 | 6114171 | none | - |
| MVA1 | --mv-arm 1 | 1 x 1 | 0 | 2 | none | none | 1 | 6 | 2 | on | yes | all | BFS | 268731 | 299894 | COMPLETE | `traces/MVA1.trace` (31) |
| MVA1k1 | --mv-arm 1 | 1 x 1 | 0 | 1 | none | none | 1 | 6 | 2 | on | yes | all | layered | 107820 | 117943 | none | - |
| MVA2 | --mv-arm 2 | 1 x 1 | 0 | 2 | none | none | 1 | 6 | 2 | on | yes | all | layered | 107820 | 117943 | none | - |
| MVA2k1 | --mv-arm 2 | 1 x 1 | 0 | 1 | none | none | 1 | 6 | 2 | on | yes | all | layered | 107820 | 117943 | none | - |
| MVA2f | --mv-arm 2 | 1 x 1 | 0 | 2 | UE0 | none | 1 | 6 | 2 | on | no | all | BFS | 4975 | 8545 | QUAL | `traces/MVA2f.trace` (10) |
| MVA2fk1 | --mv-arm 2 | 1 x 1 | 0 | 1 | UE0 | none | 1 | 6 | 2 | on | no | all | layered | 7725393 | 16630723 | none | - |

### Re-planning

Each removal changes one condition of the module (`make_room_arms.py`, diffs in `arms_room.json`) or one setting of
the explorer, and runs on the configurations c1 to c8 (c9 to c14 for RA1 only). Suffix n: the invariants of
re-planning are not checked, only the others. Every run is in `results/TABLE_ARMS.txt` under the label
`<removal>_c<k>[n]`.

| Configuration | What it has |
|---|---|
| c1 | takeover, 2 UEs, K = 1 |
| c2 | ordinary handover of a UE without a refresh |
| c3 | move first, 2 UEs |
| c4 | a faulty UE |
| c5 | 3 UEs, K = 2, one due time |
| c6 | 3 UEs, K = 1 |
| c7 | 2 UEs and an ordinary handover, K = 1 |
| c8 | C = 1 |
| c9 | 3 UEs, K = 2, dues 2, 3, 4 |
| c10 | 3 UEs, K = 2, offers at t0 and t1 |
| c11 | 2 UEs and an ordinary handover, K = 2 |
| c12 | 3 UEs and an ordinary handover, K = 2 |
| c13 | 2 UEs and two ordinary handovers, K = 2 |
| c14 | 3 UEs, K = 2, C = 1 |

| Label | Arm | Configuration | Invariants of re-planning checked | States | Transitions | Exhaustive | Violation | Re-plans committed | Trace (transitions) |
|---|---|---|---|---|---|---|---|---|---|
| GAPa2_c1n | GAPa2 | c1: takeover, 2 UEs, K = 1 | no | 1616798 | 1758661 | yes | none | 60 | - |
| GAPa2_c4n | GAPa2 | c4: a faulty UE | no | 630364 | 1064234 | yes | none | 8 | - |
| GAPa2_c7n | GAPa2 | c7: 2 UEs and an ordinary handover, K = 1 | no | 361456 | 396377 | yes | none | 44 | - |
| GAPa3_c1n | GAPa3 | c1: takeover, 2 UEs, K = 1 | no | 1692950 | 1840543 | yes | none | 60 | - |
| GAPa3_c4n | GAPa3 | c4: a faulty UE | no | 661366 | 1121880 | yes | none | 8 | - |
| GAPa3_c7n | GAPa3 | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| GAPa4_c1n | GAPa4 | c1: takeover, 2 UEs, K = 1 | no | 1692950 | 1840543 | yes | none | 60 | - |
| GAPa4_c4n | GAPa4 | c4: a faulty UE | no | 659070 | 1118504 | yes | none | 8 | - |
| GAPa4_c7n | GAPa4 | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| GAPa_c1 | GAPa | c1: takeover, 2 UEs, K = 1 | yes | 131 | 244 | no | RPLATE | 1 | `traces/GAPa_c1.trace` (3) |
| GAPa_c1n | GAPa | c1: takeover, 2 UEs, K = 1 | no | 1644434 | 1788427 | yes | none | 60 | - |
| GAPa_c2 | GAPa | c2: ordinary handover of a UE without a refresh | yes | 18 | 19 | no | RPLATE | 1 | `traces/GAPa_c2.trace` (2) |
| GAPa_c2n | GAPa | c2: ordinary handover of a UE without a refresh | no | 64292 | 69333 | yes | none | 6 | - |
| GAPa_c3 | GAPa | c3: move first, 2 UEs | yes | 56 | 84 | no | RPLATE | 1 | `traces/GAPa_c3.trace` (3) |
| GAPa_c3n | GAPa | c3: move first, 2 UEs | no | 62810 | 70053 | yes | none | 16 | - |
| GAPa_c4 | GAPa | c4: a faulty UE | yes | 72 | 99 | no | RPLATE | 1 | `traces/GAPa_c4.trace` (3) |
| GAPa_c4n | GAPa | c4: a faulty UE | no | 649336 | 1095530 | yes | none | 8 | - |
| GAPa_c6 | GAPa | c6: 3 UEs, K = 1 | yes | 118 | 181 | no | RPLATE | 1 | `traces/GAPa_c6.trace` (3) |
| GAPa_c6n | GAPa | c6: 3 UEs, K = 1 | no | 2042954 | 2242564 | yes | none | 156 | - |
| GAPa_c7 | GAPa | c7: 2 UEs and an ordinary handover, K = 1 | yes | 20 | 22 | no | RPLATE | 1 | `traces/GAPa_c7.trace` (2) |
| GAPa_c7n | GAPa | c7: 2 UEs and an ordinary handover, K = 1 | no | 425304 | 466747 | yes | none | 52 | - |
| GAPb_c1 | GAPb | c1: takeover, 2 UEs, K = 1 | yes | 1899188 | 2069071 | yes | none | 0 | - |
| GAPb_c2 | GAPb | c2: ordinary handover of a UE without a refresh | yes | 62762 | 67677 | yes | none | 0 | - |
| GAPb_c3 | GAPb | c3: move first, 2 UEs | yes | 58938 | 65681 | yes | none | 0 | - |
| GAPb_c4 | GAPb | c4: a faulty UE | yes | 908354 | 1571206 | yes | none | 0 | - |
| GAPb_c6 | GAPb | c6: 3 UEs, K = 1 | yes | 2752988 | 3029272 | yes | none | 0 | - |
| GAPb_c7 | GAPb | c7: 2 UEs and an ordinary handover, K = 1 | yes | 450236 | 494227 | yes | none | 0 | - |
| RA1_c1 | RA1 | c1: takeover, 2 UEs, K = 1 | yes | 1692950 | 1840543 | yes | none | 60 | - |
| RA1_c10 | RA1 | c10: 3 UEs, K = 2, offers at t0 and t1 | yes | 38008053 | 53595115 | no | none | 1164 | - |
| RA1_c10n | RA1 | c10: 3 UEs, K = 2, offers at t0 and t1 | no | 38008053 | 53595115 | no | none | 1164 | - |
| RA1_c11 | RA1 | c11: 2 UEs and an ordinary handover, K = 2 | yes | 1350726 | 1529437 | yes | none | 72 | - |
| RA1_c11n | RA1 | c11: 2 UEs and an ordinary handover, K = 2 | no | 1350726 | 1529437 | yes | none | 72 | - |
| RA1_c12 | RA1 | c12: 3 UEs and an ordinary handover, K = 2 | yes | 370394 | 422036 | yes | none | 24 | - |
| RA1_c12n | RA1 | c12: 3 UEs and an ordinary handover, K = 2 | no | 370394 | 422036 | yes | none | 24 | - |
| RA1_c13 | RA1 | c13: 2 UEs and two ordinary handovers, K = 2 | yes | 6509598 | 7462587 | yes | none | 208 | - |
| RA1_c13n | RA1 | c13: 2 UEs and two ordinary handovers, K = 2 | no | 6509598 | 7462587 | yes | none | 208 | - |
| RA1_c14 | RA1 | c14: 3 UEs, K = 2, C = 1 | yes | 1539992 | 1718230 | yes | none | 0 | - |
| RA1_c14n | RA1 | c14: 3 UEs, K = 2, C = 1 | no | 1539992 | 1718230 | yes | none | 0 | - |
| RA1_c1n | RA1 | c1: takeover, 2 UEs, K = 1 | no | 1692950 | 1840543 | yes | none | 60 | - |
| RA1_c2 | RA1 | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RA1_c2n | RA1 | c2: ordinary handover of a UE without a refresh | no | 66416 | 71604 | yes | none | 6 | - |
| RA1_c3 | RA1 | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA1_c3n | RA1 | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA1_c4 | RA1 | c4: a faulty UE | yes | 679988 | 1145216 | yes | none | 8 | - |
| RA1_c4n | RA1 | c4: a faulty UE | no | 679988 | 1145216 | yes | none | 8 | - |
| RA1_c5 | RA1 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA1_c5n | RA1 | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA1_c6 | RA1 | c6: 3 UEs, K = 1 | yes | 3067430 | 3373192 | yes | none | 228 | - |
| RA1_c6n | RA1 | c6: 3 UEs, K = 1 | no | 3067430 | 3373192 | yes | none | 228 | - |
| RA1_c7 | RA1 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 540264 | 592843 | yes | none | 60 | - |
| RA1_c7n | RA1 | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| RA1_c8 | RA1 | c8: C = 1 | yes | 434844 | 475129 | yes | none | 20 | - |
| RA1_c8n | RA1 | c8: C = 1 | no | 434844 | 475129 | yes | none | 20 | - |
| RA1_c9 | RA1 | c9: 3 UEs, K = 2, dues 2, 3, 4 | yes | 29919752 | 34081828 | yes | none | 576 | - |
| RA1_c9n | RA1 | c9: 3 UEs, K = 2, dues 2, 3, 4 | no | 29919752 | 34081828 | yes | none | 576 | - |
| RA1base_c10 | RA1base | c10: 3 UEs, K = 2, offers at t0 and t1 | yes | 38008053 | 53595115 | no | none | 1164 | - |
| RA1base_c11 | RA1base | c11: 2 UEs and an ordinary handover, K = 2 | yes | 1350726 | 1529437 | yes | none | 72 | - |
| RA1base_c12 | RA1base | c12: 3 UEs and an ordinary handover, K = 2 | yes | 370394 | 422036 | yes | none | 24 | - |
| RA1base_c13 | RA1base | c13: 2 UEs and two ordinary handovers, K = 2 | yes | 6509598 | 7462587 | yes | none | 208 | - |
| RA1base_c14 | RA1base | c14: 3 UEs, K = 2, C = 1 | yes | 1539992 | 1718230 | yes | none | 0 | - |
| RA1base_c9 | RA1base | c9: 3 UEs, K = 2, dues 2, 3, 4 | yes | 29919752 | 34081828 | yes | none | 576 | - |
| RA1f_c1 | RA1f | c1: takeover, 2 UEs, K = 1 | yes | 1692950 | 1840543 | yes | none | 60 | - |
| RA1f_c1n | RA1f | c1: takeover, 2 UEs, K = 1 | no | 1692950 | 1840543 | yes | none | 60 | - |
| RA1f_c2 | RA1f | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RA1f_c2n | RA1f | c2: ordinary handover of a UE without a refresh | no | 66416 | 71604 | yes | none | 6 | - |
| RA1f_c3 | RA1f | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA1f_c3n | RA1f | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA1f_c4 | RA1f | c4: a faulty UE | yes | 679988 | 1145216 | yes | none | 8 | - |
| RA1f_c4n | RA1f | c4: a faulty UE | no | 679988 | 1145216 | yes | none | 8 | - |
| RA1f_c5 | RA1f | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA1f_c5n | RA1f | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA1f_c6 | RA1f | c6: 3 UEs, K = 1 | yes | 3067430 | 3373192 | yes | none | 228 | - |
| RA1f_c6n | RA1f | c6: 3 UEs, K = 1 | no | 3067430 | 3373192 | yes | none | 228 | - |
| RA1f_c7 | RA1f | c7: 2 UEs and an ordinary handover, K = 1 | yes | 540264 | 592843 | yes | none | 60 | - |
| RA1f_c7n | RA1f | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| RA1f_c8 | RA1f | c8: C = 1 | yes | 434844 | 475129 | yes | none | 20 | - |
| RA1f_c8n | RA1f | c8: C = 1 | no | 434844 | 475129 | yes | none | 20 | - |
| RA2_c1 | RA2 | c1: takeover, 2 UEs, K = 1 | yes | 131 | 244 | no | RPWHO | 1 | `traces/RA2_c1.trace` (3) |
| RA2_c1n | RA2 | c1: takeover, 2 UEs, K = 1 | no | 1002242 | 1141254 | no | G1 | 64 | `traces/RA2_c1n.trace` (28) |
| RA2_c2 | RA2 | c2: ordinary handover of a UE without a refresh | yes | 18 | 19 | no | RPWHO | 1 | `traces/RA2_c2.trace` (2) |
| RA2_c2n | RA2 | c2: ordinary handover of a UE without a refresh | no | 41079 | 45896 | no | G1 | 6 | `traces/RA2_c2n.trace` (26) |
| RA2_c3 | RA2 | c3: move first, 2 UEs | yes | 56 | 84 | no | RPWHO | 1 | `traces/RA2_c3.trace` (3) |
| RA2_c3n | RA2 | c3: move first, 2 UEs | no | 38112 | 44442 | no | G1 | 16 | `traces/RA2_c3n.trace` (29) |
| RA2_c4 | RA2 | c4: a faulty UE | yes | 72 | 99 | no | RPWHO | 1 | `traces/RA2_c4.trace` (3) |
| RA2_c4n | RA2 | c4: a faulty UE | no | 301188 | 495440 | no | G1 | 8 | `traces/RA2_c4n.trace` (26) |
| RA2_c5 | RA2 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA2_c5n | RA2 | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA2_c6 | RA2 | c6: 3 UEs, K = 1 | yes | 118 | 181 | no | RPWHO | 1 | `traces/RA2_c6.trace` (3) |
| RA2_c6n | RA2 | c6: 3 UEs, K = 1 | no | 1125692 | 1306205 | no | G1 | 156 | `traces/RA2_c6n.trace` (28) |
| RA2_c7 | RA2 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 20 | 22 | no | RPWHO | 1 | `traces/RA2_c7.trace` (2) |
| RA2_c7n | RA2 | c7: 2 UEs and an ordinary handover, K = 1 | no | 185740 | 214889 | no | G1 | 44 | `traces/RA2_c7n.trace` (26) |
| RA2_c8 | RA2 | c8: C = 1 | yes | 64 | 91 | no | RPWHO | 1 | `traces/RA2_c8.trace` (3) |
| RA2_c8n | RA2 | c8: C = 1 | no | 250540 | 287768 | no | G1 | 24 | `traces/RA2_c8n.trace` (28) |
| RA3_c1 | RA3 | c1: takeover, 2 UEs, K = 1 | yes | 1698202 | 1846239 | yes | none | 64 | - |
| RA3_c1n | RA3 | c1: takeover, 2 UEs, K = 1 | no | 1698202 | 1846239 | yes | none | 64 | - |
| RA3_c2 | RA3 | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RA3_c2n | RA3 | c2: ordinary handover of a UE without a refresh | no | 66416 | 71604 | yes | none | 6 | - |
| RA3_c3 | RA3 | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA3_c3n | RA3 | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA3_c4 | RA3 | c4: a faulty UE | yes | 679988 | 1145216 | yes | none | 8 | - |
| RA3_c4n | RA3 | c4: a faulty UE | no | 679988 | 1145216 | yes | none | 8 | - |
| RA3_c5 | RA3 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA3_c5n | RA3 | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA3_c6 | RA3 | c6: 3 UEs, K = 1 | yes | 3067430 | 3373192 | yes | none | 228 | - |
| RA3_c6n | RA3 | c6: 3 UEs, K = 1 | no | 3067430 | 3373192 | yes | none | 228 | - |
| RA3_c7 | RA3 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 540264 | 592843 | yes | none | 60 | - |
| RA3_c7n | RA3 | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| RA3_c8 | RA3 | c8: C = 1 | yes | 439000 | 479665 | yes | none | 24 | - |
| RA3_c8n | RA3 | c8: C = 1 | no | 439000 | 479665 | yes | none | 24 | - |
| RA4_c1 | RA4 | c1: takeover, 2 UEs, K = 1 | yes | 1692950 | 1840543 | yes | none | 60 | - |
| RA4_c1n | RA4 | c1: takeover, 2 UEs, K = 1 | no | 1692950 | 1840543 | yes | none | 60 | - |
| RA4_c2 | RA4 | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RA4_c2n | RA4 | c2: ordinary handover of a UE without a refresh | no | 66416 | 71604 | yes | none | 6 | - |
| RA4_c3 | RA4 | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA4_c3n | RA4 | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA4_c4 | RA4 | c4: a faulty UE | yes | 679988 | 1145216 | yes | none | 8 | - |
| RA4_c4n | RA4 | c4: a faulty UE | no | 679988 | 1145216 | yes | none | 8 | - |
| RA4_c5 | RA4 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA4_c5n | RA4 | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA4_c6 | RA4 | c6: 3 UEs, K = 1 | yes | 3067430 | 3373192 | yes | none | 228 | - |
| RA4_c6n | RA4 | c6: 3 UEs, K = 1 | no | 3067430 | 3373192 | yes | none | 228 | - |
| RA4_c7 | RA4 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 540264 | 592843 | yes | none | 60 | - |
| RA4_c7n | RA4 | c7: 2 UEs and an ordinary handover, K = 1 | no | 540264 | 592843 | yes | none | 60 | - |
| RA4_c8 | RA4 | c8: C = 1 | yes | 434844 | 475129 | yes | none | 20 | - |
| RA4_c8n | RA4 | c8: C = 1 | no | 434844 | 475129 | yes | none | 20 | - |
| RA4b_c1 | RA4b | c1: takeover, 2 UEs, K = 1 | yes | 721 | 1370 | no | RPWHO | 25 | `traces/RA4b_c1.trace` (5) |
| RA4b_c1n | RA4b | c1: takeover, 2 UEs, K = 1 | no | 1726046 | 1876303 | yes | none | 108 | - |
| RA4b_c2 | RA4b | c2: ordinary handover of a UE without a refresh | yes | 104 | 158 | no | RPWHO | 4 | `traces/RA4b_c2.trace` (4) |
| RA4b_c2n | RA4b | c2: ordinary handover of a UE without a refresh | no | 66124 | 71295 | yes | none | 8 | - |
| RA4b_c3 | RA4b | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA4b_c3n | RA4b | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA4b_c4 | RA4b | c4: a faulty UE | yes | 303 | 481 | no | RPWHO | 9 | `traces/RA4b_c4.trace` (5) |
| RA4b_c4n | RA4b | c4: a faulty UE | no | 735894 | 1239266 | yes | none | 16 | - |
| RA4b_c5 | RA4b | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA4b_c5n | RA4b | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA4b_c6 | RA4b | c6: 3 UEs, K = 1 | yes | 669 | 1305 | no | RPWHO | 50 | `traces/RA4b_c6.trace` (5) |
| RA4b_c6n | RA4b | c6: 3 UEs, K = 1 | no | 3266126 | 3588868 | yes | none | 384 | - |
| RA4b_c7 | RA4b | c7: 2 UEs and an ordinary handover, K = 1 | yes | 356 | 657 | no | RPWHO | 25 | `traces/RA4b_c7.trace` (5) |
| RA4b_c7n | RA4b | c7: 2 UEs and an ordinary handover, K = 1 | no | 560688 | 615011 | yes | none | 76 | - |
| RA4b_c8 | RA4b | c8: C = 1 | yes | 274 | 452 | no | RPWHO | 13 | `traces/RA4b_c8.trace` (5) |
| RA4b_c8n | RA4b | c8: C = 1 | no | 463704 | 506413 | yes | none | 44 | - |
| RA5_c1 | RA5 | c1: takeover, 2 UEs, K = 1 | yes | 1605194 | 1746127 | yes | none | 0 | - |
| RA5_c1n | RA5 | c1: takeover, 2 UEs, K = 1 | no | 1605194 | 1746127 | yes | none | 0 | - |
| RA5_c2 | RA5 | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RA5_c2n | RA5 | c2: ordinary handover of a UE without a refresh | no | 66416 | 71604 | yes | none | 6 | - |
| RA5_c3 | RA5 | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RA5_c3n | RA5 | c3: move first, 2 UEs | no | 94142 | 104749 | yes | none | 16 | - |
| RA5_c4 | RA5 | c4: a faulty UE | yes | 614446 | 1037602 | yes | none | 0 | - |
| RA5_c4n | RA5 | c4: a faulty UE | no | 614446 | 1037602 | yes | none | 0 | - |
| RA5_c5 | RA5 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RA5_c5n | RA5 | c5: 3 UEs, K = 2, one due time | no | 289328 | 329260 | yes | none | 0 | - |
| RA5_c6 | RA5 | c6: 3 UEs, K = 1 | yes | 1948310 | 2140300 | yes | none | 0 | - |
| RA5_c6n | RA5 | c6: 3 UEs, K = 1 | no | 1948310 | 2140300 | yes | none | 0 | - |
| RA5_c7 | RA5 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 495776 | 544693 | yes | none | 28 | - |
| RA5_c7n | RA5 | c7: 2 UEs and an ordinary handover, K = 1 | no | 495776 | 544693 | yes | none | 28 | - |
| RA5_c8 | RA5 | c8: C = 1 | yes | 408412 | 446653 | yes | none | 0 | - |
| RA5_c8n | RA5 | c8: C = 1 | no | 408412 | 446653 | yes | none | 0 | - |
| RM0_c1 | RM0 | c1: takeover, 2 UEs, K = 1 | yes | 1698202 | 1846239 | yes | none | 64 | - |
| RM0_c2 | RM0 | c2: ordinary handover of a UE without a refresh | yes | 66416 | 71604 | yes | none | 6 | - |
| RM0_c3 | RM0 | c3: move first, 2 UEs | yes | 94142 | 104749 | yes | none | 16 | - |
| RM0_c4 | RM0 | c4: a faulty UE | yes | 679988 | 1145216 | yes | none | 8 | - |
| RM0_c5 | RM0 | c5: 3 UEs, K = 2, one due time | yes | 289328 | 329260 | yes | none | 0 | - |
| RM0_c6 | RM0 | c6: 3 UEs, K = 1 | yes | 3067430 | 3373192 | yes | none | 228 | - |
| RM0_c7 | RM0 | c7: 2 UEs and an ordinary handover, K = 1 | yes | 540264 | 592843 | yes | none | 60 | - |
| RM0_c8 | RM0 | c8: C = 1 | yes | 439000 | 479665 | yes | none | 24 | - |

For GAPa the gap is a time jump at the commit, made only if no UE without faults must act in it; the gap removals
run in profile S only (profile R has a 50 ms step).

## Controls that end without a violation

Why each of these controls ends without a violation:

- Re-planning off (the `_off` rows): switching re-planning off only refuses requests that re-planning would admit.
  The off rows violate exactly where their rule rows do, in RF02, RF04, RF07 and RF08 (COMPLETE); every other off
  row ends without a violation. F12 (isolation, reopening and retirement off) has no UE without faults, so COMPLETE
  is not checked; X1, which has one, ends in COMPLETE.
- RA1 (no joint check in any trial) and RA1f (no final check): the states and commits of the unmodified module in
  every configuration (c1 = RN01, c2 = RN03, c4 = RF01, c5 = B05t, c6 = B04, c7 = RN04, c8 = RN13, c9-c14 =
  RA1base); the joint check never changed a decision.
- RA4 (the first filter of the start check removed): the counts of the unmodified module in c1-c8, because the
  trial's own check refuses such a start. RA4b fails RPWHO in c1, c2, c4, c6, c7 and c8; in c3 and c5 there
  is no such reservation to move. With suffix n no other invariant fails.
- RA3 (a new start beyond the latest start): the core's bounds check refuses such a start in every trial; c1 and c8
  have more states because the wider top also admits legal starts.
- RA5 (the requesting UE's own reservation may be re-planned): for a takeover the own record lands in the set put
  aside, the request cannot be authorized, and the rule never admits; c1, c4 and c8 have the counts of RN01_off,
  RF01_off and RN13_off.
- RM0 (margin 0): no invariant rests on the margin; c1 and c8 commit 64 and 24 times instead of 60 and 20.
- GAPb (commit one guard later with the CU's pre-commit check): the check refuses every re-plan at that gap (no
  commit in any configuration). GAPa with suffix n, and GAPa2-GAPa4: no semantic invariant fails.
- RA2_c5 and RA2_c5n: no commit in c5, so nothing is dropped.
- N1 (the holders gate removed, coverage kept): the counts of F02, the same configuration unmodified; coverage alone
  refuses the same takeovers. N2 (reopening without its complete-family test) ends without a violation in N2 and
  N2bs (N2bs has the counts of F09s); N2b fails FEAS.
- MVA1k1, MVA2 and MVA2k1 (no faults) end with 107,820 states each; MVA2fk1 (K = 1, faulty) ends without a
  violation; MVA2f (K = 2) fails QUAL.
- REA1 (the qualification check at the issue removed): the counts of its rule row wherever the account cannot stop
  (RE01-RE07, RE11, RE12); REA1_08 and REA1_09 fail QUAL; REA1_10 stops at the store. REA2 (the pending block
  removed, the backstop kept): the backstop invalidates instead, with fewer states and no violation; REA2_08 stops at
  the store.
- XTA5 (the re-install allowed after the last authorization instant): the counts of the rule rows (XT01, XT05); the
  core's install refuses such a start. XTA4 (the re-arm without the admission check): no violation with one UE
  (nothing to collide with) or without faults (no re-arm); XTA4_02 fails FEAS. XTA1 and XTA2 in XT05 (no faults): the
  rule row's counts; a UE without faults has no failure after the command and no second derivation.
- COA2, COA3, COA4 (one of the conditions "holds nothing", "nothing released", "not confirmed" removed): the rule
  rows' counts (CO01, CO02). The condition "never authorized" covers them, since a record never authorized holds,
  releases and confirms nothing. In CO06 the same three stop at the store bound without a violation.
- COA1_01 and COA5_01: without faults there is no failed record (the rule row's count).
- COA6_01: the first task is held (`--hold`) and sends no key, so a second offer before the collection derives
  nothing twice. The same removal fails ONCE in COA6_02 and COA6_06.
- CO01_off-CO05_off (the collection off): the second offer is never reached, with fewer states and no violation.
- XTA9 (the task is no longer kept while its re-install is pending) ends in LOST, not ONCE, because the collection's
  rule also refuses an NH take outside the account. With the collection off as well (XTA9c) it ends in ONCE.

## The E1 evidence module (`e1_explore.c`; P1–P3)

One CU UE number, one E1 association, 1 to 3 DRBs. Inputs:

- setup and modification requests; the key request, also with a wrong coverage;
- every answer type with every Modified and Failed list over the requested DRBs and an unrequested one;
- duplicates of the key request's answer (scope 1) or of any earlier answer (scope 2);
- the verified Complete with the right and the wrong generation;
- the account ending the refresh; loss of the association and its return; the Xn takeover;
- removal of the UE object and a refresh of a new object under the same number;
- time (T_e1).

Remembered answers are stored as one representative per class (full evidence, a requested DRB failed, a requested
DRB missing); the comment in `e1_explore.c` gives the reason.

Properties:
- P1: a refresh is confirmed only if the CU-UP's own answer to its key request lists every requested DRB as modified
  and none as failed;
- P2: a decision is taken once and never reversed by a late or duplicate answer;
- P3: association loss is never success or release evidence.

With duplicates of any earlier answer (scope 2) a second copy of the CU-UP's answer to a modification without key
change arrives after the deferred key request has been sent and is taken as the answer to the key request (P1).

| DRBs | Duplicate scope | States | Transitions | Exhaustive | Violation | Output |
|---|---|---|---|---|---|---|
| 1 | 0 | 2443188 | 9299654 | yes | none | `traces/E1_nb1_dup0.trace` |
| 1 | 1 | 5296408 | 20953530 | yes | none | `traces/E1_nb1_dup1.trace` |
| 1 | 2 | 6017 | 13599 | no | P1 | `traces/E1_nb1_dup2.trace` |
| 2 | 0 | 2988120 | 18626636 | yes | none | `traces/E1_nb2_dup0.trace` |
| 2 | 1 | 5841340 | 38892672 | yes | none | `traces/E1_nb2_dup1.trace` |
| 2 | 2 | 7587 | 24271 | no | P1 | `traces/E1_nb2_dup2.trace` |
| 3 | 0 | 2988120 | 49185740 | yes | none | `traces/E1_nb3_dup0.trace` |
| 3 | 1 | 5841340 | 103900416 | yes | none | `traces/E1_nb3_dup1.trace` |
| 3 | 2 | 7587 | 54799 | no | P1 | `traces/E1_nb3_dup2.trace` |

## The release table (`rs_explore.c`) and the target-context table (`pt_explore.c`)

DU model: a DU answers every command exactly once (late duplicates only in the separate run with late duplicates),
looks a context up by DU UE id only, and reuses a DU UE id only after releasing its holder. With `ordered=1` the
answers for one id arrive in command order; with `ordered=0` an answer can be overtaken by the DU's later messages
and by other UEs' messages. Ageing: max age 0 (the build's default; an outstanding Release Command never expires) or
max age 2 (expiry on, `OAI_EBAR_RS_AGEING=1`).

`rs_explore` properties (header of `rs_explore.c`):
- RS1: a matched Complete never certifies a live context;
- RS2: a live context with an outstanding command is not commanded again;
- RS3: ALREADY_RELEASED only for a released context;
- RS4: an answer never completes an entry opened for another object than the one whose command it answers.

| Max age | Commands | Late duplicates | Ordered | Stop at RS4 | States | Transitions | Exhaustive | Violation | Duplicate or unsolicited Complete matched | Answer completed another object's entry | Output |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 2 | no | yes | yes | 18810492 | 52926428 | yes | none | 0 | 0 | `traces/RS_age0_ord1_cmds2.trace` |
| 0 | 3 | no | yes | yes | 14000003 | 49591447 | no | none | 0 | 0 | `traces/RS_age0_ord1_cmds3.trace` |
| 0 | 2 | no | no | yes | 18810492 | 52926428 | yes | none | 0 | 0 | `traces/RS_age0_ord0_cmds2.trace` |
| 0 | 3 | no | no | yes | 14000003 | 49591447 | no | none | 0 | 0 | `traces/RS_age0_ord0_cmds3.trace` |
| 2 | 2 | no | yes | yes | 43837 | 144599 | no | RS4 | 0 | 1 | `traces/RS_age2_ord1_cmds2.trace` |
| 2 | 3 | no | yes | yes | 77032 | 355412 | no | RS4 | 0 | 1 | `traces/RS_age2_ord1_cmds3.trace` |
| 2 | 2 | no | no | yes | 43838 | 144600 | no | RS4 | 0 | 1 | `traces/RS_age2_ord0_cmds2.trace` |
| 2 | 3 | no | no | yes | 77033 | 355413 | no | RS4 | 0 | 1 | `traces/RS_age2_ord0_cmds3.trace` |
| 0 | 3 | yes | yes | no | 15541 | 68516 | no | RS1 | 75 | 0 | `traces/RS_age0_cmds3_latedup.trace` |

The runs with three commands stop at a bound of 14 million states.

`pt_explore` drives the target table, the release table and the booking of the account core around a transcription
of the adapter's target-context functions (listed in the header of `pt_explore.c`). It has one ordinary handover
booking of UE object A with a source and a target context. The target is recorded as pending when the UE Context
Setup Request is sent, and `rs_held_by_other_object` is taken as false. Inputs, in every order:

- the target's setup, and its answer at any time or never;
- a handover dispatch toward the target association;
- the transport refusing the late release command;
- handover completion, or the source's Release Command and Complete;
- A's Release Command for the target and its Complete;
- the end of either association's epoch, and the full-Reset acknowledgement;
- time (booking envelope 3, watchdog every step).

Properties:
- PT1: the permit returns only after the source's Complete and, unless the handover completed, after a Complete
  matched for A's command of the target context on its own epoch, or after the Reset acknowledgement that ends that
  epoch; it never returns while the setup is unanswered on its epoch;
- PT2: a completed handover needs the source only;
- PT3: an answer passed on to OAI reaches only UE object A, and no handover dispatch of CU UE id 1 toward the target
  association is accepted while the setup is unanswered;
- PT4: every state at the horizon in which the permit is held falls into one of five classes (source Complete
  missing; setup unanswered; late release refused; target release not commanded; target release not completed on its
  epoch), each with no Reset acknowledgement ending that epoch; a held state in no class is counted as OTHER.

The two removal runs (`NOPENDING=1`) record the target only when its setup is answered, with no entry at the request.

| Max age | Horizon | Entry at request | PT3 checked | States | Transitions | Exhaustive | Violation | States at horizon | Permit returned | Held: source Complete missing | Held: setup unanswered | Held: late release refused | Held: target release not commanded | Held: target release not completed | Held: OTHER | Output |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 4 | yes | yes | 521434 | 1485497 | yes | none | 286214 | 92796 | 123344 | 6720 | 7272 | 9792 | 46290 | 0 | `traces/PT_age0_h4.trace` |
| 0 | 6 | yes | yes | 1907546 | 5385195 | yes | none | 869306 | 328182 | 338732 | 16128 | 19056 | 18720 | 148488 | 0 | `traces/PT_age0_h6.trace` |
| 2 | 4 | yes | yes | 521434 | 1485497 | yes | none | 286214 | 92796 | 123344 | 6720 | 7272 | 9792 | 46290 | 0 | `traces/PT_age2_h4.trace` |
| 2 | 6 | yes | yes | 1907546 | 5385195 | yes | none | 869306 | 328182 | 338732 | 16128 | 19056 | 18720 | 148488 | 0 | `traces/PT_age2_h6.trace` |
| 0 | 4 | no | yes | 22 | 23 | no | PT3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `traces/PT_removal_nopending.trace` |
| 0 | 4 | no | no | 120 | 186 | no | PT1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `traces/PT_removal_nopending_pt1.trace` |

In the Violation columns, P1, RS1, RS4, PT1 and PT3 stand for the names in `results/TABLE_OTHER.txt` and the traces
(`P1_CONFIRMED_WITHOUT_FULL_EVIDENCE_A`, `RS1_CERTIFIED_A_LIVE_CONTEXT`, `RS4_COMPLETE_SETTLES_ANOTHER_OBJECTS_ENTRY`,
`PT1_PERMIT_WITHOUT_TARGET_RELEASE`, `PT3_DISPATCH_ACCEPTED_WHILE_PENDING`).
