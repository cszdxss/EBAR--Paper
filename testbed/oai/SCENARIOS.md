# Scenarios of the first-stack runs

The scenarios of `driver/e2e_driver.py` as the 706 lines of `plans/plan.tsv` run them: what is done, when a run
counts as set up, and the designed outcome. Each plan line names a scenario, a label and the options of its run. The
analysis scripts of the experiment directories compare every run with these outcomes.

## A run

The driver brings the whole test bed up, lets UE2 arrive at the target gNB by an Xn handover, runs one scenario on
the key refresh that the target CU-CP accepts for UE2, observes, and stores the logs. UE2 is the refreshed UE; UE1 is
the other UE, attached at the target gNB.

Times are in ms from o, the instant the target CU-CP records for sending UE2's Path Switch Request. Every log line
carries the host's monotonic clock, shared by all containers. d is the deadline on the CU's reservation line. Three
constants of the build:

- B_svc = 500 ms: the latest authorization of any executor is d − B_svc;
- J = 20 ms: the takeover window of an accepted plan ends at the due time + J;
- L = 800 ms: the holding interval.

The latest start of a refresh is d − B_svc − J = o + 2580 ms.

The target gNB is the CU of the test bed (gNB 0xb00; cell 1 at the target DU, cells B and C at the two other target
DUs). The other gNB is the source gNB of UE2's arrival: `ebarxn-source-cucp`, gNB 0xe00, cell 0, PCI 0, SSB ARFCN
641280. Its DU keeps its radio client on UE2 for the whole run, and the target CU has the source gNB's PCI 0 as a
neighbour, so UE2 can be handed back over Xn.

### Install mode

The driver installs the accepted refresh with a mode (`local` in the driver's scenario table), the sum of

- 1: the CU runs a dedicated refresh at the due time;
- 2: a handover request of the UE may take the refresh over;
- 4: a handover request that cannot take it over moves the UE first.

ED and WD use 1, MR uses 5. Unless it says otherwise, every scenario in which a handover may take the refresh over
uses the takeover mode, 7. What 7 and 3 do with UE2's requests is in `src/oai/README.md` (Handover requests of a UE
with an accepted refresh). A request that neither takes the refresh over nor can move first is refused
(`ORDINARY_REFUSED` of UE2). With 3, the mode without the move, such a request is refused while the refresh is
reserved (`ORDINARY_HO_REFUSED_SOURCE_LOCK`).

### Re-planning of reservations

When a handover request is refused only because of other UEs' reservations that have not started, the CU re-plans
those reservations and admits the request. The rule is in `nr_ebar_room.c` and described in `src/oai/README.md`
(Re-planning of reservations). It is on by default; the test switch `OAI_EBAR_T_NO_MAKE_ROOM=1` turns it off. Log
lines of the CU-CP:

- `EBAR_ROOM event=REPLANNED`, one per re-planned reservation, with `old_due_ns`, `new_due_ns`, `for_procedure`
  (`takeover`, `move_first` or `ordinary`), `for_ue`, `set_size`;
- `EBAR_ROOM event=COMMIT_REFUSED` when a plan is found but its final check fails (the request is then refused with
  code 5);
- `EBAR_ROOM event=POLICY enabled=0` at start when the switch is set.

A request for which no plan exists is answered as without the rule (`ORDINARY_DEFERRED` or `ORDINARY_REFUSED`, code
5). The analysis keeps three refusals apart: for capacity (code 5 without a `COMMIT_REFUSED` line of the same UE
within 5 ms before it), at the commit instant (code 5 after such a line), and for a stale plan version (install code
4). In these fixtures only UE2 has a refresh, so the rule can act only on a request of UE1; the scenarios `MK1` and
`MK0` (below) are built for it.

### IPsec

Every control-plane interface (F1-C, E1, Xn, N2) runs inside IPsec in every run:

- ESP in transport mode, AES-GCM with a 128-bit key and a 32-bit salt, a 128-bit ICV, an anti-replay window of 64;
- selector SCTP between the two addresses of each of the nine pairs, policies in both directions at level `required`.

`scripts/ipsec_guard.py` generates the keys for each run, pair and direction and installs them through helper
containers in the namespaces of the endpoints. A RAN process starts only when its own security associations and those
of the peers it connects to are installed. Keys are held in memory only and are not stored. A capture in the
namespace of each CU-CP counts SCTP packets outside ESP.

`runs/<run id>/ipsec.json` records per pair and direction the SPI, the ESP packets sent and received, the replay
window, the replay and integrity errors, the capture's counts, and the guard's result in the field `verdict`:

- PROTECTED: every pair has both ends up, ESP packets in both directions, the requested replay window, no plain SCTP
  packet and no capture drop;
- LEAK: a plain SCTP packet was seen at a CU-CP;
- UNVERIFIED: otherwise.

### Fixed parameters

Fixed in every run unless a scenario says otherwise:

| Parameter | Value |
|---|---|
| Due time (planned start) of the refresh | o + 1700 ms (ED: at once; `MK1`, `MK0`, `ARMFAIL_*`: o + 900 ms) |
| Deadline d (set by the CU-CP) | o + 3100 ms; o + 15000 ms on the build with the 15 s deadline |
| End of the observation | o + 5000 ms (o + 65000 ms with `--obs-ms 65000`, o + 8000 ms with `--obs-ms 8000`, o + 17000 ms in `LW_*`) |
| Permits K, start credits C_start | K = 1, or 2 where the scenario says so; C_start = 2 |
| Account options | task isolation, resume after release, retirement of a failed context, retirement and tracked release of ordinary bookings (not in `HELD`, `HELD2`), T_ret 2000 ms; the five settlement options of the build (`OAI_EBAR_E1_SINGLE`, `OAI_EBAR_R_RELEASE_STATE`, `OAI_EBAR_R_RS_AGE_FLOOR`, `OAI_EBAR_R_SC_INSTANCE`, `OAI_EBAR_R_T7_FIX`) on |
| E1 completion rule | on (`OAI_EBAR_E1X_REQUIRE_UP=1` at the target CU-CP): a key is confirmed only after the CU-UP's answer to the key-changing E1 request is attributed to the refresh. Response timer T_e1 500 ms unless `--e1-t-ms`. `scripts/local.env` sets `EBAR_E1_GATE=1` for every run; the driver's option `--e1-gate` does the same for one run |
| Xn takeover, vertical derivation, collection | on: `OAI_EBAR_XN_TAKEOVER=1` and `OAI_EBAR_ARMED_FAILURE_FREE=1` at both CU-CPs, `OAI_EBAR_XN_VERTICAL_NH=1` at the target CU-CP (section "Test switches") |
| Movement | where a scenario has one, UE2's handover request for cell C at o + 850 ms, repeated every 100 ms: in the four-mode scenarios until o + 4350 ms whatever the CU answers, in the others until the CU has taken it up, at most until o + 4350 ms |
| Echo probe | from the UPF to UE2 every 200 ms unless `--probe-interval-ms` |
| Admission probe | in the scenarios that have one, one more handover request after the observation |
| UE image | both UEs run the RAN image of the evaluated build, whatever the RAN image of the plan line; the compose variable `${XN_UE_IMAGE}` holds it (`scripts/local.env`) |

