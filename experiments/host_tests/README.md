# Host tests

Tests of the CU's C code on a host, without radio: the account core `nr_ebar_deadline.c`, the adapter
`nr_ebar_deadline_oai.c` with the re-planning module `nr_ebar_room.c` that it includes, the claim registry and release
table, the E1 evidence module, and function bodies copied from `rrc_gNB.c` and `rrc_gNB_mobility.c`. They build
against stub headers and a virtual clock, with AddressSanitizer and UndefinedBehaviorSanitizer. One group tests the
DU's matching of a release command. All sources come from the patched OpenAirInterface tree that `src/oai/apply.sh`
writes (`EBAR_OAI`, default `src/oai/tree`). An arm without a check uses a copy of the source with the check removed
by `harness/mutate.py`, or with a control patch of `src/oai/variants/` applied.

Requirements: Linux on x86-64 with at least three logical CPUs (the timing groups read the time-stamp counter and pin
to CPU 2), bash 4, gcc with ASan and UBSan, git, patch, coreutils and util-linux (`timeout`, `taskset`), Python 3.10
or later, and the tree. `scalability/analyze.py` also needs numpy and matplotlib.

```
bash run.sh                                   # every group, about 18 minutes on 12 logical CPUs
bash run.sh context_binding directed          # only the named groups
bash timing_session.sh build ROOT             # the timing programs of scalability and replanning_cost
bash timing_session.sh run ROOT OUT           # three timed runs, about 28 minutes
```

`run.sh` builds below `EBAR_HOST_WORK` (default `/tmp/ebar_host_tests`) and writes `results/<group>/` and
`results/summary.txt` there: one line per check with the value obtained and the expected value (`SAME` or `DIFF`).
The stored outputs in `results/` come from gcc 13.3 on Ubuntu 24.04 under WSL2: `summary.txt` (75 lines, all
`SAME`) and the console `run_console.txt`.

## Where each result is stored

| Result | Stored file in `results/` | `run.sh` group |
|---|---|---|
| adapter regression | `adapter_suite/adapter_suite.log` | adapter_suite |
| core unit | `core_unit/core_unit_off.out`, `core_unit_on.out` | core_unit |
| re-planning module | `replanning_unit/replanning_unit.out`, `replanning_unit_sanitizers.out` | replanning_unit |
| re-planning through the adapter | `release_handling/release_handling_replanning.out` | release_handling |
| target contexts of a handover | `release_handling/release_handling_target_setup.out`, `release_handling_target_context.out` | release_handling |
| move first | `release_handling/release_handling_move_before_refresh.out` | release_handling |
| re-establishment requalification | `reestablishment/reestablishment_evaluated.out`, `reestablishment_no_requalification.out` | reestablishment |
| Xn takeover: re-arm, commit point, settlement, pair test | `xn_takeover/xn_takeover.out`, `xn_takeover_arms.out`, `xn_vertical_switch.out` | xn_takeover |
| an Xn answer acts only on the preparation it answers | `xn_answer/xn_answer.out` | xn_answer |
| failure before authorization, collection, second offer | `failure_collection/failure_collection.out`, `failure_collection_arms.out` | failure_collection |
| the DU's matching of a release command | `du_release_match/du_release_match.out`, `du_release_match_sanitizers.out` | du_release_match |
| phase grid | `portable/portable_current_contract.log`, `portable_release_resume.log`, `phase_grid.csv` | portable |
| isolation witness | `containment_witness/WITNESS_RESULT.json` | containment_witness |
| installation window | `install_window/RESULT.json`, `summary.txt` | install_window |
| directed containment and exhaustion, task containment | `directed/*.out` | directed |
| binding to the UE context | `context_binding/`, `release_request_check/`, `release_complete_check/`, `dispatch_check/` | the four groups of these names |
| raised limits | `scalability/RESULTS.json` (checks) | scalability |
| rules R1 and R3 removed | `rule_removal/ABLATION_RESULT.json` | rule_removal |
| rule R2 | `response_tags/RESULT.md`, `RESULT.json` | response_tags |
| cost of installation, refusal chain, watchdog pass; growth exponents | `scalability/RESULTS.json` | scalability; `timing_session.sh`, then `scalability/analyze.py` |
| cost of re-planning, module and adapter | `replanning_cost/REPORTED.json` | replanning_cost; `timing_session.sh`, then `replanning_cost/summarize.py` |

## Harness

