# EBAR on OpenAirInterface

The EBAR changes to OpenAirInterface (OAI) as one patch against the upstream tag 2026.w35, seven small control
patches, and the files that fetch, patch and build the RAN. The patch gives the build of the first-stack runs (the
evaluated build; its image is the evaluated image). One image serves every RAN process of a run: gNB-CU-CP,
gNB-CU-UP, gNB-DU and both UEs. A control is the evaluated build with one check changed or one rule removed; runs
that name a control use its image (see Controls).

| File | Content |
|---|---|
| `ebar.patch` | the evaluated build: 326 files (219 new, 107 changed), 53733 lines added, 672 removed |
| `variants/*.patch` | seven control builds, each applied on top of `ebar.patch` |
| `apply.sh` | clones the tag and applies `ebar.patch`, optionally one control patch, into `tree/` |
| `Dockerfile`, `build.sh` | build the RAN image `ebar-ran` from that tree |

Other parts of this package refer to the patched tree as `$EBAR_OAI` (default `src/oai/tree`).

## Applying

```sh
sh apply.sh                       # tree/ = OAI 2026.w35 + ebar.patch (the evaluated build)
EBAR_OAI=/path/oai-x sh apply.sh no-request-check     # another tree with a control patch on top
```

`apply.sh` makes a shallow clone of the tag (about 130 MB) and applies the patches without committing them, so
`git -C tree diff` shows every change. Needs git and network access. The upstream repository is
`https://gitlab.eurecom.fr/oai/openairinterface5g.git`; `OAI_URL` selects another copy of it (the tag is also at
`https://github.com/duranta-project/openairinterface5g.git`).

## Building the image

```sh
sh build.sh                                   # image ebar-ran from tree/
EBAR_OAI=/path/oai-x sh build.sh              # image ebar-ran:no-request-check (tree made with apply.sh no-request-check)
sh build.sh my-registry/ebar-ran:test         # any other tag: first argument, or EBAR_IMAGE
```

The default tag is `ebar-ran` for the evaluated build and `ebar-ran:<control>` for a tree made with
`apply.sh <control>` (`apply.sh` records the name in `.git/ebar-variant`). The test-bed compose files use
`ebar-ran` unless `XN_OAI_IMAGE` names another image.

`Dockerfile` builds `nr-softmodem`, `nr-cuup`, `nr-uesoftmodem` and their modules on the tag's base recipe, with
sources in `/oai-ran` and binaries in `/oai-build` (the paths of the compose files), and sets the five image
switches below. Needs Docker with BuildKit, network access, and an x86-64 CPU with AVX2 (the build sets `-DAVX2=ON`;
the softmodems do not run without it). `BUILD_JOBS` (default 8) sets the parallel jobs of the compilation. The base
stage runs upstream `build_oai -I`, which compiles the dependencies with one job per logical CPU. With 4 jobs on a
6-core desktop CPU the compilation takes about 13 minutes; a first build adds about 8 minutes for the base stage. The
image takes 3.3 GB, the build cache about 2.5 GB more.

The patched tree equals the source of the images of the stored runs, apart from comments in 22 files and two test
files that no image target uses (`openair2/RRC/NR/tests/adapter/test_task_containment.c`,
`openair2/XNAP/tests/xnap_rrc_contract_test.cmake`). An image built with `build.sh` has the same CMake configuration,
compiler, image switches, defined symbols and EBAR strings in each softmodem and module as the image of the runs,
though the binaries differ. With such an image, `WC_Q`, `XNT_TAKEN` and `RE_DED` run by the launcher gave the same
outcome as the stored runs of those plan lines.

CMake options of the build:

| Option | Value | Effect |
|---|---|---|
| `ENABLE_EBAR_PHASE_A0` | ON | compiles the A0 test hooks: the CI telnet command that sends one Path Switch Request, and the retention of the {NH, NCC} of a Path Switch Request Acknowledge as pending data for a later key change (switched on at run time with `OAI_EBAR_PHASE_A0_ENABLE=1`). "A0" in comments and identifiers refers to this code |
| `ENABLE_EBAR_PHASE_B_TARGET_H1` | OFF | target-side key-update state (`nr_ebar_target_h1_state.c`) |
| `OAI_EBAR_XN_ROLLBACK` | OFF | Xn rollback (`nr_ebar_deadline_rollback_gate.h`) |
| `EBAR_MOD_TUPLE_QUOTA` | 16 | F1 UE Context Modification request copies kept per source tuple (source default 4) |

## What the patch adds

The CU-CP part (`openair2/RRC/NR`):