In every run with UE2's Xn arrival the target CU-CP sends the XnAP UE Context Release toward the source gNB when the
arrival is complete (`XNAP_EVENT` `ue-context-release`, tx); the analysis records its instant (within 150 ms of o).

## Set-up instant and result

The driver writes `set_up: true` into `result.json` at the instant the scenario's tested phase begins; `set_up_at`
names the instant. Checks before it are preconditions; everything after it is the run's result.

| Family | Set-up instant (all preconditions before it hold) |
|---|---|
| every family with UE2's Xn arrival, unless named below | the arrival: the fresh NH at the target CU-CP (`ACKED_PENDING_XN`) inside 50 ms of o and the CU's `PREPARED`, after the family's own precondition: UE1's pinned handover booked and timed out or released as designed (`COMPLETING`, `NONCOMPLETE*`, `HELD*`, `SETUPLATE`), the CU-UP fault switch read back as requested (`E1F_*`), the test switch naming UE2 (`DROPCONF_*`, `MF*`, `ARMFAIL_*`), the deadline of the image (`LW_*`) |
| `MK1`, `MK0` | UE1's first request sent within 20 ms of o + 350 ms, with UE2's reservation ARMED at o + 900 ms |
| `FAILSETTLE`, `RESET` | the target DU paused (`docker pause` returned 0), every RAN process running before it |
| `GAP` | UE2's first request sent within 50 ms of UE1's time-out, after UE2's key is confirmed and UE1 is booked, ignores the command and times out |
| `RESUBMIT` | UE2's first offer, with UE1's booking in flight |
| `RE_DED`, `RE_RIDE`, `RE_NEAR` | `ciUE force_rlf` sent within 20 ms of its instant, with UE2's refresh ARMED |
| `DUREL` | `ci force_ue_release` sent to UE1's DU within 20 ms of booking + 300 ms, with UE1 booked |
| `XNT_*` | `trigger_xn_ho 0,<UE2>` sent within 20 ms of its instant (o + 850 ms; `XNT_REFUSED_LATE`: o + 1600 ms), with UE2's refresh ARMED and the switches of the scenario read back from the running containers |

`SETUPLATE` has three further preconditions that can be read only at the end of the run: the held Setup Response is
that of UE1's handover, it is delivered after UE1's time-out, and o is after that time-out. Two preconditions hold
for every family:

- after the bring-up every DU logs a new `Frame.Slot` line within 15 s (the emulated radio advances);
- at the set-up instant, each target DU the scenario needs logged `Frame.Slot` within 4 s before it (all three DUs;
  in `FAILSETTLE` and `RESET` only DU2 and DU3, since the target DU is paused there). Read from the logs at the end,
  `set_up_at.radio_last_frame_slot_ms_before`.

The driver writes `result.json` at the set-up instant and completes it at the end. A driver ended by `run_one.sh`'s
time-out, or by SIGTERM (which it turns into a normal end), thus leaves its record (`driver_ended_by_timeout`).
After the set-up, a process that ends, a refusal, an expiry, an error of the driver (`error`, `error_after_set_up`)
or an outcome other than the designed one is a result of the run.

At the end of the observation the state of the ten RAN containers (both CU-CPs, both CU-UPs, the four DUs, both UEs)
is read first and recorded as a result (`ran_processes_at_end`). `RESET` restarts UE1, the radio client of the three
target DUs; the two DUs it does not restart (`ebarxn-target-du2`, `ebarxn-target-du3`) end with "Lost socket" at that
instant and count as running when their log ends with that line. In `FAILSETTLE` and `RESET` the state of every
container is also read just before the fault, when all must run (`ran_processes_before_fault`, a precondition).
`run_one.sh` gives a run the status `OK` when it is set up and its IPsec result is PROTECTED.

## Builds

A plan line names the RAN image of its run with `--ran-image SYMBOL` (none: `EVAL`); `scripts/local.env` maps each
symbol to an image built from `src/oai`. Each symbol other than `EVAL` is the evaluated build with one check changed
or one rule switched off.

| Symbol | Build | What it changes |
|---|---|---|
| `EVAL` | the evaluated build | – |
| `NO_REQUALIFY` | the build without the requalification after a re-establishment | after an accepted RRC re-establishment the waiting refresh is not qualified again for the UE's new DU context |
| `SOURCE_COMPLETE_ONLY` | the build that returns the permit on the source's Complete alone | the permit of an ordinary booking (and a claim's holding) returns on the attributed Release Complete of the source DU context alone; the target DU context of a handover that the UE did not complete is released by the core-triggered release; an outstanding Release Command does not expire in this build either |
| `DEADLINE_15S` | the build with a deadline of 15 s | the deadline constant is 15000 ms instead of 3100 ms; B_svc, J, L, slot and guard are unchanged |
| `BOOKINGS_BY_F1_ID` | the build that keys bookings on the F1 identifier | bookings and claims are keyed on the gNB-CU UE F1AP identifier (the CU UE number) instead of the UE context object |
| `NO_REQUEST_CHECK` | the build without the request check | the CU handles a DU's UE Context Release Request in the original way: it does not check that the request's DU UE identifier is one that the named UE context holds on the sending association |
| `PERMIT_AT_TIMEOUT` | the build that returns the permit at the time-out | an ordinary booking's permit returns to the account when the booking times out, without release evidence from the DU |
| `CUUP_ORIGINAL_ANSWER` | the build with the CU-UP's original answer | the CU-UP builds the Bearer Context Modification Response as the OpenAirInterface CU-UP does: every requested DRB in the modified list, no failed-to-modify list |