- `harness/run_adapter_suite.sh` builds the tree's adapter suite with the release table and E1 glue linked.
- `host_knobs.py` removes the two `unsetenv` lines from `reset_module()` in a copy of the adapter test host, so that
  the isolation and reopening switches set by a driver survive the reset. Used by `portable/`,
  `containment_witness/`, `install_window/` and `directed/`.
- `add_iw_fixture.py` adds a one-shot clock jump to the host for the installation-window scenarios.
- `release_handling/harness/add_xn_hooks.py` adds to the release-handling host models of the four functions of
  `rrc_gNB_XNAP.c` that the adapter calls during an Xn takeover: the Handover Cancel, the restore and the release of
  the fresh NH, and the release toward the previous source. With the tree's `EBAR_PARTB_HOST_HOOKS` these functions
  are left to the host.

`-D` switches select an arm: `LSID_PATCHED`, `RR1_PATCHED`, `RC1_PATCHED`, `ND1_PATCHED` (with the check),
`NO_VERSION_CHECK`, `NO_CONTAINMENT`, `ABLATE_A1`, `ABLATE_A3` (without), `WITH_REQUALIFICATION` (the scenarios of
re-establishment on the evaluated sources). `SCEN_FILE` names the scenario file of the release-handling host.
`EBAR_PARTB_TEST_ARMS` compiles the test arms of the Xn takeover and of the collection; each drops one condition of a
rule when the scenario runs with `ARM=1`.

## Groups

Counts are those of `results/summary.txt`.

**adapter_suite.** The tree's adapter regression suite: 252 checks, 0 failures, 49 scenarios. Two of its cases,
R7-10#1 and D6, test the joint check against another UE's reservation and run with `OAI_EBAR_T_NO_MAKE_ROOM=1`; the
same two shapes run with re-planning in `scen_replanning.c` (release_handling).

**rule_removal.** The core with rule R1 or R3 removed. In the evaluated core one holder is authorized at K = 1 and
the second UE is refused. With R1 removed (`ABLATE_A1`) two holders are authorized on the replacement path. With R3
removed (`ABLATE_A3`) the holding is deleted at key confirmation and the second UE installs over it.

**response_tags.** Rule R2: an F1 UE Context Modification Response is matched to the exchange the CU captured. The
handler is extracted from `rrc_gNB.c`, compared with `host/recorded_extract.inc` (comments and whitespace ignored)
and compiled in 13 builds: the handler of the tree, six single edits and six combinations. Two scenarios drive each
build: vector A, a stale completion-notification response, and vector B, a command response delivered after key
confirmation. A variant is killed when an expectation of the tree's handler fails on it.

- E3c (settlement keyed on the current phase instead of the captured step) is killed by vector B only.
- E3a is killed by one of the 22 checks ported from the tree's `F1AP/tests/portable/test_feedback.c`.
- E1, E2, E3b and E4 are not killed by these scenarios.

Every check of the group passes, and the adapter suite inside every variant gives 252 checks, 0 failures. Kill matrix
and diffs: `results/response_tags/RESULT.md`.

**context_binding.** State bound to the UE context object, not to the reusable UE number. With the binding 76
checks pass; without it (`no-context-binding`) 7 of 28 fail. The adapter suite gives 252/0 in both.

**release_request_check.** A UE Context Release Request is ignored when its DU UE identifier is held by another UE
object. With the check 18 of 18 pass; without it 6 of 16 fail.

**release_complete_check.** A Release Complete finishes a release only for the UE object that holds its DU UE
identifier on the sending association. With the check 22 of 22 pass; without it 7 of 20 fail.

**dispatch_check.** No handover is dispatched after the CU has commanded the UE's release. With the check 10 of 10
pass; without it 4 of 9 fail.

**release_handling.** Release commands, Release Completes and handover dispatch through the tree's adapter and the
extracted RRC bodies (`release_handling/harness`): 23 scenarios in eight switch settings, 120 checks per setting.

| Switches | Failed |
|---|---|
| all off | 22 |
| the release table (`OAI_EBAR_R_RELEASE_STATE`) | 17 |
| the handling of an authorized dispatch that `nr_rrc_trigger_f1_ho` refuses (`OAI_EBAR_R_T7_FIX`, the twelve `t7_*` scenarios) | 7 |
| both | 4 |
| both, with the same-cell instance check (`OAI_EBAR_R_SC_INSTANCE`) | 1 |
| as above, with the age floor of outstanding commands (`OAI_EBAR_R_RS_AGE_FLOOR`) | 1 |
| the last two again with ageing of outstanding commands (`OAI_EBAR_RS_AGEING=1`) | 1, 1 |

