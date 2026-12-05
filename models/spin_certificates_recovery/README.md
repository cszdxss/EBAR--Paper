# SPIN model of release certificates after a failed F1 procedure

After a dispatched F1 procedure fails, the CU keeps its claim (quarantine), because it has no evidence that the DU
released the procedure's resources. `recovery.pml` asks which evidence lets the CU reclaim such a claim soundly, which local
checks that needs, and when reclamation makes progress. Every rule is a preprocessor switch (`spin -DNAME=v`).
`run_all.py` runs 691 rows, one per (configuration, property).

## What is modelled

- CU: a table of `NC` claims (2 or 3), each FREE, HELD, QUAR or DONE (and LOST under restart variant P0), with the
  DU context identifier, the epoch at dispatch, a pending flag and a cleanup counter; per identifier the number of
  Release Commands sent and not yet answered (`oc[id]`, reset when the association aborts).
- DU: contexts NONE or LIVE with a ghost owner; one F1 association with an epoch. Two FIFO channels of capacity 12
  carry SETUP, REL_CMD, REL_CMPL, ERR (and SETUP_FAIL with `SFAIL=1`) with identifier and ghost tag only; there is
  no transaction identifier.
- Rules: `IDF` dispatch only an identifier that no HELD or QUAR claim references; `PEND` accept only for a claim
  with a command outstanding; `EPO` accept only for a claim of the current epoch; `NEG` ERR settles the claim
  (negative evidence); `EPOCHREC` re-setup settles every claim of an older epoch; `CLEAN` cleanup commands for QUAR
  claims (`CLEANEP=1`: current epoch only; at most 1 + `MAXDUP` per claim and association); `IDFOUT` dispatch only an
  identifier with no unanswered command (`oc[id] == 0`); `SFAIL` the DU answers a refused SETUP with SETUP_FAIL,
  which settles the claim of that dispatch; `TIMEOUT` a timer settles a QUAR claim; `DUREUSE` (`du0`/`du1` in row
  names) the DU may give an identifier to a new context right after a release; `RESTART` with variants P0 (restart
  aborts the association, nothing kept), P1 (hot restart, nothing kept), P2 (hot restart, claim table and epoch
  kept, `oc` lost).
- Rule sets in the row names: `spec` = IDF, PEND, EPO, NEG, EPOCHREC, CLEAN with `CLEANEP=1` and `MAXDUP=1`;
  `nodup` = `spec` with `MAXDUP=0`; `idfout` = `spec` with `IDFOUT=1`.
- Row groups: `full.*` the whole rule set; `abl.*` one rule removed or added; `live.*` liveness; `p5.*` the boundary
  rows (property 5 in the comments of `recovery.pml`: a released context whose answer is lost, against a context
  still live, as the CU sees them); `dup.*` a DU-to-CU channel that may deliver a message twice (once) and reorder,
  which SCTP does not do; `sfail.*` SETUP_FAIL instead of negative evidence.
- Bounds: identifier pool 2; 2 or 3 claims; at most 2 association aborts and so at most 2 re-setups; at most 1
  restart; at most 1 duplicate in the `dup` channel.

One identifier stands for the UE F1AP pair; the DU-to-CU channel is FIFO except in the `dup.*` rows; one DU, one
association.

## Properties

