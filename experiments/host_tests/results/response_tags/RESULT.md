# R2 (captured-exchange matching): code-level mutation test

**Result.** With the handler of the tree, a late step-2 command response for UE1 dispatched after key confirmation leaves UE1's holding in place and UE2's ordinary handover, which takes a permit, refused at K=1. With **E3c alone** (the settlement branch keyed on the current `phase==4` instead of the captured `step==3`), the same response makes the account **release UE1's holding** (`held_after=0`, `rel_after=1`) and **admit UE2's ordinary handover** (`ue2_admitted=1`, `ord_live=1`) although the host dispatched **no step-3 (DU-retirement) response** for UE1 (`ue1_step3_dispatched=0`). Of the six atomic edits, **only E3c is killed by a vector on its own**; E3a is killed by neither vector but fails the ported check `test_feedback.c:56`; against vector A the purpose==1 branch (E1), `ebar_sc_accept` and the step key back each other up (only E1+E3a+E3c is killed); E2, E3b and E4 are not reached in this scenario. All 13 builds (ORIGINAL and twelve edited ones) are AddressSanitizer / UndefinedBehaviorSanitizer / LeakSanitizer clean with `detect_leaks=1`, and a positive LeakSanitizer control shows leaks are reported. `overall_pass = true` (24/24 checks).

## 1. What is built

A single-process gcc host (`host/r2_host.c`) that compiles:

- the **current response handler** `rrc_CU_process_ue_context_modification_response`, extracted byte for byte from `openair2/RRC/NR/rrc_gNB.c` (located by its signature);
- the adapter `nr_ebar_deadline_oai.c`, account core `nr_ebar_deadline.c` and F1 lifecycle `nr_ebar_f1_lifecycle.c` of the same tree, used verbatim;
- the **production** `nr_ebar_sc_exchange.h`, which carries the `ordinary_purpose` / `ho_command_token` fields the current handler reads.

The host is built on the tree's adapter harness `openair2/RRC/NR/tests/adapter/` (`test_nr_ebar_deadline_oai.c`), whose `main` is renamed `adapter_suite_main` so the host owns `main()` and runs the whole suite in-process.

## 2. The atomic edits

Six compile-time edits of the extract, each an `#ifndef MUT_*`/`#else`/`#endif` guard. With no macro defined the handler is the extract.

| edit | macro | `rrc_gNB.c` | change |
|---|---|---|---|
| **E1** | `MUT_E1` | 5274-5280 | remove the ordinary_purpose==1 NOTIFICATION_ACK early return |
| **E2** | `MUT_E2` | 5281-5291 | remove the ordinary_purpose==2 COMMAND_ACK branch |
| **E3a** | `MUT_E3a` | 5299-5300 | drop the ebar_sc_accept(...) term of the owner predicate |
| **E3b** | `MUT_E3b` | 5304 | key the query branch on the current phase==1 instead of the captured step==1 |
| **E3c** | `MUT_E3c` | 5322 | key the retirement (settlement) branch on the current phase==4 instead of the captured step==3 |
| **E4** | `MUT_E4` | 5361 | drop the ordinary_purpose==2 gate of the final inter-CU handover block |

**E3** = E3a+E3b+E3c; **FULL** = all six (`MUTANT_NO_PURPOSE.diff`). One diff per variant: `MUTANT_<variant>.diff` (`+` written as `_`).

E3 keeps the association, DU id, F1 data, nonce, generation and epoch terms of the owner predicate (`rrc_gNB.c:5294-5298`) and the context, failed-lane and association-epoch checks above it (5254, 5257-5268, 5271). E3a removes the `ebar_sc_accept(...)` term, i.e. these clauses of `nr_ebar_sc_exchange.h:22-31`: captured operation non-zero; event exchange serial non-zero; operation match; epoch match; `event.step` in 1..3; per-step dedup; step/phase compatibility (1 -> phase 1; 2 -> phase 3 or 4; 3 -> phase 4); and the update of the seen mask. E3b and E3c replace the captured-step keys of the query and settlement branches by current-phase keys.

## 3. Scenario, vectors and controls

`K = 1` unless stated (`cap_c = 2`, so the per-slot start credit is never the binding constraint).

- **UE1 (rrc_ue_id 11)**: dedicated intra-cell refresh on the samecell-fallback carrier: armed, authorized (holding in flight in the single K=1 slot), key-confirmed (`ebar_dl_confirm`), handler phase set to 4 by the host, waiting for its step-3 DU-retirement response.
- One **late acknowledgement** for UE1 is dispatched:
  - **Vector A, stale ordinary completion-notification response** (supplementary): `ordinary_purpose=1, operation=0, step=0` (the producer is `handle_rrcReconfigurationComplete()` in `rrc_gNB.c`).
  - **Vector B, delayed command-delivery response**: a step-2 command response (`operation=999, ordinary_purpose=0`) dispatched after key confirmation.
- **UE2 (rrc_ue_id 22)**: its ordinary intra-CU F1 handover (`itti_f1_ho`, which takes a permit) becomes due.
- No step-3 response for UE1 is dispatched in either vector.

**Positive controls** (ORIGINAL; asserted in every variant):