The failure left in the last four settings is a check of `rv_tgtlost` (the target DU loses its association after the
target context was created). `dup_tretshort` (a second AMF release command 5 ms after a 50 ms retirement timer) and
`lostq_tretshort` (a release command lost after the queue) are counted apart: 2 of 7 failed for `dup_tretshort` with
ageing and without the floor, 0 of 7 otherwise. The release-table test (`release_handling/release_state`) gives 72
checks, 0 failed.

Five further scenario files run on the same host, each built into its own binary, with the five switches of the
image environment:

- `scen_no_ageing.c`: the release table and the AMF command path without ageing (`noage_key`, `noage_amf`):
  2 scenarios, 33 checks, 0 failed; with `OAI_EBAR_RS_AGEING=1`, 2 scenarios, 20 checks, 0 failed.
- `scen_target_context.c`: an ordinary handover that the UE does not execute, with the target's Complete after the
  source's, before it, or missing; a completed handover; a failed refresh executed by a handover, whose claim lists
  the target context. 5 scenarios, 37 checks, 0 failed.
- `scen_target_setup.c`: the target DU does not answer the UE Context Setup, or answers after the time-out (with the
  UE object still present, and after its CU UE id was given to another UE object), or answers in time and the
  handover completes; a handover with the same CU UE id toward that DU while the setup is pending; the end of the
  target's association epoch. Each case for an ordinary booking and for a record executed by a handover (the
  reused-id case for the booking only). 11 scenarios, 112 checks, 0 failed.
- `scen_move_before_refresh.c`: handover requests of a UE whose refresh is installed in the takeover mode (install
  value 7). The test switches `OAI_EBAR_T_NO_RIDE_UE` and `OAI_EBAR_T_NO_RIDE_N` make a request unable to take the
  refresh over. 12 scenarios, 81 checks, 0 failed.
- `scen_replanning.c`: re-planning of other UEs' reservations at a handover request, for a takeover
  (`mk_takeover`), a move first (`mk_move_first`) and an ordinary handover (`mk_ordinary`), each also with
  `OAI_EBAR_T_NO_MAKE_ROOM=1` (`*_off`); no plan (`mk_no_plan`, whose refusal line is the one written with
  re-planning off, apart from time and session), `mk_frozen`, `mk_margin`, the commit-time checks (`mk_commit_*`,
  built with `-DEBAR_ROOM_TEST_SEAM`) and the three shapes that the adapter suite and `portable/current_contract.c`
  run with re-planning off (`mk_shape_*`). 18 scenarios, 119 checks, 0 failed.

The next three groups run on the same host with the five switches of the image environment, built with
`-DEBAR_ROOM_TEST_SEAM`; each scenario prints one `RESULT` line with its checks.

**reestablishment.** Requalification of a waiting refresh after an RRC re-establishment
(`release_handling/harness/scen_reestablishment.c`). Built on the evaluated sources (`-DWITH_REQUALIFICATION`) and
on a copy of the tree's RRC directory with the control `src/oai/variants/no-requalification.patch`. The switches of
the Xn takeover and of the collection of failures are unset.

- `reest_dedicated`, `reest_dedicated_other_du`: UE A's refresh, planned at T + 900 ms, is installed; at T + 200 ms A
  re-establishes on the same DU with a new DU UE id, or on another DU. The refresh is qualified again for the new DU
  context with the same record, planned start and deadline, starts at its planned start and is confirmed before its
  deadline.
- `reest_unqualified_fenced`: the new DU context has no route. The refresh fails before authorization, its failure
  is reported, and the record stays and fences the UE.
- `reest_takeover`: the refresh is installed with value 3; after the re-establishment a handover request of A takes
  it over.

Without the requalification the refresh fails at its planned start (`QUALIFICATION_LOST`, never authorized) and A's
later requests are refused. Evaluated: 4 scenarios, 21 checks, 0 failed; control: 4 scenarios, 20 checks, 0 failed.