How the evaluated build returns the permit of a handover is in `src/oai/README.md` (Release commands and target
contexts). At the booking's time-out the CU commands the release of the target context without an RRC container. A
setup answer that arrives after the procedure has given up the handover is passed to no UE object, and the CU
commands the release of that context at once.

## Fixtures

`fixture/make_fixture.py` writes `fixture/RFX`, the fixture of every run, and the fixtures below, each of which
differs from `RFX` in the lines named. `run_one.sh --fixture NAME` selects one; without `--fixture` a run uses `RFX`.

| `--fixture` | Directory | What it switches |
|---|---|---|
| – | `RFX` | the fixture of every run (`XNT_TAKEN`, `XNT_TAKEN_C0` and every scenario without `--fixture`) |
| `late` | `RFX_LATE` | target CU-CP: `OAI_EBAR_V76_RELEASE_GATE` `late` and an empty `OAI_EBAR_V76_RELEASE_AT_FILE`: the CU-CP holds the first tracked UE Context Release Complete back for about 0.9 s before it handles it |
| `setuphold` | `RFX_SETUPHOLD` | target CU-CP: `OAI_EBAR_T_HO_SETUP_RESP_HOLD_MS` `1000` and `OAI_EBAR_T_HO_SETUP_RESP_HOLD_N` `1`: the CU's F1 task passes the first UE Context Setup Response of a handover target to RRC 1000 ms after it arrived |
| `noride` | `RFX_NORIDE` | target CU-CP: `OAI_EBAR_T_NO_RIDE_UE` `2`: the first handover request of CU UE 2 (UE2) that could take its accepted refresh over is treated as one that cannot (`TEST_RIDE_NOT_ELIGIBLE` in the CU-CP log) |
| `noride99` | `RFX_NORIDE99` | the same and `OAI_EBAR_T_NO_RIDE_N` `99`: every such request of UE2 is treated so |
| `nomkroom` | `RFX_NOMKROOM` | target CU-CP: `OAI_EBAR_T_NO_MAKE_ROOM` `1`: the CU-CP does not re-plan reservations to admit a request |
| `reestue` | `RFX_REEST_UE` | UE2's nrUE also loads its CI telnet module (`ciUE` on 127.0.0.1:9090), through which the driver sends `ciUE force_rlf` |
| `duci` | `RFX_DUCI` | the three target DUs load their CI telnet module (`ci` on 127.0.0.1:9090), through which the driver sends `ci force_ue_release` |
| `xnrefuse` | `RFX_XNREFUSE` | source CU-CP: `OAI_EBAR_T_XN_REFUSE_HO_N` `1` and `OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS` `${PB_REFUSE_DELAY_MS:-0}`: the source gNB answers its first incoming Xn Handover Request with a Handover Preparation Failure after that delay |
| `xnnoarrival` | `RFX_XNNOARRIVAL` | UE2: `OAI_EBAR_UE_IGNORE_HO_NTH` `2`: UE2 ignores its second handover command |
| `holdxn` | `RFX_HOLDXN` | target CU-CP: `OAI_EBAR_T_HOLD_DISPATCH_UE` `2`: the dedicated activation of CU UE 2's refresh is held (section "Test switches") |

In every fixture the eight control-plane SCTP endpoints wait for their IPsec security associations before their
entrypoint runs, both UE services run `${XN_UE_IMAGE}` (the evaluated build), the RAN nodes run the image of the plan line, both CU-CPs carry
`OAI_EBAR_XN_TAKEOVER "${PB_XN_TAKEOVER:-1}"` and `OAI_EBAR_ARMED_FAILURE_FREE "${PB_ARMED_FREE:-1}"`, and the target
CU-CP carries `OAI_EBAR_XN_VERTICAL_NH "${PB_XN_VERTICAL:-1}"`. `make_fixture.py` also writes `RFX_DRB2`,
`RFX_HOLDDISPATCH` and `RFX_HOLDXNUE`, which no plan line uses.

## Test switches and CI commands

Before the bring-up the driver sets four compose variables: `PB_XN_TAKEOVER`, `PB_XN_VERTICAL` and `PB_ARMED_FREE`
(default 1) and `PB_REFUSE_DELAY_MS` (default 0). A scenario changes only those it names; the fixtures pass them to
the containers as below. After the bring-up the driver reads them back from the running target CU-CP and, in the
`xnrefuse` scenarios, from the source CU-CP. A value other than the scenario's ends the run before its set-up
instant. `result.json` records the values (`part_b_switches`, `target_cucp_env`, `source_cucp_env`).

| Switch or command | Where | Effect |
|---|---|---|
| `OAI_EBAR_XN_TAKEOVER` (`PB_XN_TAKEOVER`) | both CU-CPs | 1: an outgoing Xn handover of a UE with a waiting refresh takes the refresh over, with the commit point at the dispatch of the handover command (`src/oai/README.md`, Takeover by an outgoing Xn handover) |
| `OAI_EBAR_XN_VERTICAL_NH` (`PB_XN_VERTICAL`) | target CU-CP | 1: the refresh's NH is the Xn-origin fresh NH, and the CU's outgoing Handover Request derives the target key from it (`fill_xnap_request` in `rrc_gNB_XNAP.c`); the CU does not authorize the task for an Xn handover that does not derive from the NH |
| `OAI_EBAR_ARMED_FAILURE_FREE` (`PB_ARMED_FREE`) | both CU-CPs | 1: a refresh that fails before authorization is collected (`UNAUTHORIZED_FAILURE_COLLECTED`): its NH stays unused, the UE's handovers are admitted, and the refresh can be offered again with the same material and deadline. 0: the failed record is kept and refuses the UE's later requests (`ORDINARY_REFUSED reason=material_locked`) |
| `OAI_EBAR_T_HOLD_DISPATCH_UE` | target CU-CP (`holdxn`) | `2`: the first refresh of CU UE 2 is not ready at its dedicated dispatch (`TEST_DISPATCH_HELD`), so the ARMED task fails at its planned start + J (`OBLIGATION_FAILED condition_at_report=armed_past_due_jitter`) without a re-establishment |
| `OAI_EBAR_T_XN_REFUSE_HO_N`, `OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS` (`PB_REFUSE_DELAY_MS`) | source CU-CP (`xnrefuse`) | `1`: the first incoming Xn Handover Request is answered with a Handover Preparation Failure, after the delay in ms |
| `OAI_EBAR_UE_IGNORE_HO_NTH` | UE2 (`xnnoarrival`) | `2`: the UE ignores its second reconfigurationWithSync (its first is the arrival at the target gNB); default 1 |
| `ci force_ue_release <RNTI>` | DU CI line (`duci`) | the DU removes the UE's RLC and MAC context on its own (the UL-failure timer set to its end) and sends no release request to the CU |
| `ciUE force_rlf` | UE2's CI line (`reestue`) | the UE declares a radio link failure and starts an RRC re-establishment in its current cell |
| `trigger_xn_ho 0,<UE>` | target CU-CP's CI line | an outgoing Xn handover of the UE toward the source gNB (PCI 0) |

