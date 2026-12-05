# Explicit-state search: reuse of the CU UE identifier

`reuse_check.c` is a breadth-first search in C over the CU's receive path for UE Context Release Complete, UE Context
Release Request, F1 Setup and Reset Acknowledge, using only what that path can see. Can release evidence of one UE
context settle a claim, release a booking or remove the UE object of another context that later holds the same
gNB-CU UE F1AP identifier?

## What is modelled

- One CU, one DU, two successive UE contexts on CU UE identifiers {1,2} (lowest free first) and DU UE identifiers
  {7,8}, each claim with one DU context; association numbers 1–3; up to `MAXFAIL` association failures with
  re-establishment.
- CU, Release Complete: the F1AP task looks it up in the registry by its two identifiers and the association it came
  on, and drops one that is tracked but not accepted. The RRC task then matches claims by (number, association
  number, epoch of that association read at RRC time, DU UE identifier) and finally looks the UE object up by
  number. The Release Complete check (`RC1`) applies the handler's final clean-up only when the message names the
  (association number, DU UE identifier) that the UE object holds.
- CU, Release Request: the release-request check (`RR1`) accepts it only for an (association number, DU UE
  identifier) that the UE object holds.
- CU, F1 Setup: opens a new epoch. If an older claim of that DU exists, the CU sends a full Reset and closes the
  admission gate; the Reset Acknowledge settles only on (association, current epoch, transaction).
- Outbound release commands pass a queue stage and a transmit stage.
- DU: a Release Command looks the context up by DU UE identifier only; for an unknown identifier the DU answers with a
  Release Complete that echoes the command's identifiers; the Release Complete after a removal carries the CU UE
  identifier the DU stored for that DU UE identifier. F1 Setup Response and Reset clear every UE context without a
  Release Complete.
- The F1AP task, the RRC task, the outbound commands and the association events interleave freely. Ghost fields
  record the true origin of every message; only the property checks and the trace printer read them.
- Every distinct state is stored and compared in full; the numbers count distinct states and distinct transitions,
  not paths. A transition that would overflow a bounded queue is counted (`overflow_hits`) and not taken; every
  stored run has `overflow_hits=0`.

## Configurations

| Name | Meaning |
|---|---|
| `A1`–`A7` | the CU's rules under restrictions: `DUREUSE=0` the DU never gives a released DU UE identifier to a new context; `BEGIN_AFTER_REL=0` no handover starts for a UE whose release the AMF has commanded; `OTHERPATH=0` the retirement (the CU's removal of the UE context of a failed procedure) is the only path that removes the UE object; `NGAPNUM=0` the AMF's release command reaches only the object it was issued for; `MAXFAIL` association failures |
| `B1`–`B5` | sensitivity: association number reused (`AR=1`), messages in any order (`ORD=0`), two failures, DU UE identifier reuse |
| `N1`–`N5` | one rule removed or weakened, as controls: no release-request check (`RR1=0`), claim match without the DU UE identifier, claim refused when the number belongs to another UE object, claims settled at F1 Setup, Reset Acknowledge accepted without matching association, epoch and transaction |

## Properties

Each event is counted as the number of distinct transitions on which it fires. In the event names, `C-REL` is the
settlement of a claim on a Release Complete at the RRC task, "registry" is the F1AP task's table of tracked
commands, and "RC check" marks events of the Release Complete check. Violations:

- `P-a`: a claim or booking is settled while its own DU context still exists, or on the removal of a different
  context; a Reset Acknowledge or (with `MUT_SETTLE_AT_SETUP`) F1 Setup settles a claim whose context exists.
- `P-b`: a Release Complete that neither answers a command for UE context Y nor removed Y's context completes the
  removal of Y's UE object (F1, CU object); a Release Request about UE context X is accepted for Y; a Release Command
  issued for X removes Y's DU context (DU context); the AMF's release command for X is applied by number to Y (NGAP).
- `P-c`: a legitimate Release Complete does not settle its own claim, at the RRC task or at the F1AP stage.

The outputs also count premises (situations that must be reachable, such as two uncertified claims with the same
number) and further observations.

## Running

```
bash run.sh                                          # both series
bash run.sh A4_strict                                # one configuration, both series
python3 tabulate.py runs/without_release_complete_check
python3 tabulate.py runs/with_release_complete_check
bash show_trace.sh runs/without_release_complete_check A4_strict "P-b  Release Complete"
```

`run.sh` needs Linux with gcc, GNU `time` (`/usr/bin/time`) and coreutils `timeout`. It builds the checker with `-O2`
and runs each configuration with a time-out of `TMO` seconds (default 5400). In this directory it writes:

- `runs/<series>/<name>.txt`, one raw output per configuration: bounds, search statistics, result line, the count of
  every event, the shortest trace to every violation and a witness of every premise. These replace the stored files.
- `SUMMARY.txt`: a run of every configuration rewrites it; a run of one configuration appends its line.

Run a copy of the directory to keep the stored files. `tabulate.py` writes `TABLE.md`, the count of every event in
every configuration.

Stored runs: 273 s for the 17 configurations without the check (longest 39.1 s), 207 s for the 12 with it (longest
41.7 s), at most 4,055,620 kB resident memory per run. The `MAXSTATES=60000000` guard was not reached.

## Results

Counts of distinct transitions on which a violation of each class fires; "none" = not reached in a complete search.