**xn_takeover.** Takeover of a refresh by an outgoing Xn handover (`release_handling/harness/scen_xn_takeover.c`, on
the host with `add_xn_hooks.py`). The scenario calls the adapter's `nr_ebar_dl_xn_execute()` with the four steps that
`rrc_gNB_XNAP.c` supplies (prepare, take and derive, send, abandon), and calls the Handover Preparation Failure, the
acknowledge with the command dispatched, the target's UE Context Release and the source cleanup command as
`rrc_gNB_XNAP.c` calls them. K = 1, C = 2, guard 10 ms, J 20 ms, L 800 ms. 43 scenarios, 263 checks, 0 failed:

- `rearm_<ending>_<time>` (18 scenarios): a preparation ends before the commit point, by a Handover Preparation
  Failure (`refused`), a failed send (`send_failed`) or its expiry with a Handover Cancel (`expired`); before or
  after the planned start, after the planned start + J but before the last authorization instant (`late`), or past
  it; with or without another UE's reservation admitting the re-armed task. The task is re-armed with its planned
  start, or installed again from the present instant, or fails before authorization when neither is admitted. No key
  of the ended preparation is sent.
- `committed_no_arrival`, `committed_reestablishment`: the command was dispatched and the target's release does not
  come, or the UE re-establishes at the source. Nothing is retried, the task fails and the context is retired.
- `confirmed_settlement`: the refresh is confirmed on the target's UE Context Release; the permit returns on the
  source DU's Release Complete.
- `pair_check_xn`, `pair_check_f1_dedicated`, `pair_check_f1_takeover`, `pair_check_serving_cell`,
  `pair_check_unknown`: after a refused preparation toward a pair, a derivation toward that pair is refused for each
  executor; off the owning thread, or without a registry entry, the check refuses.