## The plan

The plan's lines run in this order. A round of a group runs each of its scenarios once, in an order that rotates from
round to round.

| Lines | Scenarios | Labels | Options | Lines per scenario |
|---|---|---|---|---|
| 1-546 | the four modes, contention, failure, directed user-plane runs, changed builds, `RESUBMIT`, `SETUPLATE`, `MF*`, `MK*` | as in the plan | as in the sections below | table "Lines per scenario" |
| 547-606 | `RE_DED`, `RE_RIDE`, `RE_NEAR` on `EVAL` and on `NO_REQUALIFY` | `z01`-`z10` | `--fixture reestue` | 10 per scenario and build |
| 607-616 | `DUREL` | `d01`-`d10` | `--fixture duci` | 10 |
| 617-686 | `XNT_TAKEN`, `XNT_REFUSED_EARLY`, `XNT_REFUSED_LATE`, `XNT_NO_ARRIVAL`, `XNT_SAME_CELL`, `XNT_TAKEN_C0`, `XNT_REFUSED_EARLY_C1` | `x01`-`x10` | fixtures as below | 10 |
| 687-706 | `ARMFAIL_REOFFER`, `ARMFAIL_REOFFER_CTRL`, alternating | `y01`-`y10` | `--fixture holdxn` | 10 |

## The four modes

| Scenario | What is done | Expected outcome |
|---|---|---|
| `ED_Q`, `WD_Q`, `MR_Q`, `WC_Q` | the four modes with K = 2; UE1 requests a handover to cell B at o + 800 ms and is sent a configuration query every 50 or 25 ms (`--query-interval-ms`, phase `--query-phase-ms`: 0 or 25 ms at 50 ms, 0 or 12 ms at 25 ms); the state of the refresh is queried at o + 750, 1680, 3200 and 5000 ms. ED: dedicated refresh at once, then the handover; WD: dedicated refresh at the due time, then the handover; MR: handover first with the old key, refresh at the destination; WC: the handover carries the refresh | key confirmed; ED, WD: dedicated, UE2's synchronizations refresh then handover; MR: dedicated at the destination after `RELOCATION_ADMITTED`, `RELOCATION_SOURCE_RETIRED`, `RELOCATION_REQUALIFIED`, synchronizations handover then refresh; WC: carried by the handover, one synchronization; both UEs reach their target cells; three procedures in ED, WD, MR, two in WC |
| `ED`, `WD`, `MR`, `WC` | the four modes with K = 1, UE1 static and no query | as above, and the admission probe is booked |
| `LW_ED`, `LW_WD`, `LW_MR`, `LW_WC` | on `DEADLINE_15S`: the four modes with K = 2, d = o + 15 s, due o + 14.0 s (ED at once), UE2's handover request for cell C from o + 11.3 s every 100 ms until o + 16.25 s whatever the CU answers; UE1's requests (o + 0.8 to 4.35 s) and the queries (every 50 ms, o + 0.1 to 4.4 s) as in the four modes; state queries at o + 0.75, 13.98, 15.1 and 17.0 s; observation until o + 17 s, echo probe for 21 s. Three instants are kept apart: d = o + 15 s, d − B_svc = o + 14.5 s, due + J = o + 14.02 s. Set up only when the CU's deadline is o + 15 s | ED, WD dedicated with synchronizations refresh then handover; MR dedicated at the destination, handover then refresh; WC carried by the handover, one synchronization; key confirmed by d, after the attributed E1 answer |

A round of `*_Q` is the four modes run once with one query interval and phase. The plan also runs rounds with a pause
of 45 s before each run (`--pause-before-s 45`) and rounds with an echo probe every 20 ms (`--probe-interval-ms 20`).

## Contention, the handover that the UE does not complete, failure