Without the Release Complete check (`RC1=0`):

| Configuration | Parameters | Distinct states | P-a | P-b (F1, CU object) | P-b (DU context) | P-b (NGAP) | P-c |
|---|---|---|---|---|---|---|---|
| A1_default | `MAXFAIL=1` | 9,206,467 | 1,240 | 28,968 | 59,960 | 73,792 | 75,780 |
| A2_no_du_id_reuse | `MAXFAIL=1 DUREUSE=0` | 8,208,955 | none | 28,968 | none | 63,168 | 68,904 |
| A3_no_begin_after_rel | `MAXFAIL=1 BEGIN_AFTER_REL=0` | 5,671,797 | none | 16,250 | 53,474 | 64,960 | 864 |
| A4_strict | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0` | 5,082,371 | none | 16,250 | none | 55,984 | none |
| A5_strict_single_path | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0` | 826,535 | none | 932 | none | none | none |
| A6_default_no_failure | `MAXFAIL=0` | 1,104,183 | 296 | 6,024 | 6,662 | 8,022 | 34,974 |
| A7_strict_ngap_by_object | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 NGAPNUM=0` | 5,576,243 | none | 10,112 | none | none | none |
| N1_without_release_request_check | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 RR1=0` | 5,259,499 | none | 76,218 | none | 69,196 | none |
| N2_crel_ignores_du_id | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_CREL_NODU=1` | 5,115,307 | 16,688 | 16,250 | none | 55,984 | 4,680 |
| N3_crel_checks_holder | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_CREL_HOLDER=1` | 5,122,747 | none | 16,666 | none | 58,248 | 7,848 |
| N4_settle_at_setup | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_SETTLE_AT_SETUP=1` | 4,940,539 | 397,714 | 16,182 | none | 53,904 | none |
| B1_strict_assoc_number_reused | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 AR=1` | 12,437,355 | none | 28,532 | none | 95,814 | 128,894 |
| B3_strict_two_failures | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0` | 6,007,947 | none | 3,336 | none | none | none |
| N5_ack_without_match | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 MUT_ACK_ANY=1` | 6,007,947 | none | 3,336 | none | none | none |
| B2_strict_unordered | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0` | 5,065,877 | none | 25,712 | none | none | none |
| B5_ordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0` | 930,185 | none | 932 | 9,242 | none | 160 |
| B4_unordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0` | 6,536,747 | 15,818 | 82,148 | 53,768 | none | 4,556 |

With the Release Complete check (`RC1=1`):

| Configuration | Parameters | Distinct states | P-a | P-b (F1, CU object) | P-b (DU context) | P-b (NGAP) | P-c |
|---|---|---|---|---|---|---|---|
| A1_default | `MAXFAIL=1` | 9,164,359 | 1,240 | none | 59,960 | 75,190 | 75,620 |
| A2_no_du_id_reuse | `MAXFAIL=1 DUREUSE=0` | 8,166,847 | none | none | none | 64,566 | 68,744 |
| A3_no_begin_after_rel | `MAXFAIL=1 BEGIN_AFTER_REL=0` | 5,640,837 | none | none | 53,474 | 65,354 | 864 |
| A4_strict | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0` | 5,051,411 | none | none | none | 56,378 | none |
| A5_strict_single_path | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0` | 825,467 | none | none | none | none | none |
| A6_default_no_failure | `MAXFAIL=0` | 1,096,785 | 296 | none | 6,662 | 8,078 | 34,894 |
| A7_strict_ngap_by_object | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 NGAPNUM=0` | 5,556,027 | none | none | none | none | none |
| B1_strict_assoc_number_reused | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 AR=1` | 12,371,327 | none | none | none | 96,176 | 128,842 |
| B3_strict_two_failures | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0` | 6,003,527 | none | none | none | none | none |
| B2_strict_unordered | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0` | 5,053,797 | none | none | none | none | none |
| B5_ordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0` | 929,117 | none | none | 9,242 | none | 160 |
| B4_unordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0` | 6,524,667 | 15,818 | 56,006 | 53,768 | none | 4,556 |

The `P-a` cases in A1 and A6 are settlements on the removal of a different context instance (248 and 124
transitions for claims, 992 and 172 for bookings; `TABLE.md`). They need both a DU that reuses a released DU UE
identifier and a handover dispatched for a UE under commanded release; with either restriction (A2, A3) they do not
occur. In A1–A7, B1–B3 and B5 no claim or booking settles while its own DU context exists. A Reset Acknowledge
settles only claims whose contexts the DU has cleared, also with two association failures; in B3 the refusal of a
late acknowledgement fires on 7,610 transitions.

Removals: N1 gives P-b of the Release Request (42,906 transitions in `TABLE.md`), N2 P-a (16,688), N3 P-c (7,848),
N4 P-a (397,714). Accepting a Reset Acknowledge without the match (N5) gives no violation in this model.

Without the Release Complete check, a Release Complete of an earlier holder finishes the removal of the current
holder's UE object in all 17 configurations. The shortest such run has 15 steps, or 20 steps where the retirement is
the only path that removes the UE object (A5, B2, B3, B5, N5). With the check no such run remains when messages are
in order; with messages in any order and DU UE identifier reuse (B4) it remains. The raw outputs in each series
directory have the shortest trace of each violation.