- `step_order`: the authorization comes before the take of the NH and the derivation. When it is refused (another
  UE's dedicated refresh holds the permit), nothing is derived and the task stays ARMED.
- `xn_gate_without_vertical_switch`, `xn_gate_with_vertical_switch`: without the takeover the Xn gate authorizes the
  refresh only with `OAI_EBAR_XN_VERTICAL_NH=1`; otherwise the request is refused (`XN_HO_NOT_VERTICAL`) and the task
  stays ARMED.
- `ack_not_dispatched`, `ack_not_dispatched_path_gone`: an acknowledge whose command cannot be dispatched ends the
  preparation before the commit point.
- the remaining 12: a pending re-install counts as a task; a re-install that waits on a transient reason; settlement
  by the source DU context instance; the expiry scan before every core call, at the expiry, one jitter late and
  beyond it; a refused take re-arms without a restore; an N2 trigger keeps the material and its pairs; a refused kept
  start falls through to the re-install; a failure in the expiry window; and a failure after the arrival's release,
  sent or being retried.

The arm build (`-DEBAR_PARTB_TEST_ARMS`, `ARM=1`) drops one condition per scenario. 4 scenarios, 18 checks, 0 failed:

- `committed_reestablishment`: a re-arm after the commit point leaves the task ARMED after the command.
- `pair_check_xn`: without the pair test a second derivation goes toward the refused preparation's pair.
- `step_order`: with the derivation before the authorization, the take is still refused by the NH predicate.
- `ack_not_dispatched`: an acknowledge whose command was not dispatched, taken as the commit point, loses the refresh
  and retires the context although no key was sent.

Eleven of the scenarios run again with `OAI_EBAR_XN_VERTICAL_NH=1` and give the same sequence of `EBAR_DL` events
as without it (time, session and the boot line's value removed): 11 of 11 (`xn_vertical_switch.out`).

**failure_collection.** A refresh that fails before authorization (`scen_xn_takeover.c`, test switch
`OAI_EBAR_T_HOLD_DISPATCH_UE`). 6 scenarios, 42 checks, 0 failed:

- `collected_reoffer`: the failed record is reported and collected, the UE's handover is admitted, and the same
  material offered again is installed with its deadline and confirmed. A second install that names the collected
  operation is refused (`COMMAND_BAD_ID_DETAIL reason=operation_collected`).
- `collected_no_reoffer`, `collected_ue_gone`: no new offer follows, or the UE object goes away; nothing is sent.
- `committed_not_collected`: a failure after authorization is not collected.
- `reported_before_collection`: the record is reported before it is collected.
- `registry_full` (built with a registry of two entries): an offer whose material cannot be registered is refused,
  and accepted once a UE context has ended.

In the arm build, collecting a record that still holds something lets a quarantined holding leave the account
(`committed_not_collected`, `ARM=1`): 1 scenario, 3 checks, 0 failed.

**xn_answer.** The two Xn answer handlers of the source RRC let an XnAP Handover Request Acknowledge or Handover
Preparation Failure act only on the open Xn source preparation it answers. `release_handling/harness/xn_answer_host.c`
includes the tree's `rrc_gNB_xnap_answer.h` unchanged and builds handover contexts as the allocation sites do: F1,
N2, the Xn takeover with a token, the plain Xn trigger without one. An answer acts only when the open context is an
Xn source context and the tokens are equal (both zero for the plain trigger). It does not act on an F1 or N2 context,
on a takeover with another token or none, or on a plain trigger when it carries a token. 7 scenarios, 21 checks, 0
failed.

**du_release_match.** The DU's matching of a UE Context Release Command by both F1AP identifiers: the tree's unit
test `openair2/LAYER2/NR_MAC_gNB/tests/test_ebar_du_release_match.c` of `ebar_du_release_match.h`, plain and with the
sanitizers: 9 checks, 0 failures in both. The handler around it in `mac_rrc_dl_handler.c` is not compiled on the host.

**install_command.** The parser of the CI command `deadline` that installs a refresh
(`common/utils/telnetsrv/telnetsrv_ci_parse.h`), with the tree's test `common/utils/telnetsrv/tests/telnetsrv_ci_parse_test.c`
built as its CMake target builds it. Install values 0, 1, 3, 5 and 7 are passed on with every field; 2, 4, 6 and 8,
an unknown kind, trailing characters and a missing field are refused. The test exits with 0.

**e1_evidence.** The E1 evidence module on its own: 27 cases, 0 failed.

**portable.** Two drivers on the adapter and core.

- `current_contract.c` checks the rules of the account in directed cases (1453 checks, 0 failures) and prints the
  outcome per phase case, 360 rows (`results/portable/phase_grid.csv`). Its first case, a takeover against another
  UE's reservation at K = 1, runs with `OAI_EBAR_T_NO_MAKE_ROOM=1`; `mk_shape_ride` of `scen_replanning.c` runs it
  with re-planning.
- `release_resume.c` checks release evidence and the reopening of a capacity stop (1475 checks, 0 failures). Its
  `recovery_cases` include a capacity stop at K = 2 (two late holders and one future reservation) that reopens only
  when attributed releases let the remaining claims fit.

Columns of `phase_grid.csv`: the install mode (`ED`, `WD`, `MR`, `WC`), the time of the UE's handover request
(`req`, ms after o), K, C_start, the order of watchdog and request in a millisecond (0 watchdog first), the key
confirmation (`q`, ms after o), the UE's arrival at the target (ms after o), the handovers and dedicated refreshes
started, the refused requests, and the task's final phase (3 = DONE); -1 is "none".

**core_unit.** The tree's core unit test with the Xn rollback compiled out and in: 77 of 77 in both. The target state
test `rrc_ebar_target_h1_state_test` exits with 0.

**replanning_unit.** The tree's unit test of the re-planning module (`openair2/RRC/NR/tests/test_nr_ebar_room.c`;
the cases are listed in the test source), built with `-O2 -Werror` and with the sanitizers: 261 checks, 0 failures
in both. The module alone compiles with `-std=c11 -Wall -Wextra -Werror`.

**containment_witness.** A committed refresh fails. With isolation off the account stops; with isolation on only
the UE's own record is quarantined. 10 checks, 0 failures.

**install_window.** A record ends inside the 2 ms between the start of an installation and its commit. Without the
installation version check the installation is accepted with UE1 still running, and the next tick stops the account
(a capacity stop). With the check the installation is refused and the account stays open. The adapter suite gives
252/0/49 in both variants.

**directed.** Scenarios through the adapter and core, named by group in `directed/directed_tests.c`:

- FB-A: the installation window and the installation version check;
- FB-B (K = 2) and FB-C (K = 1): a committed refresh that fails before key confirmation, with isolation on and, as
  controls, off;
- FB-C2: late attributed release evidence after such a failure has stopped the account, with reopening on and off;
- FB-D: capacity exhausted by claims whose release evidence never arrives;
- FB-E: 32 failed records (failure-history exhaustion); FB-E2: the failures accumulated first and their late
  retirements afterwards;
- FB-F: `ebar_dl_invalidate()` on an account that is already stopped for capacity.

51 scenarios, 786 checks, 0 failures. Without the installation version check 7 checks fail, all in FB-A (control
expectations: 2 scenarios, 19 checks, 0 failures). Without the per-UE containment the suite gives 57 scenarios and
874 checks, of which 35 fail, all in the six context-clear scenarios with isolation on. The six further scenarios,
whose names begin with `NC1.` (the driver built with `NO_CONTAINMENT`), run these again with the expectations of the
code without the containment and pass.

The group has three more suites, none with a failure:

- the core driver `core_accumulate_first.c` (32 failures kept, then all their retirements): 3 scenarios, 32 checks;
- the tree's task-containment suite (`openair2/RRC/NR/tests/adapter/test_task_containment.c`, cases ISO01 to
  ISO09): 9 cases, 88 checks;