| Scenario | What is done | Expected outcome |
|---|---|---|
| `FALLBACK` | a handover may carry the refresh but none comes; the CU executes it at the due time | key confirmed, dedicated, one synchronization; holding settled; admission probe booked |
| `R1REFUSE` | UE1 starts a handover at o + 780 ms; UE2's request at o + 850 ms meets UE1's holding and is not repeated | the takeover is refused (`BUSY`); key confirmed by the dedicated refresh; admission probe booked |
| `R1RETRY` | as `R1REFUSE`, UE2's request repeated every 100 ms | refused at first, then carried by the handover; admission probe booked |
| `R1K2` | as `R1REFUSE` with two permits | the takeover is admitted while UE1's handover holds the other permit; carried by the handover; admission probe booked |
| `RESERVED` | UE2 sends no request; UE1 asks for a handover at o + 1200 ms, inside the interval UE2's reservation needs, and repeats it every 100 ms until it is booked | UE1's request is not admitted at least once; the refresh is authorized within 20 ms of the due time and confirmed; UE1 is booked not before the settlement of the refresh's holding; admission probe booked |
| `RESERVED2` | as `RESERVED` with two permits | UE1 is booked at once, before the due time; dedicated refresh at the due time; admission probe booked |
| `COMPLETING` | UE1 is given a handover before UE2 arrives and completes it; then as `WC` | carried by the handover; UE1's booking released on its Release Complete; admission probe booked |
| `NONCOMPLETE` | as `COMPLETING`, UE1 ignores the handover (UE test switch) and its booking times out | carried by the handover; UE1's booking timed out and released; admission probe booked |
| `HELD` | as `NONCOMPLETE` without the tracked release of ordinary bookings: the Release Command for UE1's source DU context is not transmitted, UE1's permit stays held (K = 1) | UE2's reservation refused for capacity; no synchronization of UE2 |
| `HELD2` | `HELD` with two permits | reservation accepted, carried by the handover, key confirmed; UE1's booking timed out and never released |
| `DROPCONF_WC`, `DROPCONF_FB` | the CU-CP withholds the key confirmation (CU test switch) of a refresh carried by the handover or executed at the due time | no confirmation; one RRC reconfiguration by the named executor; one failure of the record within 50 ms after d |
| `FAILSETTLE` | no request; UE2's DU is paused 40 ms after the due time until after the retirement | no confirmation; failure recorded; the holding is settled by the UE Context Release Complete of the context; UE2 removed (`ue2_removed` in `result.json`: the target CU-CP logs `removed UE CU UE ID <n>/` for UE2's CU UE number, read from just before the driver triggers UE2's Xn handover); admission probe booked |
| `RESET` | no request; UE2's DU is killed after the retirement and started again | no confirmation; failure recorded; the holding is settled by the DU's acknowledgement of the full F1 Reset that the CU sends after the F1 Setup |
| `RESUBMIT` | K = 1. When UE2's refresh is prepared, UE1 is sent an ordinary handover request to cell B (UE1 completes it); after the CU has booked it, UE2's refresh is offered with due o + 200 ms (dedicated). After a refusal for capacity (code 5) or for the guard zone (code 7) the driver offers the later due times o + 300, 400, … ms up to o + 2580 ms in this order; if none fits, it waits for UE1's release and offers once more at the next 100 ms point at least 50 ms ahead. A refusal with code 6 whose reason is `ue_not_ready`, `ordinary_still_held`, `samecell_still_active` or `activation_backend_busy` also leads to the offer after the release; after any other refusal the refresh is not offered again | the first offer is refused with code 5; a later offer is accepted; no offer follows a refusal with code 8 or 10; executed by the dedicated procedure; key confirmed by d after the attributed E1 answer; no failure of the record |
| `SETUPLATE` | the timings of `NONCOMPLETE` on `RFX_SETUPHOLD`: the held answer is that of UE1's handover, so the CU sends UE1 no handover command and UE1's booking times out 800 ms after it is made | UE1's permit is not returned before the held answer is delivered; the answer is taken as late and passed to no UE object; the permit returns after the target context's removal and after the matched Completes of both contexts; UE2's reservation accepted and its key confirmed by d. An offer of UE2's refresh made while UE1's permit is still held is refused for capacity |

## A request that cannot take the refresh over

| Scenario | What is done | Expected outcome |
|---|---|---|
| `MF7` | `WC_Q` (K = 2, the takeover mode) on `RFX_NORIDE`: UE2's first request, at o + 850 ms, cannot take the refresh over. Set up only when the switch read back from the target CU-CP names UE2's CU UE number | one `TEST_RIDE_NOT_ELIGIBLE`; the request moves UE2 first (`RELOCATION_ADMITTED`), the source context is released (`RELOCATION_SOURCE_RETIRED`) and the refresh is requalified in cell C (`RELOCATION_REQUALIFIED`), no `RELOCATION_ADVANCED`; the dedicated refresh at the planned start (`FALLBACK_AUTHORIZED`) in cell C, UE2's synchronizations handover then refresh; key confirmed by d after the attributed E1 answer; permits returned |
| `MF3` | the same with mode 3 (no move) on `RFX_NORIDE99`: every request of UE2 cannot take the refresh over. Set up only as `MF7` | every request of UE2 before the planned start refused (`ORDINARY_HO_REFUSED_SOURCE_LOCK`); the dedicated refresh at the planned start, then the handover, UE2's synchronizations refresh then handover; no `RELOCATION_ADMITTED`; key confirmed by d after the attributed E1 answer; permits returned |

## A reservation re-planned to admit another UE's handover

K = 1, C_start = 2, d = o + 3100 ms, J = 20 ms, L = 800 ms: a reservation occupies [s, s + J + L) and an ordinary
booking at t occupies [t, t + 800). The latest start is d − B_svc − J = o + 2580 ms, so a re-planned start may lie at
most at max(o + 2580 − 800, current start) = o + 1780 ms. With the default planned start o + 1700 ms no such plan exists
for any booking that overlaps the reservation, so these two scenarios plan the refresh early.

| Scenario | What is done | Expected outcome |
|---|---|---|
| `MK1` | UE2's refresh is installed with its planned start at o + 900 ms (`local=7`; UE2 sends no handover request, so the dedicated procedure executes it). UE1 asks for an ordinary handover to cell B at o + 350 ms and, while it is not booked, every 100 ms. UE1's booking [350, 1150) overlaps UE2's reservation [900, 1720) and with one permit would be refused for capacity. Set up only when UE2's reservation is ARMED with its planned start at o + 900 ms, UE1's first request leaves at o + 350 to 370 ms and the switch is not set at the target CU-CP | UE1 booked at its first request; one `EBAR_ROOM event=REPLANNED` of UE2's operation, old start o + 900 ms, new start o + 1200 ms (the first candidate of 900 + 100, − 100, + 200, … ms that does not overlap the booking), `for_procedure=ordinary`, `for_ue` UE1, `set_size=1`, at the booking's instant; `FALLBACK_AUTHORIZED` at o + 1200 to 1250 ms and not before; key confirmed by d after the attributed E1 answer; no `OBLIGATION_FAILED`; permits returned |
| `MK0` | the same on `RFX_NOMKROOM`. Set up only as `MK1`, with the switch read back as `1` | `EBAR_ROOM event=POLICY enabled=0`; no `REPLANNED`; UE1's first request refused with code 5; UE1 refused (code 5 while the reservation is ARMED, code 8 while the refresh runs) until the refresh's holding has settled, then booked; `FALLBACK_AUTHORIZED` at o + 900 to 950 ms; key confirmed by d after the attributed E1 answer; no `OBLIGATION_FAILED`; permits returned |

The plan runs `MK1` and `MK0` alternately with the labels `k01`–`k10`. `result.json` of these runs holds `mk`: the
scenario's arm, the switch read back from the target CU-CP, the planned start, and when UE1's first request left.

## Runs on the changed builds