| Files | Role |
|---|---|
| `nr_ebar_deadline.{c,h}` | the account core: reservations of accepted refreshes with due time and deadline, the K permits and the C start credits, ordinary handover bookings, the watchdog, task isolation and the retirement of failed records. No OAI dependency; unit test `tests/test_nr_ebar_deadline.c` (CTest) |
| `nr_ebar_deadline_oai.{c,h}` | the OAI adapter: reads the run-time switches, binds records and bookings to UE objects, decides whether an intra-CU handover takes an accepted refresh over or moves the UE first (below), re-plans reservations of other UEs at a handover request (below), runs the takeover of a refresh by an outgoing Xn handover and keeps the set of cells toward which a key was derived (below), collects a refresh that failed before authorization, requalifies a waiting refresh after an RRC re-establishment, routes release evidence, retires failed contexts, checks at installation that the account version has not moved, and holds the target DU context of a handover (below) |
| `nr_ebar_room.{c,h}` | the re-planning of reservations (below): a function over the account cell that uses only the core's public calls, on copies of the cell, and commits an admitted family with one assignment. It has no OAI dependency and is compiled as part of the adapter (`#include "nr_ebar_room.c"` in `nr_ebar_deadline_oai.c`); unit test `tests/test_nr_ebar_room.c`, run by the host tests |
| `nr_ebar_f1_lifecycle.{c,h}` | F1 registry of live UE contexts per association, association epochs and gNB-DU identity |
| `nr_ebar_r_claims.{c,h}`, `nr_ebar_release_state.h` | quarantined claims of failed tasks and their release certificates C-REL and C-EPOCH (modes in `OAI_EBAR_R_MODE` below); the per-DU-context table of release commands; the table of handover target contexts (64 entries) |
| `nr_ebar_e1_evidence.{c,h}`, `nr_ebar_e1x4_glue.{c,h}` | bookkeeping of E1 bearer-context procedures and of the user-plane evidence of a refresh (rules L1 to L9 below); the glue is included by `rrc_gNB.c` |
| `nr_ebar_sc_exchange.h` | the local tag of an intra-cell F1 UE Context Modification exchange: a receipt that RRC attaches to the request and the CU's F1 task copies into the response; never encoded in an F1AP message |
| `nr_ebar_deadline_rollback_gate.h` | decision for the Xn rollback, compiled out unless `-DOAI_EBAR_XN_ROLLBACK=ON`; with `OAI_EBAR_XN_VERTICAL_NH=1` the Xn Handover Request derives the target key from the fresh NH |
| `rrc_gNB.c`, `rrc_gNB_mobility.{c,h}`, `rrc_gNB_XNAP.{c,h}`, `rrc_gNB_NGAP.c`, `rrc_gNB_du.c`, `rrc_gNB_UE_context.c`, `rrc_gNB_path_switch.{c,h}`, `nr_rrc_defs.h` | integration: the key change carried by an intra-CU F1 handover and the dedicated refresh, the take of the fresh {NH, NCC} of a Path Switch Request Acknowledge, the checks that a UE Context Release Request and a Release Complete name a DU context the UE object holds, the refusal to dispatch a handover for a UE whose release the core has commanded, the calls to the adapter when the UE Context Setup Request of a handover is sent and when a UE Context Setup Response arrives, the Xn handover between the two gNBs in both directions with its Handover Cancel and source cleanup, the copy of the UE capabilities into the UE context at an incoming Xn handover, the steps of the Xn takeover (`nr_HO_XNAP_takeover()`), the release toward the source gNB at an incoming Xn handover, and the order of the reactions to an RRC Reestablishment Request after its shortMAC-I is verified |
| `rrc_gNB_xnap_answer.h` | the test by which an XnAP Handover Request Acknowledge or Handover Preparation Failure acts only on the open Xn source preparation it answers (the preparation's token) |
| `v730_query_fifo.h`, `v732_mobility_fifo.h` | bounded queues of configuration queries and handover requests (the names follow the C identifiers they define) |

The account core holds at most 32 tasks (`EBAR_DL_MAX`) and 8 ordinary bookings (`EBAR_DL_ORD_MAX`). The CU's F1
task keeps at most 256 copies of sent or unsent F1 UE Context Modification requests (`EBAR_MOD_PENDING_MAX` in
`openair2/F1AP/f1ap_ebar_mod_queue.h`), at most `EBAR_MOD_TUPLE_QUOTA` of them per source tuple. A handover request
that waits for the UE's configuration query is kept in a table of 64 entries, at most one per UE
(`v732_mobility_fifo.h`); when the query completes, its identities are checked again and it enters the common
handover admission.

### Handover requests of a UE with an accepted refresh

The CI command `deadline` installs a refresh with a value `local`, a bit mask:

- bit 0: the dedicated refresh runs at the due time;
- bit 1: a qualified handover may take the refresh over;
- bit 2: a handover that does not take it over may move the UE first.

The command accepts 0, 1, 3, 5 and 7 (`common/utils/telnetsrv/telnetsrv_ci_parse.h`); the adapter's installation
check decides which of them the carrier allows (bit 2 needs `samecell-fallback`). The runs use 1 (dedicated refresh
only), 5 (move first, then the refresh in the new cell), 7 (the takeover mode) and, in 100 runs, 3 (`MF3`, `RE_RIDE`
and the `XNT_*` scenarios).

- A request that qualifies takes the refresh over; the handover carries the key change.
- A request that does not take the refresh over moves the UE first, with the current key. The move is admitted as an
  ordinary procedure against every claim of the account, the UE's own reservation included, and is refused if it
  would end after the refresh's planned start. The refresh keeps its reservation and planned start and is
  requalified in the new cell once the move's holding is settled. The UE may then move again.
- With 3, such a request is refused until the dedicated refresh has run. With 5 the UE moves once. After the
  requalification the adapter tries earlier starts in 1 ms steps, from two guards after the requalification up to
  the planned start, for at most half a guard of computation. It installs the first start the account admits
  (`RELOCATION_ADVANCED`); if none, the planned start stays.

### Re-planning of reservations

A reservation claims capacity somewhere inside its task's window, not at one fixed instant. When the only reason to
refuse a handover request is the reservations of other UEs' accepted refreshes that have not started, the CU
re-plans those reservations inside their own windows and admits the request in the same serialized step. The request
can be a takeover of the UE's own refresh, a move of a UE whose refresh is pending, or an ordinary handover.

- The CU takes one minimal set of reservations. In order of planned start, each member moves to the nearest other
  start in steps of 100 ms; a later start may go at most to the latest start minus one holding interval (800 ms).
- A choice is not revisited. A final check covers the whole family.
- If no plan is found, the request is refused and nothing changes.
- A reservation about to start (planned start within one guard) and the requesting UE's own reservation are not
  re-planned. A re-planned task keeps its record, NH, context and deadline.

Re-planning applies to every intra-CU F1 handover request (CI or measurement report), only after the account returns
`DL_CAPACITY`, and only to dedicated reservations (install bit 0) whose UE has no move pending. Accepting a refresh,
starting a dedicated refresh and the outgoing Xn entry re-plan nothing. At the commit the CU checks again, at most one
guard (10 ms) after the refused call. A commit advances the version once more than the request alone would, so an
installation computed before it is refused.

Log lines: `EBAR_ROOM event=REPLANNED` (one per re-planned reservation: operation, `old_due_ns`, `new_due_ns`,
`for_procedure`, requesting UE, version) and `EBAR_ROOM event=COMMIT_REFUSED reason=...`.
`OAI_EBAR_T_NO_MAKE_ROOM=1` turns re-planning off; `-DEBAR_ROOM_TEST_SEAM` adds the host-test seam.

### Takeover by an outgoing Xn handover

With `OAI_EBAR_XN_TAKEOVER=1`, an Xn handover of a UE whose accepted refresh waits takes the refresh over
(`nr_HO_XNAP_takeover()` in `rrc_gNB_XNAP.c`, `nr_ebar_dl_xn_execute()` in the adapter). The steps that can fail
without consequence come first: the pair test below and building the Handover Request. Then, in one serialized step,
the CU exchanges the refresh's reservation for the handover's claim, authorizes the task, takes the NH, derives the
target key vertically toward the target cell (TS 33.501 6.9.2.3.2) and sends the request (`XN_HO_RIDE`). The commit
point is the dispatch of the handover command to the UE (`XN_COMMAND_DISPATCHED`).

- Before the commit point, every ending re-arms the task (`XN_REARMED`): a Handover Preparation Failure, a failed
  send, an acknowledge whose command cannot be dispatched, a re-establishment of the UE at the source, or the expiry
  of the preparation at authorization + L - J - 5 ms (775 ms; Handover Cancel toward the target,
  `XN_PREPARATION_EXPIRED`). The NH is restored. The task keeps its planned start if that is more than one guard
  ahead; otherwise it is installed again from the present instant, at the latest until its last authorization
  instant. The key derived for the ended preparation never reaches the UE.
- After the commit point nothing is retried. The refresh is confirmed when the target's XnAP UE Context Release has
  arrived and the earlier key generation has been released at the local CU-UP. The permit returns on the source DU's
  Release Complete (`XN_SETTLED`). If the target's release does not come within L of the authorization, the task
  fails and the context is retired.
- With the accepted NH the CU keeps the set of (PCI, SSB frequency) pairs toward which it has derived a key, and
  refuses a derivation toward a pair in the set, whatever the executor (`nr_ebar_dl_derivation_allowed()`,
  `DERIVATION_PAIR_REFUSED`).
- An XnAP Handover Request Acknowledge or Handover Preparation Failure acts only on the open Xn source preparation it
  answers (`rrc_gNB_xnap_answer.h`).

With `OAI_EBAR_XN_TAKEOVER` unset, the Xn gate authorizes a refresh for an Xn handover only if
`OAI_EBAR_XN_VERTICAL_NH=1`; the Handover Request then derives from the fresh NH as it is built, and a refused
preparation fails the task. With both unset, the request is refused for the refresh (`XN_HO_NOT_VERTICAL`) and the
refresh runs at its planned start.

At an incoming Xn handover the CU sends the XnAP UE Context Release to the source gNB once the Path Switch Request
Acknowledge is handled (`arrival-source-release`). If the message cannot be queued, it retries at every tick.

### A refresh that fails before authorization

With `OAI_EBAR_ARMED_FAILURE_FREE=1`: such a task has dispatched no key-changing command, and the CU keeps its record of the pairs
towards which a key was derived (until the material is replaced or the UE context ends). Its failure is reported once and its
record is collected (`UNAUTHORIZED_FAILURE_COLLECTED`). The reservation is released, the NH stays unused, the UE's
handovers are admitted, and the same material can be offered again with its deadlines (a kind-0 `deadline` command,
then the install) until its last authorization instant. From the first offer of a material until it is replaced or
the UE context ends, only an authorization of the account takes the NH (`nr_ebar_dl_nh_allowed()`). A failure after
authorization is final: one record, and the UE context is retired.

### RRC re-establishment

After an accepted re-establishment of a UE whose refresh is installed and has not started, the CU qualifies the
refresh again for the UE's new DU context, with the same record, NH, reservation, planned start and deadline
(`REESTABLISH_REQUALIFY_PENDING`, `REESTABLISH_REQUALIFIED`). The re-establishment itself derives horizontally. The
CU acts on a re-establishment request only after verifying its shortMAC-I.

At a same-cell access the DU re-establishes the RLC entities that the CellGroupConfig of the synchronization marks
with reestablishRLC (`nr_mac_samecell_activate()` in `gNB_scheduler_primitives.c`), so DU and UE treat each entity
alike. The normal same-cell path marks every bearer; after an RRC re-establishment SRB1 is not in the stored
configuration, and its entity is kept at both ends.

### The DU's release matching

The DU applies a UE Context Release Command only to the context held under its gNB-DU UE F1AP ID whose stored gNB-CU
UE F1AP ID is the command's (`ebar_du_release_match.h`, `mac_rrc_dl_handler.c`). A command for a context it no longer
holds gets a Release Complete that repeats both identifiers, and nothing is removed
(`EBAR_R5_DU event=REL_CU_ID_MISMATCH_ECHO` when the identifiers differ). Unit test
`openair2/LAYER2/NR_MAC_gNB/tests/test_ebar_du_release_match.c`.

### Release commands and target contexts

- An outstanding UE Context Release Command does not expire unless `OAI_EBAR_RS_AGEING=1`.
- The permit of a booking and the holding of a claim return on the Release Complete of every DU context of the
  procedure: the source context and, for a handover that the UE did not complete, the target context.
- The target context counts from its UE Context Setup Request (`target_setup_pending`). An answer that arrives after
  the procedure gave up the handover is released at once. A setup never answered is held until the DU's next F1
  Setup and the acknowledgement of the full F1 Reset (`L3`/`L3S`, `OAI_EBAR_R_RETIRE=1`).
- The target table has 64 entries; with 64 unreleased entries further handovers are refused (`target_table_full`).
  Log tag `EBAR_PT`.

### Other parts

- `openair2/F1AP`: serialization of F1 UE Context Modification requests per source tuple (`f1ap_ebar_mod_queue.h`,
  CMake option `EBAR_MOD_TUPLE_QUOTA`), a local exchange tag copied into the response, release commands that carry
  the registry cookie, and a test switch that holds back the UE Context Setup Response of a handover target
  (`OAI_EBAR_T_HO_SETUP_RESP_HOLD_MS`, below).
- `openair2/LAYER2/NR_MAC_gNB` (DU): intra-cell synchronization on an F1 request whose SpCell is the serving cell,
  UE Context Release Complete only after the MAC context is removed, UE Context Modification Failure, the matching
  of a release command by both identifiers, log lines of each release step.
- `openair2/LAYER2/nr_pdcp`, `openair2/E1AP` (CU-UP): `ebar_e1x.h` with the E1 fault switches; in
  `cucp_cuup_handler.c` a DRB whose requested PDCP re-establishment was not done is reported in the
  failed-to-modify list, not as modified (`nr_pdcp_reestablishment()` returns whether the bearer exists); key tags
  of the PDCP entities.
- `openair2/XNAP`, `openair2/COMMON/xnap_messages_*.h`, `openair3/NGAP`, `openair3/SCTP`: the Xn task with the
  direction of each UE's procedure (both gNBs send and receive Handover Requests), Handover Cancel, Path Switch
  correlation, multi-stream SCTP listener.
- `openair2/RRC/NR_UE`, `openair3/NAS`, `openair3/SECU` (UE): NH-chain synchronization to a received NCC that
  differs from the local one (TS 33.501 6.9.2.3.4 and Annex A.10), also across the wrap from 7 to 0; the UE test
  switches `OAI_EBAR_UE_IGNORE_HO` and `OAI_EBAR_UE_IGNORE_HO_NTH`; an experimental fresh-key trigger check that is
  off unless `OAI_EBAR_TRIG_FRESH=1`.
- Corrections taken from later upstream tags: the verification of the shortMAC-I of an RRC Reestablishment Request
  at the CU, and its computation at the UE with the same function (`rrc_gNB.c`, `rrc_UE.c`,
  `openair3/SECU/key_nas_deriver.{c,h}`; in upstream from 2026.w46); the E1 security keys copied and compared by
  length instead of as strings (`openair2/E1AP/lib/e1ap_bearer_context_management.c` and its test; from 2026.w44);
  and two UE MAC corrections after a re-establishment, a HARQ-ACK on the common PUCCH resource sent alone instead of
  multiplexed with dedicated SR or CSI, and the PUCCH resource of a HARQ-ACK taken at DCI reception (five files of
  `openair2/LAYER2/NR_MAC_UE`; from 2026.w39).
- `common/utils/telnetsrv`: CI telnet commands that post triggers and deadline commands to the RRC task; the text of
  the `deadline` command is parsed in `telnetsrv_ci_parse.h`, with the test `tests/telnetsrv_ci_parse_test.c`. The
  rekey commands take a mode, named mode 0, 1 and 2 in comments: 0 horizontal (NCC unchanged), 1 vertical from a
  locally derived test NH, 2 vertical from the fresh NH of a Path Switch Request Acknowledge.
- `radio/rfsimulator`: a client may connect to a comma-separated list of servers, so two UEs can share a cell.
- Tests under `openair2/F1AP/tests`, `openair2/RRC/NR/tests`, `openair2/RRC/NR_UE/tests`, `openair2/XNAP/tests`,
  `openair2/LAYER2/NR_MAC_gNB/tests`, `openair3/NGAP/tests`. The CTest targets are registered in the CMake files; the host suites
  (`openair2/RRC/NR/tests/adapter`, `cleanup_host`, `owned_cleanup`, `lifecycle*`) have their own `run.sh`. The host
  tests of this package build the adapter suite with `experiments/host_tests/harness/run_adapter_suite.sh`, which also
  links the release table and the E1 glue that the tree's `run.sh` leaves out; the other runners are in
  `experiments/host_tests/` as well.

## Identifiers in code and logs

Identifiers, switches and log strings keep the names that the stored logs contain. Some differ from the terms used
in the descriptions of this package:

| Name in code and logs | Term in the descriptions |
|---|---|
| ledger, cell (`ebar_dl_cell`) | the account |
| obligation, record (`ebar_dl_record`) | an accepted refresh (task) |
| ride, ride check (`ride_possible()`, `ride_allowed`, `OAI_EBAR_T_NO_RIDE_*`, `TEST_RIDE_NOT_ELIGIBLE`) | takeover by a consuming handover; takeover check |
| envelope | the holding interval of a procedure (800 ms for a handover booking) |
| ordinary booking (`ord_*`, `ebar_dl_ordinary_*`) | the booking of an intra-CU handover, which takes a permit |
| samecell, standalone | the dedicated refresh (an intra-cell handover) |
| relocation (`RELOCATION_*`) | the move of a UE before its refresh |

Prefixes:

| Prefix | Meaning |
|---|---|
| `mc`, `EBAR-MC`, `EBAR_MC_*` | the patches, worktrees, containers, switches and log lines of the second stack |
| `V720`, `V728`, `V730`, `V732`, `V76` | trace and test switches, log tokens, the mount point of a test file and two queue headers of the first-stack patch (`OAI_EBAR_V728_MEASURE`, `OAI_EBAR_V76_TRACE`, `OAI_EBAR_V76_RELEASE_GATE`, `/opt/ebar-v720`, `v730_query_fifo.h`, `v732_mobility_fifo.h`) |
| `V8` | the test switch that withholds a key confirmation and the disposal policy (`OAI_EBAR_V8_DROP_CONFIRM`, `OAI_EBAR_V8_DISPOSAL`, log tag `EBAR_V8`) |
| `PHASE_A0`, `PHASE_B` | the Path Switch test hooks (`ENABLE_EBAR_PHASE_A0`, `OAI_EBAR_PHASE_A0_*`); a target-side key-update state that the runs do not compile (`ENABLE_EBAR_PHASE_B_TARGET_H1`) |
| `H1` | the key-change functions of the CU-CP and their CI telnet output (`nr_rrc_ebar_h1_*`, `EBAR-H1`) |
| `R5`, `R6`, `RF` | log lines of the release steps at CU, DU and CU-UP (`EBAR_R5_CU`, `EBAR_R5_DU`, `EBAR_R5_CUUP`); compose variables through which the driver sets the switches of a run (`R6_*`, `RF_*`, listed in `testbed/oai/README.md`) |
| `ABL`, `PT`, `E1X`, `E1X4` | log tags: the return of the permit at the time-out by the build that does so (`EBAR_ABL`); the target DU contexts of handovers (`EBAR_PT`); the CU-UP's E1 fault switches and user-plane lines (`OAI_EBAR_E1X_*`, `EBAR_E1X`); the CU-CP's E1 bookkeeping (`EBAR_E1X4`) |
| `ROOM`, `MK`, `MF` | the re-planning of reservations: its module `nr_ebar_room.{c,h}`, log lines `EBAR_ROOM`, test switch `OAI_EBAR_T_NO_MAKE_ROOM`, the simulation switch `EBAR_MK` and fields `mk_*`, the scenarios `MK1` and `MK0`; the UE's move before its refresh in the simulations (`EBAR_MF`, `mf_*`) and the scenarios `MF7` and `MF3` |
| `PARTB`, `b1`, `b2` | the Xn takeover and the collection of a refresh that fails before authorization: the host-test hooks and test arms (`EBAR_PARTB_HOST_HOOKS`, `EBAR_PARTB_TEST_ARMS`, `ebar_partb_arm_*`) and the adapter's two switch flags (`g_b1` for `OAI_EBAR_XN_TAKEOVER`, `g_b2` for `OAI_EBAR_ARMED_FAILURE_FREE`) |
| `XNT`, `ARMFAIL`, `DUREL`, `RE` | scenarios of the plan: the Xn takeover (`XNT_*`), a refresh that fails before authorization and is offered again (`ARMFAIL_REOFFER`), the DU's answer to a release command for a context it no longer holds (`DUREL`), re-establishment (`RE_DED`, `RE_RIDE`, `RE_NEAR`); the suffixes `_C0`, `_C1` and `_CTRL` mark their controls (switch table below) |

### E1 rules L1 to L9

The E1 module names its rules L1 to L9 in comments and log lines:

| Rule | Content |
|---|---|
| L1 | an answer and the confirmation count only for the same UE object and context nonce |
| L2 | one E1 procedure at a time per UE; a key-change request behind another procedure is deferred |
| L3 | a request unanswered after T_e1 ends the connection: the bearer context is released, the UE retired, and nothing but a release is sent afterwards |
| L4 | the confirmation needs the same operation and generation; an answer counts only for the request it answers |
| L5 | a UE's procedures are bound to one E1 association and its epoch; losing the association fails them |
| L6 | the user-plane item of a refresh is destroyed when the refresh completes or fails |
| L7 | an answer after the failure changes nothing |
| L8 | the CU UE number is not given to another UE before the release is answered |
| L9 | the answer must list every DRB whose re-establishment was requested as modified and none as failed |

`OAI_EBAR_R_MODE` uses the unrelated values L2, L3 and L3S (below).

## Run-time switches

Each switch is off when unset; boolean switches read `1` as on. Values are those of the test-bed compose file
and driver of the main series of runs (`testbed/oai/`).

Set in the image environment (`Dockerfile`, and every evaluated image):

| Switch | Meaning | Value |
|---|---|---|
| `OAI_EBAR_E1_SINGLE` | an intra-CU F1 handover sends one E1 Bearer Context Modification Request with keys, tunnel and PDCP re-establishment (two requests when off) | 1 |
| `OAI_EBAR_R_RELEASE_STATE` | per-DU-context release table: a context with an outstanding command is not commanded again; a Release Complete counts only for the command it answers | 1 |
| `OAI_EBAR_R_T7_FIX` | an execution that never left the CU ends on the core's never-dispatched path (needs `OAI_EBAR_R_RETIRE=1`) | 1 |
| `OAI_EBAR_R_SC_INSTANCE` | the retirement also covers the DU context of a same-cell exchange (needs the retirement and the release table) | 1 |
| `OAI_EBAR_R_RS_AGE_FLOOR` | with `OAI_EBAR_RS_AGEING=1`, an outstanding release command expires no earlier than 2 s after it was sent (needs the release table) | 1 |

Target CU-CP:

| Switch | Meaning | Value |
|---|---|---|
| `OAI_EBAR_DEADLINE_ENABLE` | turns the EBAR account on | 1 |
| `OAI_EBAR_DEADLINE_CAP_K` | permits K | 1; 2 in the scenarios with two permits |
| `OAI_EBAR_DEADLINE_CAP_C` | start credits C | 2 |
| `OAI_EBAR_DEADLINE_BG` | constant background occupancy (< K) | 0 |
| `OAI_EBAR_DEADLINE_CARRIER` | carrier of a dedicated refresh: `f1` (unset), `standalone`, `samecell`, `samecell-fallback` | `samecell-fallback` |
| `OAI_EBAR_DL_ISOLATE_TASK_FAILURE` | a failed committed task is quarantined instead of stopping the cell | 1 |
| `OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN` | an ordinary booking that passes its end without release evidence keeps an unbounded claim instead of stopping the cell; when off, the account hard-stops at that end, and a Release Complete that arrives at or after it also hard-stops the account (`ebar_dl_watchdog`, `ord_release_book` in `nr_ebar_deadline.c`) | 1 |
| `OAI_EBAR_DL_RESUME_AFTER_RELEASE` | a capacity stop is reopened on attributed release evidence | 1 |
| `OAI_EBAR_R_RETIRE` | retirement of a failed context: release requested from the core, record reclaimed on release certificates | 1 |
| `OAI_EBAR_R_RETIRE_ORDINARY` | the same for a timed-out ordinary booking | 1 |
| `OAI_EBAR_R_RETIRE_ORDINARY_RETURN` | the release command of such a booking carries its cookie, so the DU's Release Complete returns the permit | 1; 0 in HELD and HELD2 |
| `OAI_EBAR_R_TRET_MS` | T_ret, bound after which the retirement asks the core again | 2000 |
| `OAI_EBAR_R_MODE` | cross-association settlement: `L2` none, `L3` matching F1 Reset acknowledgement per claim instance, `L3S` the same for every claim of the DU | `L3` |
| `OAI_EBAR_R_SUPPRESS_RELEASE` | test switch: the retirement does not ask the core | 0 |
| `OAI_EBAR_RS_AGEING` | outstanding release commands expire after T_ret (at least 2 s with the age floor) and may then be sent again or replaced (read at start-up) | unset |
| `OAI_EBAR_T_HO_SETUP_RESP_HOLD_MS`, `OAI_EBAR_T_HO_SETUP_RESP_HOLD_N` | test switch: the CU's F1 task holds the first N (default 1, at most 8) UE Context Setup Responses that carry a C-RNTI for this many ms before it passes them to RRC; log lines `EBAR_PT event=TEST_SETUP_RESP_HELD` and `TEST_SETUP_RESP_DELIVERED` | unset; 1000 and 1 in the SETUPLATE runs |
| `OAI_EBAR_T_NO_RIDE_UE`, `OAI_EBAR_T_NO_RIDE_N` | test switch: the next N (default 1) handover requests of the CU UE with this number that could take its refresh over cannot take it over; log line `EBAR_DL event=TEST_RIDE_NOT_ELIGIBLE` | unset; 2 (UE2), with N unset or 99, in the 20 runs in which UE2's requests cannot take the refresh over |
| `OAI_EBAR_T_NO_MAKE_ROOM` | test switch: no re-planning of reservations (read at start-up); log line `EBAR_ROOM event=POLICY enabled=0` | unset; 1 in the 10 runs of scenario MK0 (MK1 is the same scenario with re-planning) |
| `OAI_EBAR_XN_TAKEOVER` | an outgoing Xn handover takes a waiting refresh over (above); boot line `EBAR_DL event=XN_TAKEOVER_POLICY` | 1 (both CU-CPs); 0 in the scenarios whose names end in `_C0` or `_C1` |
| `OAI_EBAR_XN_VERTICAL_NH` | without the takeover, the Xn Handover Request derives the target key from the fresh NH, and the Xn gate authorizes a refresh only then; no effect with the takeover | 1; 0 in the scenarios whose names end in `_C0` |
| `OAI_EBAR_ARMED_FAILURE_FREE` | a refresh that fails before authorization is collected (above); boot line `EBAR_DL event=ARMED_FAILURE_POLICY` | 1 (both CU-CPs); 0 in `ARMFAIL_REOFFER_CTRL` |
| `OAI_EBAR_XN_PREP_HOLD_MS` | the holding of an Xn preparation before it expires (default L - J - 5 ms = 775 ms) | unset |
| `OAI_EBAR_T_HOLD_DISPATCH_UE`, `OAI_EBAR_T_HOLD_DISPATCH_N` | test switch: the first N (default 1) tasks of the CU UE with this number are not ready at their dedicated dispatch, so they fail before authorization; log line `EBAR_DL event=TEST_DISPATCH_HELD` | unset; 2 (UE2) in `ARMFAIL_REOFFER` and `ARMFAIL_REOFFER_CTRL` |
| `OAI_EBAR_E1X_REQUIRE_UP` | E1 completion rule (module above); needs `OAI_EBAR_R_RETIRE=1`, otherwise the CU-CP stops at start-up | 1 |
| `OAI_EBAR_E1X_T_E1_MS` | T_e1 of the E1 module (default 500 ms) | unset; 1200 or 2000 in the runs that set it |
| `OAI_EBAR_V8_DROP_CONFIRM` | test switch: withhold the key confirmation of the CU UE with this number | 0; 2 in DROPCONF_WC and DROPCONF_FB |
| `OAI_EBAR_V8_DISPOSAL` | disposal policy, logged as `EBAR_V8 DISPOSAL_POLICY scope=network_side_cuup` | 1 |
| `OAI_EBAR_V76_RELEASE_GATE` | test gate in the CU's F1 task: `off`; `late` holds the first tracked UE Context Release Complete of an ordinary booking and delivers it after a delay; `missing` holds it and never delivers it | `off`; `late` in the `NONCOMPLETE2_DELAY` runs |
| `OAI_EBAR_V76_RELEASE_AT_FILE` | with `late`: file with the absolute delivery time; empty or unset: 0.9 s after capture | a path (not read while the gate is `off`); empty in the `NONCOMPLETE2_DELAY` runs |
| `OAI_EBAR_PHASE_A0_ENABLE`, `_MULTIUE`, `_CAMPAIGN`, `_RUN_ID` | Path Switch test hooks (CMake `ENABLE_EBAR_PHASE_A0`) | 1, 1, 0, per run |

Target CU-UP (the fault switches act only on the E1 request that carries the key change of UE `OAI_EBAR_E1X_UE`,
the `OAI_EBAR_E1X_NTH`-th such request):

| Switch | Meaning | Value |
|---|---|---|
| `OAI_EBAR_E1X_MODE` | unset: none; `T1` refusal; `T2A` late application and answer; `T2B` application at once, late answer; `T3` request lost; `T4` answer lost; `T5` requested DRB not updated, reported failed to modify; `T6` requested DRB not updated, in no list; `T7` the DRB's PDCP entity removed before the request is applied | unset, or the scenario's mode |
| `OAI_EBAR_E1X_UE`, `OAI_EBAR_E1X_NTH` | selected UE and request | 2, 1 |
| `OAI_EBAR_E1X_DELAY_MS` | delay of T2A and T2B | 1500 |
| `OAI_EBAR_E1X_UE_PDU_LOG` | one log line per PDU of the selected UE's bearer, at most 4000 per second and PDCP entity | 1 on UE2's container |

The other gNB (source CU-CP): `OAI_EBAR_T_XN_REFUSE_HO_N` and `OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS` are a test switch
by which this gNB answers its next N incoming Handover Requests with a Handover Preparation Failure after the given
delay (default 0); 1 in the scenarios on the fixture `xnrefuse` (`XNT_REFUSED_EARLY`, `XNT_REFUSED_EARLY_C1`,
`XNT_REFUSED_LATE`, `XNT_SAME_CELL`), with a delay of 400 ms in `XNT_REFUSED_LATE` and 0 otherwise.

All OAI containers: `OAI_EBAR_SAMECELL_SYNC=1` (intra-cell procedure; the CU serializes UE Context Modification
requests per association, CU UE id and DU UE id), `OAI_EBAR_QUERY_PENDING=16`, `OAI_EBAR_QUERY_BIND_AT_DISPATCH=1`,
`OAI_EBAR_SC_RESPONSE_GATE=off`, and the trace switches `OAI_EBAR_V728_MEASURE=1`, `OAI_EBAR_F1_COST_TRACE=1`,
`OAI_EBAR_V76_TRACE=1`. UE1: `OAI_EBAR_UE_IGNORE_HO` (1 in NONCOMPLETE, HELD and HELD2: the UE ignores the
first handover command; 0 otherwise). UE2: `OAI_EBAR_UE_IGNORE_HO_NTH=2` in `XNT_NO_ARRIVAL` (the UE ignores its
second handover command).

## Controls

Each control patch goes on top of `ebar.patch` and changes one point. The plans and tables name each build by its
image symbol (`EVAL` for the evaluated build). The runs on the controls are in `experiments/stack_variants/` (`NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT`, `BOOKINGS_BY_F1_ID`,
`SOURCE_COMPLETE_ONLY`), `experiments/stack_directed/` (`CUUP_ORIGINAL_ANSWER`), `experiments/stack/`
(`DEADLINE_15S`) and `experiments/stack_reest/` (`NO_REQUALIFY`).

| Patch | Symbol | Change | Runs on this build (scenario: runs) |
|---|---|---|---|
| `no-requalification.patch` | `NO_REQUALIFY` | removes the requalification of a waiting refresh after an RRC re-establishment (`reestablish_pending`, `reestablish_refresh()`, `nr_ebar_dl_reestablished()` and its call in `rrc_gNB.c`, and its tests in the two carriers and the Xn executor; `nr_ebar_deadline_oai.{c,h}`, `rrc_gNB.c`) | RE_DED, RE_RIDE, RE_NEAR: 10 each |
| `source-complete-only.patch` | `SOURCE_COMPLETE_ONLY` | removes the target-context part of the adapter and of `rrc_gNB.c` (five RRC files): the permit of a booking and the holding of a claim return on the attributed Release Complete of the source DU context alone, and the target context of a handover that the UE did not complete is released by the core-triggered release. Outstanding release commands still do not expire, and the F1AP test switch is kept | GAP: 10, NONCOMPLETE: 10 |
| `deadline-15s.patch` | `DEADLINE_15S` | the deadline of an accepted refresh is 15 s instead of 3.1 s (`DL_PROFILE_ENDPOINT_MS` in `nr_ebar_deadline_oai.c`); the expiry of an Xn preparation depends on L and J only and stays at 775 ms | LW_ED, LW_MR, LW_WC, LW_WD: 4 each |
| `bookings-by-f1-id.patch` | `BOOKINGS_BY_F1_ID` | ordinary bookings are keyed on the gNB-CU UE F1AP identifier (`rrc_ue_id`) instead of the UE object, and a record or booking is taken to belong to whichever UE object holds that number (`nr_ebar_deadline_oai.c`); the Xn executor and the claim snapshot use the same identity | NONCOMPLETE2_DELAY: 10, NONCOMPLETE: 2 |
| `no-request-check.patch` | `NO_REQUEST_CHECK` | removes the check of a DU's UE Context Release Request in `rrc_gNB.c`: the request is handled as upstream, also when it names a DU UE id that the UE object does not hold | HELD: 10, NONCOMPLETE: 2 |
| `permit-at-timeout.patch` | `PERMIT_AT_TIMEOUT` | an ordinary booking that reaches its end without release evidence returns its permit at that time and keeps no claim (`nr_ebar_deadline.c`, `nr_ebar_deadline_oai.c`; log line `EBAR_ABL event=ORD_TIMEOUT_PERMIT_RETURNED`) | HELD: 10, NONCOMPLETE: 2 |
| `cuup-original-answer.patch` | `CUUP_ORIGINAL_ANSWER` | the CU-UP answers a bearer modification as upstream: every requested DRB is listed as modified, whatever its re-establishment did; `nr_pdcp_reestablishment()` returns nothing. `T7` is kept; `T5` and `T6` have no effect | E1F_T7: 1, E1F_WC_T7: 1 |

The controls of the Xn takeover and of the collection of failures are switches of the evaluated build, not patches.
Scenarios whose names end in `_C0` run with `OAI_EBAR_XN_TAKEOVER=0` and `OAI_EBAR_XN_VERTICAL_NH=0`, those
ending in `_C1` with `OAI_EBAR_XN_TAKEOVER=0` and `OAI_EBAR_XN_VERTICAL_NH=1`, and `ARMFAIL_REOFFER_CTRL` with
`OAI_EBAR_ARMED_FAILURE_FREE=0`. The host group `reestablishment` (`experiments/host_tests`) runs its scenarios on
the evaluated build and on `no-requalification.patch`.