- `SOUND` (not the contract's SOUND): when a claim becomes DONE, no LIVE context is owned by it (assertion at the transition).
- `SOUND_INV`: in every state no LIVE context is owned by a DONE claim (also catches a context created after its
  claim was settled).
- `COUNT`: the number of LIVE contexts is at most the number of claims that are HELD, QUAR or LOST.
- `GEN`: a settlement caused by a message is caused by a message tagged with the settled claim.
- `LIVE`: `(<> [] up) -> [] (cst[k]==QUAR -> <> cst[k]==DONE)` for every claim, under SPIN's process-level weak
  fairness (`pan -a -f`). Rows marked `nofair` run without fairness and give the same result.
- Boundary rows: `p5.A` forces the CU-visible events dispatch, normal-completion command, association abort,
  failure, with the CU receiving nothing; `BOUNDARY_A` asks whether claim 0 can stay QUAR forever although the DU
  released its context. `p5.B` adds the timer. `UNREACH` is `LIVE` for a DU that never comes back.

## Running

```
SPIN=/path/to/spin python3 run_all.py --work /tmp/recovery_work     # all 691 rows
python3 summarize.py                                                # result matrix
python3 summarize.py abl.idfout                                     # rows whose name starts with this
```

- Safety rows: `gcc -DSAFETY -DNOREDUCE -DREACH -DCOLLAPSE -DMEMLIM=2000`, `pan -m200000 -i` (the saved trail is the
  shortest pan finds for that property).
- Liveness rows: `gcc -DNOREDUCE -DNFAIR=4 -DCOLLAPSE -DMEMLIM=2000`, `pan -a -f` (or `pan -a`).

Every search is exact and every pass exhaustive. The largest row stored 9,672,583 states and used 1,235.691 MB; the
row times in `RESULTS.json` add up to 1,947.6 s.

`run_all.py` writes into this directory, whatever `--work` is. A run of every row deletes the stored `trails/` first
and replaces `RESULTS.json`; `--only` merges its rows into `RESULTS.json`. Run a copy of this directory to keep the
stored files.

- `RESULTS.json`: per row the switches, property, result, states, depth, memory, exhaustive flag, seconds and
  commands.
- `trails/`: event lists `*.events.txt` and `P5_alignment.txt`. A run also writes the raw `spin -t` replays there as
  `*.spin_t.txt`; these are not stored. In an event list, `CU` rows are visible to the CU, `DU` and `NET` rows are
  not, and `{...}` is ghost information.

## Results

Numbers are steps of the shortest trail; "ok" is an exhaustive pass. Whole rule set (`full.*`):

| Configuration | SOUND | SOUND_INV | COUNT | GEN | Largest row (states) |
|---|---|---|---|---|---|
| spec nc2 du0 | ok | ok | ok | 55 | 60,670 |
| spec nc2 du1 | 56 | 58 | 58 | 55 | 48,537 |
| spec nc3 du0 | ok | ok | ok | 56 | 1,685,908 |
| spec nc3 du1 | 57 | 59 | 59 | 56 | 1,190,508 |
| nodup nc2 du0 | ok | ok | ok | 57 | 15,904 |
| nodup nc2 du1 | 58 | 60 | 60 | 57 | 13,867 |
| nodup nc3 du0 | ok | ok | ok | 58 | 175,390 |
| nodup nc3 du1 | 59 | 61 | 61 | 58 | 133,232 |
| idfout nc2 du0 | ok | ok | ok | ok | 57,754 |
| idfout nc2 du1 | ok | ok | ok | ok | 58,114 |
| idfout nc3 du0 | ok | ok | ok | ok | 620,038 |
| idfout nc3 du1 | ok | ok | ok | ok | 635,230 |

`LIVE` holds for all twelve rule-set rows (`live.*`, largest 3,209,079 states).

Shortest SOUND trail of `spec` with identifier reuse (`trails/full.spec.nc2.du1__SOUND.events.txt`):

1. Claim 0 is dispatched on identifier 1, fails, and gets two cleanup commands.
2. The DU releases the context on the first and answers the second with ERR.
3. Claim 1 is dispatched on identifier 1 (IDF allows it, claim 0 is DONE) and sends its command; the DU creates
   claim 1's context.
4. The stale ERR settles claim 1 while its context is live.

With `MAXDUP=0` the same happens, because the normal-completion command and one cleanup command are already two
commands for one claim. PEND and EPO cannot tell the claims apart: both are pending and of the current epoch. Without
NEG the four safety properties hold in every configuration run (`abl.spec-NEG`, `abl.nodup-NEG`).

One rule changed at a time, FIFO channels (rows `abl.*`, nc2):

| Rule changed | spec, du0 | spec, du1 | idfout, du0 and du1 |
|---|---|---|---|
| none | GEN 55 | SOUND 56, COUNT 58, GEN 55 | all ok |
| -IDF | GEN 40 | SOUND 42, COUNT 58, GEN 39 | GEN 40 (du0), 39 (du1); SOUND and COUNT ok |
| -PEND | GEN 51 | SOUND 52, COUNT 54, GEN 51 | all ok |
| -EPO | GEN 55 | SOUND 56, COUNT 58, GEN 55 | all ok |
| -NEG | all ok | all ok | all ok |
| -EPOCHREC | GEN 55 | SOUND 56, COUNT 58, GEN 55 | all ok |
| +TIMEOUT | SOUND 25, COUNT 27, GEN 49 | SOUND 25, COUNT 27, GEN 49 | SOUND 25, COUNT 27; GEN 51 (du0), ok (du1) |
| -CLEANEP | GEN 55 | SOUND 56, COUNT 58, GEN 55 | all ok |
| -CLEAN | all ok | all ok | all ok |

The `nodup` ablations with three claims give the same pattern. Under `idfout` the only removal that breaks a safety
property is IDF, and only GEN. A timer that settles a claim breaks SOUND in every rule set: 25 steps with two claims,
26 with three (run for `nodup`). The trail: dispatch, the DU creates the context, the claim fails, the timer settles
it while the context is live.

Liveness with one rule removed (`live.*`, nc2): without IDF, PEND, EPO or CLEANEP, `LIVE` holds in every rule set.
Without NEG it is violated with `du0` (133 steps for `spec` and `idfout`, 119 for `nodup`) and not with `du1`; a
claim whose context the DU never created can be settled only by negative evidence or by an epoch change. Without
EPOCHREC it is violated (121 steps with `du0` and 120 with `du1` for `spec` and `idfout`; 111 and 110 for `nodup`),
and without CLEAN too (88 steps).

SETUP_FAIL instead of negative evidence (`sfail.*`, `live.sfail.*`, all with `NEG=0`): SOUND, SOUND_INV, COUNT,
GEN and LIVE hold for `idfout` with two and three claims and for `spec` with two claims, with and without identifier
reuse.

Restart variants (`full.*.P0`, `P1`, `P2`; two and three claims give the same pattern):

| Variant | spec du0 | spec du1 | idfout du0 | idfout du1 |
|---|---|---|---|---|
| P0: restart aborts the association, nothing kept | SOUND, COUNT ok; GEN as without restart | as without restart | all ok | all ok |
| P1: hot restart, nothing kept | SOUND 20 | SOUND 20 | SOUND 20 | SOUND 20 |
| P2: hot restart, claim table and epoch kept | SOUND, COUNT ok; GEN as without restart | as without restart | SOUND ok, GEN 61 | SOUND 62, COUNT 64, GEN 61 |

The step counts in the restart table are those of two claims (three claims: P1 SOUND 21; `idfout` P2 GEN 65, SOUND
66). Under P2 the count of unanswered commands is lost at the restart, which re-enables the stale-ERR run above.

DU-to-CU duplication and reordering (`dup.*`): with `du0`, SOUND and COUNT hold for every rule set and every single
ablation except +TIMEOUT, and GEN fails (40–48 steps). With `du1`, SOUND fails in every row (25 steps with the timer,
42–49 otherwise), also under `idfout`, whose counter a duplicated Release Complete fools.

Boundary: `p5.A.safety` passes all four safety properties. `p5.A.ltl` has a run in which the DU released claim 0's
context and claim 0 stays QUAR forever (40 steps); `p5.B.timer` violates SOUND (30 steps). Up to the timer the two
runs have the same CU-visible events (`trails/P5_alignment.txt`): the CU sees the same four events whether the
context is gone or live. With a DU that never comes back (`p5.unreach.*`), `UNREACH` is violated under every rule
set (112 steps for `spec` and `idfout`, 92 for `nodup`), while under `idfout` the four safety properties hold.