| Scenario | Builds | What is done | Expected outcome |
|---|---|---|---|
| `HELD` | `NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT` | as above (observed 65 s or 5 s) | `NO_REQUEST_CHECK`: reservation refused for capacity; UE2 receives an RRC Release exactly when it holds UE1's former CU UE number. `PERMIT_AT_TIMEOUT`: reservation accepted, key confirmed, permit returned at the time-out while UE1's source DU context is still present |
| `NONCOMPLETE` | `NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT`, `BOOKINGS_BY_F1_ID` | as above | reservation accepted and key confirmed |
| `NONCOMPLETE2_DELAY` | `EVAL`, `BOOKINGS_BY_F1_ID` | `NONCOMPLETE` with two permits on `RFX_LATE`, so that the first tracked Release Complete is handled about 0.9 s late, after UE2 may have taken UE1's former CU UE number | `EVAL`: reservation accepted and key confirmed. `BOOKINGS_BY_F1_ID`: refused (code 6) when UE2 holds UE1's former number, accepted otherwise. Both: the delayed Complete settles UE1's booking (`release_complete_late`, more than 800 ms after the time-out) |
| `NONCOMPLETE` | `SOURCE_COMPLETE_ONLY` | as above | UE1's permit returns before the target DU removes the context of UE1's handover |
| `GAP` | `SOURCE_COMPLETE_ONLY`, `EVAL` | K = 1; UE2's refresh at once (as ED); 300 ms after its key confirmation UE1 is sent a handover request to cell B, which it ignores (UE test switch); when the CU logs the booking's time-out, UE2 is sent a handover request to cell C at once and every 20 ms until it is booked, for at most 3 s | `SOURCE_COMPLETE_ONLY`: UE2's handover is booked before the target DU removes the context of UE1's handover. `EVAL`: UE1's permit returns after both DU contexts are removed and both Completes matched, and UE2's handover is booked after the target context's removal |

## Directed runs of the user-plane answer

`E1F_<T>` executes the refresh as `FALLBACK` (dedicated, at the due time), `E1F_WC_<T>` as `WC` (carried by UE2's
handover). The CU-UP fault acts on the E1 request that carries UE2's key change only. Delay of T2A and T2B 1500 ms
unless `--e1-delay-ms`; timer T_e1 500 ms unless `--e1-t-ms`.

| Fault | Delay (ms) | T_e1 (ms) | Expected outcome |
|---|---|---|---|
| T0 none | – | 500 | confirmed on the E1 answer (`UP_EVIDENCED`, then `UP_COMPLETED`, not later than `KEY_CONFIRMED`); no `UP_FAILED`; admission probe booked |
| T1 the CU-UP refuses | – | 500 | `UP_FAILED failure_answer`; E1 release with cause `e1x4_connection_end` before d; no confirmation; the record fails once within 50 ms after d |
| T2A late application and answer, T2B application at once and late answer | 1500 or 800 | 500 | `UP_FAILED timeout` T_e1 to T_e1 + 50 ms after the request; then as T1 (the late answer changes nothing) |
| T2A, T2B | 800 | 1200 | the verified Complete waits for the answer (`CP_WAITING_UP`), then the refresh is confirmed; no `UP_FAILED` |
| T3 request lost, T4 answer lost | – | 500 or 1200 | `UP_FAILED timeout` T_e1 to T_e1 + 50 ms after the request; then as T1 |
| T3, T2A | – / 1500 | 2000 (ends after d) | no timeout; the record fails within 50 ms after d; no confirmation |
| T5 the requested DRB is not re-established and is reported in the failed-to-modify list | – | 500 | on `EVAL`: `UP_FAILED drb_failed` at the answer; no confirmation; the record fails after d |
| T6 the requested DRB is not re-established and is reported in no list | – | 500 | on `EVAL`: `UP_FAILED drb_not_modified` at the answer; then as T5 |
| T7 the DRB's PDCP entity is removed before the request is applied; the CU-UP reports the DRB failed to modify | – | 500 | on `EVAL`: as T5. On `CUUP_ORIGINAL_ANSWER` the Response lists the DRB as modified and the key is confirmed |

## A re-establishment while the refresh waits

K = 1, C_start = 2, planned start o + 1700 ms, d = o + 3100 ms, observation to o + 5 s; fixture `RFX_REEST_UE`. At the
scenario's instant the driver sends `ciUE force_rlf` to UE2's nrUE: the UE declares a radio link failure and asks to
re-establish in its current cell (the target DU's cell 1). Each scenario runs on `EVAL` and on `NO_REQUALIFY`. In `RE_DED`
and `RE_RIDE` the CU is expected to accept the re-establishment with UE2's context kept on both builds.

| Scenario | What is done | Expected on `EVAL` | Expected on `NO_REQUALIFY` |
|---|---|---|---|
| `RE_DED` | `local=1`; forced link failure at o + 400 ms; UE2's F1 handover request to cell B at o + 2300 ms | `REESTABLISH_REQUALIFIED` by d with the same material, deadline and planned start; the dedicated refresh at the planned start (`FALLBACK_AUTHORIZED`) confirms the key by d; the request booked | at the planned start `QUALIFICATION_LOST`, then one `OBLIGATION_FAILED`; no `REESTABLISH_REQUALIFIED`; no key; the answer to the later request recorded |
| `RE_RIDE` | `local=3`; forced link failure at o + 400 ms; UE2's F1 handover request to cell C at o + 1200 ms | the refresh requalified; the handover takes the refresh over (`OPPORTUNITY_AUTHORIZED`, `ORDINARY_HO_RIDE`) and confirms the key by d | the request cannot take the refresh over and is refused while the refresh is reserved (`ORDINARY_HO_REFUSED_SOURCE_LOCK`); `QUALIFICATION_LOST`, one `OBLIGATION_FAILED`; no `REESTABLISH_REQUALIFIED`; no key |
| `RE_NEAR` | as `RE_DED` with the link failure forced at o + 1550 ms (`--rlf-ms` sets the instant), so that the re-establishment request falls close to the planned start, before or after it | recorded, not designed: on which side of the planned start the request falls, the requalification, the dedicated refresh, the later request | the same |

In every `RE_*` run one derivation of UE2 from the arrival's NH is expected wherever a key is confirmed.
`result.json` holds `reest`: the instants of the forced failure, of the re-establishment request, of the CU's
RRCReestablishment and of the UE's Complete, whether the CU fell back to RRC setup, and the request's distance to the
planned start.

## The DU removes a context on its own

| Scenario | What is done | Expected outcome |
|---|---|---|
| `DUREL` | fixture `RFX_DUCI`; as `NONCOMPLETE`: UE1 is booked for an ordinary handover to cell B and ignores the command; 300 ms after UE1's booking (`--du-drop-ms`) the driver sends `ci force_ue_release <RNTI>` to UE1's DU (the target DU, cell 1): the DU removes UE1's RLC and MAC context and tells the CU nothing. At the booking's time-out the CU retires UE1 and sends its UE Context Release Command. UE2's refresh is taken over by its handover, as in `NONCOMPLETE` | the CU's Release Command reaches the DU after the DU's own removal; the DU answers the command for a context it does not hold (`REL_UNKNOWN_UE_ECHO`, a UE Context Release Complete) and removes nothing at it; UE1's claim settles (`HOLDING_SETTLED`); UE2's key confirmed by d, one derivation of UE2 from the arrival's NH |

`result.json` holds `du_drop`: UE1's RNTI and CU UE number, the instant of the command, the DU's events for UE1, the
CU's events for UE1 (times in ms after UE1's booking), and UE1's re-establishment requests after the command.