- the time-profile suite: 36 scenarios, 169 checks.

**failure_entry_benchmark.** The cost of entering task failure on the timer and protocol-failure paths, with up to
32 outstanding tasks: `BENCHMARK_COMPLETE 76000 38` (76,000 timed samples in 38 cells); `results/failure_entry_benchmark/`.

**scalability.** The account limits raised from 32 to 1024 tasks. The limits are the definitions `EBAR_DL_MAX` and
`EBAR_DL_ORD_MAX` in `nr_ebar_deadline.h` (bookings at a quarter of the tasks). Every core array and adapter table
sized from them follows; the per-DU association table (64) and the CU's queue of pending UE Context Modifications
(256) keep their sizes.

- The unit test passes 77 of 77 in the 15 builds whose booking table stays at 8 entries. In the builds whose booking
  table is scaled it stops at test 74, because three fixtures assume eight bookings.
- The adapter suite gives 252/0/49 at all six sizes.
- A check harness passes 18,518 checks under the sanitizers at 1024 tasks.

`run.sh scalability` builds, checks and times one run into `$EBAR_HOST_WORK/results/scalability/raw/` (the build's
files and `bench_v<N>.jsonl`); `python3 scalability/analyze.py final DIR` summarizes such a directory. `RESULTS.json`
holds per case the values of every run, the reported value and the spread.

**replanning_cost.** The cost of an admission that re-plans reservations (`replanning_cost/run_cost.sh`, which also
runs on its own with an output directory).

- `bench_replanning.c` times `ebar_room_admit()` with commit on the account core alone: the test-bed shapes, and
  cells at the compiled bound (32 records, 8 bookings) found by a seeded random search of 4000 cells (the first
  admitted cell with one move, and the admitted and refused cells with the most trials).
- `scen_bench_admission.c` times admissions through the adapter on the release-handling host: an ordinary request
  and a takeover check, both admitted at once at the bound (their code is the same with and without re-planning);
  the test-bed shape, where the request is refused without re-planning and admitted with B's reservation re-planned
  with it; and the case without a plan.

The adapter without re-planning is the tree's adapter with `replanning_cost/without_rule.patch` applied.
`run.sh replanning_cost` builds and times once into `$EBAR_HOST_WORK/results/replanning_cost/` (the three `.jsonl`
files and `ENV.txt`, flat); its check compares the cases, their decisions and trial counts with
`results/replanning_cost/rep1`.

## Timing of scalability and replanning_cost

Each sample is one call of the evaluated code from the same restored state; gcc 13.3 with `-O2 -march=native`, no
sanitizers. Per case and run: 1,000 untimed and 20,000 timed calls (above 0.5 ms per call: 3 untimed and as many as
fit in 2 s, at least 21), timed with the time-stamp counter on core 2. The stored results are six runs, `rep1` to
`rep6`, in two sessions of three, each after a restart of the VM. The reported value of a case is the median of its
six medians (and of its six 99th percentiles); growth exponents are fitted to the reported medians. The six medians
of a case differ by at most 75.4% of the reported value for calls below 1 µs, 53.1% for calls of 1 µs to under 10 µs,
and 16.9% for calls of 10 µs and more.

The stored `results/scalability/` and `results/replanning_cost/` have the layout of `timing_session.sh`, not that of
`run.sh`. The two sessions are two calls of `timing_session.sh run ROOT OUT` with the programs of one
`timing_session.sh build ROOT`; the second session's three repetitions are stored as `rep4` to `rep6`.