| control | observation | meaning |
|---|---|---|
| **C1** K=1, due inside UE1's holding | `install_rejected=1` `code=5` (`DL_CAPACITY`) envelope_ms=`[9500,10300)` due_ms=`9800` `ue1_held=1` | a second overlapping refresh is refused at installation while UE1's holding is in flight |
| **C1k2** same install at K=2 | `armed=1` `code=0` (`DL_OK`) due_inside_envelope=`1` | with the due still inside UE1's holding, the install is armed at K=2: C1's refusal is the K=1 in-flight cap |
| **C1out** K=1, due outside the holding | `armed=1` `code=0` (`DL_OK`) envelope_ms=`[12900,13700)` due_ms=`13800` | at K=1 an install that does not overlap UE1's holding is armed: C1's refusal is about the overlap |
| **C2** genuine step-3 then UE2 | `held=0 released=1` then `ue2_admitted=1` | the host drives the real settlement path; UE2 is admitted once UE1 genuinely settles |
| **C3** K=2 while UE1 held | `held=1 released=0 ue2_admitted=1` | the K=1 refusal in the vectors is the in-flight cap |
| on-time step-2 at phase 3 | `held=1 released=0` | a step-2 response before key confirmation is harmless |

## 4. Kill matrix

A **kill** is a cross-assertion failure: the ORIGINAL assertions (`held_after==1`, `rel_after==0`, `ue2_admitted==0`, `ord_live_after==0`) are run unchanged against the variant and fail. *Handler event* is what the handler logged for the late acknowledgement. *Ported checks failing* lists the `test_feedback.c` CHECK lines that fail on the variant; all other ported checks pass.

| variant | vector A (stale notification) | A: handler event | vector B (delayed command) | B: handler event | ported checks failing (of 22) | row as expected |
|---|---|---|---|---|---|---|
| **ORIGINAL** | not killed | `NOTIFICATION_ACK` | not killed | `INTERMEDIATE_RESPONSE` | none | yes |
| **E1** | not killed | `REPLY_REJECTED(owner)` | not killed | `INTERMEDIATE_RESPONSE` | none | yes |
| **E2** | not killed | `NOTIFICATION_ACK` | not killed | `INTERMEDIATE_RESPONSE` | none | yes |
| **E3a** | not killed | `NOTIFICATION_ACK` | not killed | `INTERMEDIATE_RESPONSE` | `:56` | yes |
| **E3b** | not killed | `NOTIFICATION_ACK` | not killed | `INTERMEDIATE_RESPONSE` | none | yes |
| **E3c** | not killed | `NOTIFICATION_ACK` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:51` | yes |
| **E4** | not killed | `NOTIFICATION_ACK` | not killed | `INTERMEDIATE_RESPONSE` | none | yes |
| **E3** | not killed | `NOTIFICATION_ACK` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:49,:50,:51,:56` | yes |
| **E1+E3a** | not killed | `INTERMEDIATE_RESPONSE` | not killed | `INTERMEDIATE_RESPONSE` | `:56` | yes |
| **E1+E3c** | not killed | `REPLY_REJECTED(owner)` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:51` | yes |
| **E3a+E3c** | not killed | `NOTIFICATION_ACK` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:49,:50,:51,:56` | yes |
| **E1+E3a+E3c** | **KILLED** | `DU_RETIREMENT_RESPONSE` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:49,:50,:51,:56` | yes |
| **FULL** | **KILLED** | `DU_RETIREMENT_RESPONSE` | **KILLED** | `DU_RETIREMENT_RESPONSE` | `:49,:50,:51,:56` | yes |

*Not reached* = the guarded code never executes in this scenario, so its removal cannot be observed here.

- **Vector B is killed by E3c alone.** `ebar_sc_accept` accepts a first step-2 response at phase 4 (step 2 is compatible with phase 3 or 4), so the only guard against vector B is the captured-step key of the settlement branch: with `step==3` the response is an `INTERMEDIATE_RESPONSE`; with `phase==4` it is taken as the DU retirement. Every variant containing E3c is killed by B; no variant without E3c is.
- **E3a alone is killed by neither vector but fails the ported check `:56`** (old operation rejected after the same wire identity is reused). That check exercises the operation-match clause of `ebar_sc_accept`; no other owner term compares the operation.
- **Against vector A, three guards back each other up:** the purpose==1 early return (E1), `ebar_sc_accept` (rejects `operation=0` / `step=0`) and the step key (`step=0` is not 3). Only **E1+E3a+E3c** (and FULL) is killed by A.
- **Dedup:** `:49` (a copied intermediate reply cannot retire at phase 4) and `:50` fail only when E3a and E3c are removed together. `:51` is the ported form of vector B and fails whenever E3c is present.
- **Not reached:** E2 (no vector carries `ordinary_purpose==2`), E3b (no response carries `du_to_cu_rrc_info`) and E4 (`ho_context` is NULL). Their rows match ORIGINAL by construction.

## 5. Ported `test_feedback.c` checks

Source: `openair2/F1AP/tests/portable/test_feedback.c of the tree`. Ported: :48-66 and :72-81 (CHECKs at :49-63, :65, :66, :73, :75, :78, :80, :81 = 22); total per variant: **22**.

## 6. Adapter suite: 252 checks, 0 failures inside every variant build and through `harness/run_adapter_suite.sh`; sanitizers clean.

## 7. Sanitizers and leak detection

- Every variant runs with `ASAN_OPTIONS=detect_leaks=1` (`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=0`); any AddressSanitizer, LeakSanitizer or UBSan report marks the variant non-clean. All 13 are clean.
- Positive LeakSanitizer control: the ORIGINAL host built with `-DR2_LSAN_POSITIVE_CONTROL` leaks one 4242-byte block on purpose. With `detect_leaks=1`: rc=`1`, leak reported: yes. With no `ASAN_OPTIONS`: rc=`1`, leak reported: yes.