## An outgoing Xn handover takes the refresh over

UE2, arrived by Xn with a waiting refresh (`local=3`: dedicated, or a handover may carry it; no F1 request, no move
first), is handed back to the source gNB by `trigger_xn_ho 0,<UE2>` on the target CU-CP's CI line at o + 850 ms
(`XNT_REFUSED_LATE`: o + 1600 ms). After the observation UE1 asks for an ordinary handover to cell B (the admission
probe; with K = 1 it shows whether the permit has returned). Each run expects at most one derivation of UE2 from the
arrival's NH: exactly one wherever a key is confirmed, and one in `XNT_NO_ARRIVAL`. The target of the derivation in
the takeover is the source gNB's pair (PCI 0, SSB ARFCN 641280); the dedicated refresh in cell 1 derives toward
(PCI 1, 621312).

The two controls switch parts of the takeover off: `XNT_TAKEN_C0` sets `PB_XN_TAKEOVER=0` and `PB_XN_VERTICAL=0`
(takeover and vertical derivation at an Xn handover off); `XNT_REFUSED_EARLY_C1` sets `PB_XN_TAKEOVER=0` (takeover
off, vertical derivation on).

| Scenario | Fixture | What is done | Expected outcome |
|---|---|---|---|
| `XNT_TAKEN` | `RFX` | the hand-back before the planned start | the source gNB accepts the handover; `OPPORTUNITY_AUTHORIZED`, `XN_HO_RIDE`, `DERIVATION_PAIR_STORED` and the Handover Request in one handler at the target CU-CP; the Acknowledge; `XN_COMMAND_DISPATCHED` (the commit point); UE2 derives vertically toward PCI 0 (`KEYDERIV branch=vertical pci=0`); `KEY_CONFIRMED` after the source gNB's XnAP UE Context Release and the release of UE2's bearer context at the target CU-UP (`TAKEOVER_EVIDENCED`), then `XN_SETTLED` at the Release Complete of UE2's DU at the target gNB (cell 1), on which the permit returns; the admission probe booked; no `FALLBACK_AUTHORIZED`, no `OBLIGATION_FAILED`, no `XN_REARMED` |
| `XNT_REFUSED_EARLY` | `RFX_XNREFUSE`, delay 0 | the source gNB refuses the Handover Request at once | the Preparation Failure arrives before the commit point and before the planned start; `XN_REARMED start=kept`: the record ARMED again, the NH restored, the planned start o + 1700 ms kept; the dedicated refresh authorized at the planned start within J and the key confirmed by d; no `XN_COMMAND_DISPATCHED`, no `OBLIGATION_FAILED` |
| `XNT_REFUSED_LATE` | `RFX_XNREFUSE`, `PB_REFUSE_DELAY_MS=400` | the trigger at o + 1600 ms; the refusal leaves 400 ms after the request and arrives after the planned start + J and not after the latest start of a refresh (o + 2580 ms); the authorized preparation keeps the dedicated activation from starting at o + 1700 ms | `XN_REARMED start=reinstalled`, with a new start later than the planned start + J; the dedicated refresh authorized after the refusal and by the latest start; key confirmed by d; no `XN_REARM_REFUSED`, no `XN_COMMAND_DISPATCHED`, no `OBLIGATION_FAILED` |
| `XNT_NO_ARRIVAL` | `RFX_XNNOARRIVAL`, `--obs-ms 8000` | UE2 ignores the command (its second handover command) | `XN_COMMAND_DISPATCHED`; one authorization of the task only; one `OBLIGATION_FAILED` after the commit point; the task retired (`EBAR_R event=RETIRE_REQUESTED`); no `FALLBACK_AUTHORIZED`, no `XN_REARMED`, no key. The observation to o + 8 s covers the retirement (holding interval plus T_ret 2 s) and UE2's later state |
| `XNT_SAME_CELL` | `RFX_XNREFUSE`, delay 0 | as `XNT_REFUSED_EARLY`, then at o + 1100 ms a second `trigger_xn_ho 0,<UE2>` toward the same cell | `XN_REARMED`; the second derivation toward (PCI 0, 641280) refused at the target CU-CP before anything is sent (`DERIVATION_PAIR_REFUSED executor=xn`, no second Handover Request); the dedicated refresh at o + 1700 ms confirms the key by d; no `XN_COMMAND_DISPATCHED`, no `OBLIGATION_FAILED` |
| `XNT_TAKEN_C0` | `RFX` | as `XNT_TAKEN` with takeover and vertical derivation off | `XN_HO_NOT_VERTICAL`: the CU does not authorize the task for the Xn handover and sends no Handover Request; no `XN_HO_RIDE`, no `XN_COMMAND_DISPATCHED`; the dedicated refresh (`FALLBACK_AUTHORIZED`) confirms the key |
| `XNT_REFUSED_EARLY_C1` | `RFX_XNREFUSE`, delay 0 | as `XNT_REFUSED_EARLY` with the takeover off | the refused preparation fails the task with its authorization: one `OBLIGATION_FAILED`, no key; none of `DERIVATION_PAIR_STORED`, `XN_COMMAND_DISPATCHED`, `XN_SETTLED`, `XN_REARMED`. Recorded: whether the NH is taken and restored, a dedicated refresh after the failure, the answer to UE1's later handover |

`result.json` of these runs holds `xn_out` (the scheduled and sent instants of the triggers) and `part_b`: every
`EBAR_DL` line of UE2 after o, the `XNAP_EVENT` lines of both CU-CPs with their direction, the source gNB's test-switch
lines, its Path Switch lines, UE2's `KEYDERIV` lines (`branch`, `pci`, `arfcn_ssb`), UE2's ignored commands and its
re-establishment requests at the target CU-CP.

