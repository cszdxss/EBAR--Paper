# SPIN model of the CU's execution rules

`ebar.pml` is a Promela model of how the CU executes accepted refreshes and shares its resource account with other
procedures. `gen_model.py` writes it; `run_checks.py` runs the 62 configurations below and records each outcome in
`RESULTS.json`.

## What is modelled

- One CU owner thread; every CU transition is one atomic step.
- Two UEs with one accepted refresh each and, in some configurations (`ORD=1`), a third UE with one ordinary F1
  booking, sharing an account of capacity K (`KCAP`).
- Physical state of each procedure (preparing, acknowledged by the Xn target, key derived and command sent, key
  applied, released, preparation refused, failed after the command) is kept apart from the CU's state (phase,
  authorization time, held, released, confirmed and quarantined flags, booking state, evidence received). Counters
  `use[u]` (key-changing commands for the accepted NH sent to the UE) and `act[u]` (UE applications) are never read by the CU.
- Three procedure kinds: the dedicated same-cell refresh (step-2 command response, matched Complete, step-3
  retirement after the Complete); the consuming intra-CU F1 handover (Complete at the target DU, then the source
  DU's Release Complete matched by its cookie); and the outgoing Xn handover that takes the refresh over
  (`XNRIDE=1`).
- The Xn handover (`B1=1`): the checks, the authorization, the NH taken and the key derived toward target cell
  parameters 0 or 1 are one step. The commit point is the dispatch of the handover command.
  - An ending before the commit point (a Handover Preparation Failure, no answer by the end of the holding, a
    re-establishment) undoes the authorization and re-arms the task. The planned start is kept if it has not passed
    and is admitted; otherwise the task is installed again from the present instant up to its last authorization
    instant. The re-install is made at the next tick (`XDEFER=1`), and the task exists while it is pending.
  - After the commit point nothing is re-armed. The target's XnAP UE Context Release confirms the key, and the source
    DU's Release Complete settles the holding.
  - The pair test: the cell parameters of every undone derivation are kept with the material, and every
    authorization (Xn handover or dedicated refresh) toward cell parameters in that set is refused.
  - The target's answers name their preparation and may arrive late (`XNANS=1`). A re-establishment before the
    commit point may land in the source cell or in another cell (`XREEST=1`).
- A refresh that fails before authorization (`B2=1`): an ARMED task may fail (window expired, qualification lost).
  Its record is collected if it was never authorized (or every authorization was undone) and holds nothing, and only
  after its failure has been reported to the caller at the next tick (`REPORT=1`). A second task may then be offered
  on the same NH with the same deadline, up to the last authorization instant (one new offer per UE).
- Discrete time: holding `LH=3` slots, start window `JT=1`, service bound `BSVC=2`, deadline `DL=10` (8 in C6 and
  XN2, 7 and 6 in their `d7` and `d6` forms, 5 and 4 in XN2d5 and XN2d4), horizon `DL+2`. The search chooses due
  times from 1 to `DL-BSVC-JT`, only pairs that the installation accepts. Each refresh UE makes one movement request
  at any slot up to `DL-BSVC`; a refused request is kept and retried. The slot values set orderings, not durations.

The model has no start credits and no re-planning, and at most two refreshes, one booking and two procedures per
task.
Every UE has a fixed identity and evidence names its procedure, so the attribution of a message to its procedure is
assumed. Key confirmation is the verified Complete. The retirement of a failed UE context is modelled in
`../spin_key_track/`, the user plane's answer in `../code_exploration/` (E1 evidence module). The model abstracts, by
hand, the CU functions in `nr_ebar_deadline.c`, `nr_ebar_deadline_oai.c`, `nr_ebar_sc_exchange.h` and
`nr_ebar_deadline_rollback_gate.h` (in `openair2/RRC/NR/` of the tree that `src/oai/apply.sh` writes); see the
table below.

## Environment assumptions

- E1. One serialized CU owner thread; every CU transition is atomic.
- E2. At most one peer result per request. A message names its procedure, a stale copy is ignored, and confirmation
  evidence comes only from a real UE application.
- E3. Evidence may be reordered freely within a slot. Without faults it is delivered within the slot in which it is
  produced; for a UE in the fault set (`FAULTS=1`, `FMASK`) it may be delayed without bound or, within the fault
  budget, lost.
- E4. Without faults a preparing procedure builds its command within the slot, the UE applies the key within `BSVC`
  slots of authorization, resources are released before the end of the holding, and the timer authorizes a feasible
  refresh by its due time plus `JT`. A UE in the fault set has none of these obligations, so its holdings may
  overrun without bound.
- E5. Fault budget per run (`MAXF`): context clearing (covering an N2 departure), preparation failure (local or
  returned by the DU for the dedicated procedure), failure after the command was built, a UE that never applies the
  key, evidence loss, loss of qualification of an ARMED task, and a re-establishment before the commit point.
- E6. One joint installation at the start; every admission sees an account on which the watchdog has just run (the
  installation version check of the code gives this).
- E7. The bounds of the paragraph above: no start credits, no re-planning, at most two refreshes, one booking and two
  procedures per task.
- E8. After the UE's arrival at the Xn target the source DU context stays live until its Release Complete.

## Switches

The evaluated rules are the defaults `ISOLATE=1 FIX_INV=1 RESUME=1 ROLLBACK=0`, with `B2=1 REPORT=1` in the rows
C*, D1, N*, X* and W1-W8, and `XNRIDE=1 B1=1 XNANS=1 XREEST=1 XDEFER=1 B2=1 REPORT=1` in the rows XN*, A4, A8-A12
and W9-W12. The names of the switches are those of the model's defines:

| Define | What it does |
|---|---|
| `B1` | the Xn handover's rules above (derivation at authorization, commit point, re-arm, the pair test) |
| `B2` | an ARMED task may fail; collection of its record and a second offer on the same NH |
| `XNANS`, `XREEST`, `XDEFER`, `REPORT` | late Xn answers that name their preparation; re-establishment before the commit point; re-install at the next tick; failure reported before collection |
| `ABL_R1`, `ABL_COV`, `ABL_HG` | the cross-claim recheck at authorization removed (holders gate and coverage); coverage only; holders gate only |
| `ABL_R2`, `ABL_R3` | the same-cell exchange matched by UE and phase instead of by captured step; confirmation settles the holding |
| `ABL_R4` | the stage test removed: an ending re-arms also after the commit point |
| `ABL_R5`, `ABL_KEEP5` | the pair test removed; the set of used cell parameters cleared at a new offer |
| `ABL_F2`, `ABL_F1`, `ABL_F4`, `ABL_F3` | an Xn answer applied to the preparation open now; only a re-establishment in the source cell ends the preparation; no task while the re-install is pending; collection before the failure is reported |
| `ABL_COLA`, `ABL_COLH`, `ABL_COLR`, `ABL_LATE` | collection without "never authorized"; without "holds nothing"; "holds nothing" read as no unreleased holding; a new offer accepted up to the deadline |
| `ABL_RS` | resumption without its complete-family test |
| `CHK_*` | turn one assertion off (for example `CHK_FEAS=0`) |
| `WIT` | the path a witness row asserts the negation of |

## Mapping to the code

`core` is `nr_ebar_deadline.c` and `adapter` is `nr_ebar_deadline_oai.c`.

| Model element | Code |
|---|---|
| installation check on the chosen dues | `ebar_dl_install` (core) |
| `FB_OK`, `authorize(u,0)` | timer `nr_ebar_dl_timer` (adapter) → `issue_route` (adapter) → `ebar_dl_authorize` with opportunity false (core) |
| `REP_OK`, `authorize(u,1)` | `ride_possible` (adapter) → `ebar_dl_can_authorize` (core); `issue_route` → `ebar_dl_authorize` with opportunity true; for the Xn handover `nr_ebar_dl_xn_ho_request` (adapter) |
| `CAPOK` (`HG`, `FIT`) | holders gate and anchored coverage of the requested claim in `authorize_check` (core), `caps_check` (core), `claim_of` (core) |
| `ORD_OK`, ordinary claim | `ebar_dl_ordinary_book` (core), `ord_feasible_at` (core), `ord_claim_of` (core) |
| `ALLFEAS` | `quarantine_preserves_all_claims` (core) |
| `task_failure`, `wd_one`, `wd_ord` | `task_failure` (core), `ebar_dl_watchdog` (core) |
| `invalidate` | `ebar_dl_invalidate` (core); `FIX_INV=0` removes the per-UE containment, so that a pending record always stops the account |
| `exec_failed` | `ebar_dl_execution_failed` (core), reached from `nr_ebar_dl_modification_failed` (adapter) |
| `release_book`, `resume` | `release_book` (core), `ebar_dl_release` (core), `resume_on_release` (core) |
| `cu_ordret` | `ebar_dl_ordinary_release` (core), `ord_release_book` (core) |
| `cu_conf` | `nr_ebar_dl_complete` (adapter) → `ebar_dl_confirm` (core) |
| `cu_ret` | `nr_ebar_dl_samecell_retired` (adapter); `nr_ebar_dl_release_complete_captured` (adapter) |
| `cu_ack`, staleness test | step capture and acceptance `ebar_sc_accept` (`nr_ebar_sc_exchange.h`); cookie and transaction checks in the adapter |
| `cu_pfail`, `cu_cfail`, `xn_failed` | dedicated: `nr_ebar_dl_modification_failed`; Xn handover: `nr_ebar_dl_xn_ho_failed` (adapter) |
| `ROLLOK`, `rollback` | `ebar_dl_rollback_opportunity` (core), `rollback_check` (core), eligibility gate (`nr_ebar_deadline_rollback_gate.h`); off in every row (`ROLLBACK=0`) |
| context-clear fault | `nr_ebar_dl_context_clear` (adapter); the N2 trigger hook of the implementation |

## Properties

Asserted after every transition:

- `SOUND`: every physically live procedure or booking is held in the account, and per UE the live procedures do not
  outnumber the unsettled holdings.
- `CAP`: at most K procedures and bookings are physically live.
- `FEAS`: while the account is open, the complete family of claims fits K.
- `ONCE`: at most one key-changing command for the accepted NH is sent to the UE, and (with `B1`) no key that
  such a command puts into use
  equals a key given away by a preparation that ended before its commit point.
- `DERIV`: no key is derived toward cell parameters whose key was given away.
- `KEYOPEN`: the key the UE is commanded to use is the key of the preparation that is open.
- `PREPEND`: no command is dispatched for a preparation that a re-establishment ended before its commit point.
- `NHACC`: a key derived from the NH reaches the UE only through an authorization of the account.
- `REPORTED`: a record is collected only after its failure was reported.
- `COLLECT`: a record is removed only when no key-changing command for its NH has been sent to the UE and none of the UE's
  procedures is physically live.
- `DONE`: a task that is DONE has physically released its procedure.
- `ABSORB`: DONE never changes; a FAILED record changes only by its collection.
- `G1`: from the first instant past the deadline, every task is confirmed or has its failure record.

Checked at the horizon: no task ARMED or RUNNING (termination); where configured, `COMPLETE` (every refresh DONE;
environment without faults only) or `CONTAIN` (UE2's refresh DONE). Witness rows (`W*`) assert the negation of a
path, so a violation there means the path is reachable.

## Running

`run_checks.py` takes the SPIN binary from `$SPIN`, else from `PATH`.

```
python3 run_checks.py --out DIR                          # every row: RESULTS.json and trails/ under DIR
python3 run_checks.py --out DIR --only A1,A2,A3,X1       # selected rows
python3 run_checks.py --out DIR --only C1 --memlim 3000  # memory bound in MB (default 5000)
```

`run_checks.py` first writes `ebar.pml` next to itself with `gen_model.py`. Without `--out` the results go into this
directory and replace the stored `RESULTS.json` and trails.

- Memory: the stored runs used a bound of 3,000 MB, and 5,000 MB for C4, C7, XN3, XN4, W9, W10 and W12
  (`memlim_mb` in `RESULTS.json`).
- Storage: every row stores each state exactly, with COLLAPSE compression (`-DCOLLAPSE`, `pan -w24`) or the
  minimized automaton (`-DMA=<state-vector bytes>`), fixed per row in `run_checks.py` and named in the table. Both
  are lossless; on D1 (11,762,315 states and 36,412,091 transitions) and XN3 (23,583,475 and 50,244,543) the two
  give the same counts.
- Depth bound 100,000; the deepest search reaches 62. A run that reaches its memory or depth bound is recorded as not
  completed.
- Violations are searched again for the shortest trail (`pan -i`) and replayed with `spin -t -p -g`. The run writes
  `trails/<row>.trail.txt` (the replay) and `trails/<row>.events.txt` (the same trail as events); this directory
  keeps the event lists. The violated property is read from the replayed trail.

Most rows take seconds; C4, C7, XN4 and XN2d4 take 10 to 30 minutes with the minimized automaton. The large rows
searched to the end take, on one core: C6d6 2.6 hours, C5, N1 and N2 7.8 to 7.9 hours each, N2p 8.6 hours and C6d7
9.1 hours. Their memory stays below 600 MB. `run_checks.py` sets no time bound. Six rows were stopped before the
search ended, with no violation in the states reached: XN2d5 after 1.8 hours, XN2 after 3.4 hours, C6 after 3.5
hours, XN2d6 after 9.9 hours, XN2d7 after 11.3 hours and XN1 after 12.5 hours. A rerun of one of them runs until it
is stopped or pan ends. For C6, XN2, XN2d7 and XN2d5 the table gives pan's summary at the interrupt; for XN1 and
XN2d6, which ended without a summary, pan's last progress line (three significant digits).

Properties left unchecked in some rows: FEAS in A1 and A1c (the same removal violates FEAS first, see A1f and A1cf);
SOUND and CAP in A4 and A5o; ONCE in A5s, A8d and A10k; DERIV in A8 and A9; KEYOPEN in A10o. A5a and A5h each remove
one condition of the collection; the model does not distinguish either condition alone, and the search finds no
violation. "Trail" in the table is the step count SPIN prints at the end of the replay.

`trails/<row>.events.txt` gives each counterexample and witness as a list of events. There the UEs are numbered UE0
and UE1; procedures 0 and 1 belong to UE0, 2 and 3 to UE1, the second of each only after a first one has ended.

## Results

From `RESULTS.json` (SPIN 6.5.2). Row groups: C*, D1 and XN0-XN4 have the evaluated rules (dedicated refresh with an
F1 handover, and with the Xn handover); N* remove a check that the other checks may cover; A* remove one rule; X* are
boundaries of containment; W* are reachability witnesses. "Healthy" means without faults; "resumption" is reopening.
"Search" is pan's own search time; for a row stopped before the end, the time at which it was stopped.

| Row | Configuration | K | Expected | Outcome | States stored | Transitions | Depth | Storage | Search (s) | Trail |
|---|---|---|---|---|---|---|---|---|---|---|
| C1 | healthy, two refreshes, K=1: invariants and completion | 1 | pass | pass | 35,077 | 46,991 | 51 |  | 0.0 | – |
| C2 | healthy, two refreshes plus an ordinary booking, K=1: invariants and completion | 1 | pass | pass | 261,673 | 345,647 | 55 |  | 0.3 | – |
| C3 | healthy, three claimants at K=2 (capacity contends): invariants and completion | 2 | pass | pass | 3,088,971 | 5,641,960 | 59 |  | 5.8 | – |
| C4 | faults on both refreshes, K=1: invariants and termination | 1 | pass | pass | 73,995,734 | 204,631,010 | 55 | minimized automaton | 1400.0 | – |
| C5 | faults on all three claimants, K=1: invariants and termination | 1 | pass | pass | 574,436,110 | 1,560,217,500 | 62 | minimized automaton | 28313.1 | – |
| C6 | one fault on any of three claimants, K=2 (capacity contends): invariants and termination | 2 | pass | not searched to the end (stopped; no violation in the states reached) | 278,674,410 | 957,458,990 | 51 | minimized automaton | 12443.1 | – |
| C6d7 | C6 with the deadline DL=7 | 2 | pass | pass | 535,235,340 | 1,804,833,400 | 52 | minimized automaton | 32901.3 | – |
| C6d6 | C6 with the deadline DL=6 | 2 | pass | pass | 180,432,630 | 598,734,440 | 49 | minimized automaton | 9338.9 | – |
| C7 | two refreshes at K=2, up to three faults on UE1: no hard stop reaches UE2 | 2 | pass | pass | 32,559,152 | 90,385,268 | 56 | minimized automaton | 611.0 | – |
| C8 | one fault on UE1, K=1: a refresh that fails before authorization is reported, collected and offered again | 1 | pass | pass | 1,978,119 | 4,062,571 | 54 |  | 3.6 | – |
| D1 | default flags (isolation and resumption off): invariants and termination | 1 | pass | pass | 11,762,315 | 36,412,091 | 55 |  | 47.1 | – |
| XN0 | Xn takeover, healthy, K=1: invariants, ONCE, DERIV, KEYOPEN, PREPEND, NHACC, G1 and completion | 1 | pass | pass | 71,989 | 86,349 | 51 |  | 0.1 | – |
| XN1 | Xn takeover, faults on both refreshes (two), K=1 | 1 | pass | not searched to the end (stopped; no violation in the states reached) | about 727,000,000 | about 2,010,000,000 | 62 | minimized automaton | 45100 (last progress line) | – |
| XN2 | Xn takeover with an ordinary booking at K=2, one fault on any of three claimants | 2 | pass | not searched to the end (stopped; no violation in the states reached) | 184,114,380 | 585,831,820 | 54 | minimized automaton | 12291.0 | – |
| XN2d7 | XN2 with the deadline DL=7 | 2 | pass | not searched to the end (stopped; no violation in the states reached) | 454,120,410 | 1,376,636,900 | 57 | minimized automaton | 40764.0 | – |
| XN2d6 | XN2 with the deadline DL=6 | 2 | pass | not searched to the end (stopped; no violation in the states reached) | about 390,000,000 | about 1,220,000,000 | 56 | minimized automaton | 35500 (last progress line) | – |
| XN2d5 | XN2 with the deadline DL=5 | 2 | pass | not searched to the end (stopped; no violation in the states reached) | 110,471,580 | 332,096,890 | 51 | minimized automaton | 6618.6 | – |
| XN2d4 | XN2 with the deadline DL=4 | 2 | pass | pass | 23,577,729 | 69,296,956 | 47 | minimized automaton | 1116.1 | – |
| XN3 | Xn takeover, one fault on UE1, K=1 | 1 | pass | pass | 23,583,475 | 50,244,543 | 57 |  | 57.6 | – |
| XN4 | Xn takeover, two faults on UE1, K=1 | 1 | pass | pass | 84,744,487 | 197,533,590 | 59 | minimized automaton | 1760.0 | – |
| N1 | holders gate removed, coverage kept: every invariant including FEAS still holds | 1 | pass | pass | 574,436,110 | 1,560,217,500 | 62 | minimized automaton | 28489.0 | – |
| N2 | resumption without its complete-family test: no observable effect (with at most three claims and K<=2 a release never leaves an infeasible family, so the test cannot be exercised) | 1 | pass | pass | 574,436,110 | 1,560,217,500 | 62 | minimized automaton | 28223.0 | – |
| N2p | same, physical invariants only: the check anchored at the authorized claim still prevents a physical violation | 1 | pass | pass | 574,436,110 | 1,560,217,500 | 62 | minimized automaton | 31101.4 | – |
| A5a | collection without the 'never authorized' condition: the model does not distinguish this condition | 1 | pass | pass | 7,002,885 | 15,174,261 | 57 |  | 18.3 | – |
| A5h | collection without the 'holds nothing' condition: the model does not distinguish this condition | 1 | pass | pass | 4,544,653 | 10,049,026 | 55 |  | 11.8 | – |
| A1 | no cross-claim recheck at authorization (holders gate and coverage removed): two live holders | 1 | violation of CAP | violation of CAP | 652 | 952 | 45 |  | 0.0 | 17 |
| A1f | same removal, all invariants: the open account first holds an infeasible family | 1 | violation of FEAS | violation of FEAS | 528 | 699 | 45 |  | 0.0 | 15 |
| A1c | coverage removed, holders gate kept: a replacement takes another task's reserved window | 1 | violation of COMPLETE | violation of COMPLETE | 50,233 | 82,022 | 47 |  | 0.1 | 38 |
| A1cf | same removal, all invariants: the open account holds an infeasible family | 1 | violation of FEAS | violation of FEAS | 1,566 | 2,097 | 46 |  | 0.0 | 15 |
| A2 | R2 removed on the same-cell exchange: a delayed command response settles a live holding | 1 | violation of SOUND | violation of SOUND | 724 | 1,229 | 44 |  | 0.0 | 19 |
| A3 | R3 removed: key confirmation settles the holding before release | 1 | violation of SOUND | violation of SOUND | 471 | 742 | 19 |  | 0.0 | 18 |
| A4 | re-arm after the commit point (stage test removed; SOUND and CAP not checked) | 2 | violation of ONCE | violation of ONCE | 72,395 | 221,378 | 43 |  | 0.1 | 18 |
| A5 | collection of any failed record (both conditions removed), all invariants | 1 | violation | violation of SOUND | 879 | 2,458 | 39 |  | 0.0 | 18 |
| A5o | same, SOUND and CAP not checked (with them, the shortest trail violates SOUND first): the NH is sent twice | 1 | violation of ONCE | violation of ONCE | 235,151 | 839,102 | 39 |  | 0.6 | 29 |
| A5s | same, ONCE not checked: a record that still holds a live procedure is collected | 1 | violation of SOUND | violation of SOUND | 879 | 2,458 | 39 |  | 0.0 | 18 |
| A5r | collection of an authorized record that is released and unconfirmed ('holds nothing' read as no unreleased holding) | 1 | violation of ONCE | violation of ONCE | 200,393 | 646,118 | 39 |  | 0.4 | 29 |
| A6 | a second task accepted after the last authorization instant | 1 | violation of G1 | violation of G1 | 216,631 | 622,495 | 38 |  | 0.4 | 32 |
| A7 | collection callable at any step, before the failure is reported | 1 | violation of REPORTED | violation of REPORTED | 15,613 | 33,549 | 47 |  | 0.0 | 15 |
| A8 | pair test removed: a second derivation toward the same cell parameters is allowed and used | 1 | violation of ONCE | violation of ONCE | 67,812 | 174,661 | 48 |  | 0.1 | 19 |
| A8d | pair test removed, ONCE not checked: a derivation toward cell parameters whose key was given away | 1 | violation of DERIV | violation of DERIV | 67,812 | 174,661 | 48 |  | 0.2 | 19 |
| A9 | the set of used cell parameters cleared at a new offer instead of staying with the material | 1 | violation of ONCE | violation of ONCE | 808,757 | 1,829,771 | 53 |  | 1.6 | 25 |
| A10 | an Xn answer is applied to the preparation open now, all checks | 1 | violation | violation of ONCE | 121,862 | 321,674 | 52 |  | 0.3 | 21 |
| A10o | same, KEYOPEN not checked | 1 | violation of ONCE | violation of ONCE | 121,862 | 321,674 | 52 |  | 0.3 | 21 |
| A10k | same, ONCE not checked (ONCE and KEYOPEN break in the same step; ONCE is asserted first) | 1 | violation of KEYOPEN | violation of KEYOPEN | 121,862 | 321,674 | 52 |  | 0.3 | 21 |
| A11 | only a re-establishment in the source cell ends the preparation | 1 | violation of PREPEND | violation of PREPEND | 28,097 | 62,952 | 48 |  | 0.1 | 18 |
| A12 | while the re-install is pending the UE counts as having no task | 1 | violation of NHACC | violation of NHACC | 25,445 | 55,826 | 48 |  | 0.1 | 18 |
| X1 | isolation off (default): UE1 in the fault set, its fallback expires unauthorized and stops UE2's accepted refresh | 2 | violation of CONTAIN | violation of CONTAIN | 711,578 | 2,235,038 | 43 |  | 1.4 | 28 |
| X2 | isolation on, invalidation without the per-UE containment: clearing UE1's context stops UE2 | 2 | violation of CONTAIN | violation of CONTAIN | 1,409,405 | 4,640,436 | 43 |  | 3.8 | 28 |
| X3 | K=1: UE1's quarantined holding blocks UE2's overlapping refresh | 1 | violation of CONTAIN | violation of CONTAIN | 242,797 | 684,516 | 36 |  | 1.0 | 33 |
| X4 | K=2: a third UE's timed-out ordinary booking is quarantined and stops the account for both refreshes | 2 | violation of CONTAIN | violation of CONTAIN | 1,591,429 | 4,016,044 | 53 |  | 3.8 | 34 |
| X5 | healthy but evidence may lag one slot: release booked at the holding end fails the task | 1 | violation of COMPLETE | violation of COMPLETE | 75,546 | 128,963 | 45 |  | 0.1 | 43 |
| W1 | a consuming handover completes the accepted refresh | 1 | reachable | reached | 30,464 | 43,175 | 47 |  | 0.0 | 45 |
| W2 | a movement is refused for capacity and the preserved fallback completes | 1 | reachable | reached | 57,433 | 77,018 | 52 |  | 0.1 | 45 |
| W3 | a command response arrives after key confirmation and gets no settlement authority | 1 | reachable | reached | 49,767 | 67,871 | 47 |  | 0.1 | 44 |
| W5 | capacity stop after a committed failure, reopened by late release evidence, UE2 completes | 1 | reachable | reached | 1,589,611 | 3,940,858 | 44 |  | 3.7 | 43 |
| W6 | UE1's committed refresh fails and UE2 is authorized afterwards and completes | 2 | reachable | reached | 7,104,630 | 21,432,577 | 43 |  | 23.8 | 35 |
| W7 | an ordinary booking times out, stops the account, and its late release reopens it | 2 | reachable | reached | 3,613,598 | 9,212,161 | 49 |  | 9.7 | 40 |
| W8 | UE1's first task fails ARMED, is collected, a second task on the same NH completes | 1 | reachable | reached | 1,767,861 | 4,238,646 | 48 |  | 4.5 | 45 |
| W9 | refused preparation, re-armed, the refresh completes | 1 | reachable | reached | 20,565,691 | 50,502,230 | 53 |  | 57.8 | 46 |
| W10 | preparation unanswered at the end of the holding, cancelled and re-armed, the refresh completes | 1 | reachable | reached | 18,687,156 | 46,875,630 | 54 |  | 50.8 | 45 |
| W11 | failure after the commit point: one failure record, no re-arm | 1 | reachable | reached | 2,714,387 | 7,322,987 | 48 |  | 6.7 | 36 |
| W12 | Xn authorization undone, the task fails ARMED, is collected, a second task completes; the set of used cell parameters is non-empty | 1 | reachable | reached | 21,340,760 | 52,087,439 | 54 |  | 61.3 | 47 |

The witness rows are recorded in `RESULTS.json` as violations of the assertion `WITNESS`.