| Stored file | Produced by |
|---|---|
| `scalability/raw/rep<r>/` (`bench_v<N>.jsonl`, `.err`, `status.jsonl`) | `timing_session.sh run`: `OUT/scalability/raw/rep<r>/` |
| `replanning_cost/rep<r>/` (the three `.jsonl` files, `ENV.txt`) | `timing_session.sh run`: `OUT/replanning_cost/rep<r>/` |
| `scalability/ENV.txt`, `replanning_cost/ENV.txt` (the same text) | `OUT/ENV.txt` of the two sessions one after the other, each under a line `== runs repA to repB: ...` that names its repetitions |
| `scalability/raw/` outside `rep*/` (unit-test, adapter-suite and check logs, `status.jsonl`, `check_v*.jsonl`, `san_check_v1024.jsonl`, `*.su`, `header_v*.diff`, `define_probe*`, `inputs.txt`, `machine.txt`) | `timing_session.sh build ROOT` on the same tree: the files of `ROOT/scal_build/` without `RUNLOG.txt` |
| `scalability/raw/SOURCE.txt`, `replanning_cost/SOURCE.txt` | two lines that name the session of each repetition (no script writes them) |
| `scalability/RESULTS.json`, `scalability/scalability_time_vs_claims.png` | `python3 scalability/analyze.py session results/scalability/raw` |
| `replanning_cost/REPORTED.json` | `python3 replanning_cost/summarize.py results/replanning_cost` |

Run from this directory, the last two commands rewrite the stored files from the stored inputs. To summarize a new
session, copy the build's files into its directory first; `analyze.py session` reads them from the directory it is
given:

```
bash timing_session.sh build ROOT
bash timing_session.sh run ROOT OUT
cp ROOT/scal_build/* OUT/scalability/raw/
python3 scalability/analyze.py session OUT/scalability/raw      # OUT/scalability/RESULTS.json and the figure
python3 replanning_cost/summarize.py OUT/replanning_cost        # OUT/replanning_cost/REPORTED.json
```

For several sessions, put their `rep` directories side by side as `rep1` to `repN` in one directory before running
the two scripts.

Reported values of `replanning_cost` in µs (median, 99th percentile; spread of the six medians). `testbed_*` is the
re-planning module in the test-bed shape, `bound_*` the module at the compiled bound:

| `replanning_module.jsonl`: case | tasks / live bookings | outcome | trials | median | p99 | spread |
|---|---|---|---|---|---|---|
| `testbed_booking_1task_2ue` | 1 / 0 | admitted | 4 | 0.350 | 0.420 | 17.1% |
| `testbed_takeover_2tasks_2ue` | 2 / 0 | admitted | 4 | 0.390 | 0.460 | 17.9% |
| `testbed_movefirst_2tasks_2ue` | 2 / 0 | admitted | 4 | 0.475 | 0.540 | 18.9% |
| `testbed_no_plan_2tasks_3ue` | 2 / 0 | refused (no plan) | 17 | 1.63 | 1.88 | 18.5% |
| `bound_typical_booking` | 32 / 7 | admitted | 39 | 215 | 282 | 2.0% |
| `bound_worst_admitted_booking` | 32 / 7 | admitted | 51 | 273 | 360 | 2.4% |
| `bound_worst_refused_booking` | 32 / 7 | refused (no plan) | 50 | 282 | 372 | 2.7% |
| `bound_typical_takeover` | 32 / 7 | admitted | 34 | 205 | 271 | 1.5% |
| `bound_worst_admitted_takeover` | 32 / 7 | admitted | 34 | 205 | 270 | 1.6% |

Of the 4000 random cells, 221 refused the request for capacity with reservations of other UEs in the cell; the
largest minimal set was 1.

| Adapter: case | without re-planning | with re-planning |
|---|---|---|
| `admitted_ordinary_request` (bound) | 5.63 / 7.89; 2.0% | 6.30 / 8.81; 4.1% |
| `admitted_ride_check` (bound; takeover check) | 2.35 / 2.72; 5.1% | 2.68 / 3.13; 5.4% |
| `refused_capacity_ordinary_request` (test-bed shape) | 1.04 / 2.16; 7.9% | |
| `room_ordinary_request_commit` (test-bed shape) | | 2.55 / 3.89; 7.7% |
| `room_ride_check_decision` (test-bed shape; takeover check) | | 0.600 / 0.681; 9.7% |
| `refused_no_plan_ordinary_request` (test-bed shape) | 1.04 / 2.22; 3.8% | 2.72 / 4.01; 8.4% |