## A refresh that fails before authorization

`local=1`, planned start o + 900 ms (it leaves time for a handover and a second offer before o + 2580 ms), fixture
`RFX_HOLDXN`, no Xn trigger. The set-up instant is the arrival, with `OAI_EBAR_T_HOLD_DISPATCH_UE` read back naming
UE2. At o + 900 ms the hold makes UE2 not ready at the dedicated dispatch, and the task fails at o + 920 ms
(`armed_past_due_jitter`). At o + 1000 ms UE2 sends an F1 handover request to cell B. After the failure and the answer
to that request, the driver prepares a new offer (`deadline 0`, which creates a new operation) and offers the refresh
again at the first 100 ms grid point at least 50 ms ahead, not later than o + 2580 ms (the driver's option
`--reoffer-after-failure` adds this second offer to any scenario). The control `ARMFAIL_REOFFER_CTRL` sets `PB_ARMED_FREE=0`
(`OAI_EBAR_ARMED_FAILURE_FREE=0`).

| Scenario | Expected outcome |
|---|---|
| `ARMFAIL_REOFFER` | `TEST_DISPATCH_HELD`; `OBLIGATION_FAILED condition_at_report=armed_past_due_jitter`; then `UNAUTHORIZED_FAILURE_COLLECTED`; UE2's request admitted as for a UE without a task (`ORDINARY_BOOKED`, then released); the second offer accepted (ARMED), the dedicated refresh confirms its key by d; no `SOURCE_RELEASE_DEFERRED` |
| `ARMFAIL_REOFFER_CTRL` | `TEST_DISPATCH_HELD`; `OBLIGATION_FAILED`; the record kept (no `UNAUTHORIZED_FAILURE_COLLECTED`) and still present at the second offer; UE2's request refused by it (`ORDINARY_REFUSED reason=material_locked`, no `ORDINARY_BOOKED`); the second offer refused by the account (`INSTALL_REJECTED` or `ADMISSION_REFUSED`); no key, no derivation of UE2 from the arrival's NH |

`result.json` of these runs holds `reoffer`: the failure line and its condition, whether an authorization preceded it,
the answer to UE2's request, the operation offered, and each offer with its answer.

## Scenarios of the driver that no plan line runs

The driver also defines `DRB2_WD_Q`, `DRB2_WC_Q`, `DRB2_E1F_T5`, `DRB2_E1F_WC_T5`, `XNT_REFUSED_AT_START`,
`XNT_TAKEN_C1`, `XNT_REFUSED_EARLY_C0`, `XNT_REFUSED_LATE_C0`, `XNT_REFUSED_LATE_C1`, `XNT_REFUSED_AT_START_C0`,
`XNT_REFUSED_AT_START_C1`, `XNT_NO_ARRIVAL_C0`, `XNT_NO_ARRIVAL_C1`, `XNT_SAME_CELL_C0`, `XNT_SAME_CELL_C1`,
`ARMFAIL_NO_OFFER`, `ARMFAIL_NO_OFFER_CTRL`, `ARMFAIL_UE_GONE` and `ARMFAIL_UE_GONE_CTRL`; no line of the plan runs
them.

## Lines per scenario

| Scenario | Lines | Scenario | Lines | Scenario | Lines |
|---|---|---|---|---|---|
| `ED_Q` | 36 | `ED` | 6 | `E1F_T0` | 5 |
| `WD_Q` | 36 | `WD` | 6 | `E1F_WC_T0` | 2 |
| `WC_Q` | 36 | `WC` | 6 | `E1F_T1` | 5 |
| `MR_Q` | 36 | `MR` | 6 | `E1F_WC_T1` | 5 |
| `FALLBACK` | 10 | `LW_ED` | 4 | `E1F_T2A` | 11 |
| `RESERVED` | 10 | `LW_WD` | 4 | `E1F_WC_T2A` | 2 |
| `RESERVED2` | 10 | `LW_WC` | 4 | `E1F_T2B` | 6 |
| `R1REFUSE` | 10 | `LW_MR` | 4 | `E1F_WC_T2B` | 2 |
| `R1K2` | 10 | `RESUBMIT` | 10 | `E1F_T3` | 10 |
| `R1RETRY` | 10 | `NONCOMPLETE2_DELAY` | 23 | `E1F_WC_T3` | 5 |
| `COMPLETING` | 10 | `GAP` | 20 | `E1F_T4` | 4 |
| `NONCOMPLETE` | 26 | `SETUPLATE` | 10 | `E1F_WC_T4` | 2 |
| `HELD` | 40 | `MF7` | 10 | `E1F_T5` | 2 |
| `HELD2` | 10 | `MF3` | 10 | `E1F_WC_T5` | 2 |
| `DROPCONF_WC` | 10 | `MK1` | 10 | `E1F_T6` | 2 |
| `DROPCONF_FB` | 10 | `MK0` | 10 | `E1F_WC_T6` | 2 |
| `FAILSETTLE` | 10 | `RE_DED` | 20 | `E1F_T7` | 3 |
| `RESET` | 10 | `RE_RIDE` | 20 | `E1F_WC_T7` | 3 |
| `DUREL` | 10 | `RE_NEAR` | 20 | `XNT_TAKEN` | 10 |
| `XNT_REFUSED_EARLY` | 10 | `XNT_REFUSED_LATE` | 10 | `XNT_NO_ARRIVAL` | 10 |
| `XNT_SAME_CELL` | 10 | `XNT_TAKEN_C0` | 10 | `XNT_REFUSED_EARLY_C1` | 10 |
| `ARMFAIL_REOFFER` | 10 | `ARMFAIL_REOFFER_CTRL` | 10 | | |

Of the `HELD` lines, 10 run on `EVAL` with `--obs-ms 65000` and 10 with the default observation; 10 run on
`NO_REQUEST_CHECK` and 10 on `PERMIT_AT_TIMEOUT`. Of the `NONCOMPLETE` lines, 10 run on `EVAL`, 2 each on
`NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT` and `BOOKINGS_BY_F1_ID`, and 10 on `SOURCE_COMPLETE_ONLY`.
`NONCOMPLETE2_DELAY` runs 13 lines on `EVAL` and 10 on `BOOKINGS_BY_F1_ID`; `GAP` 10 on each of its two builds.
