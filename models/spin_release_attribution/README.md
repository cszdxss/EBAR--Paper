# SPIN model of the attribution of a UE Context Release Complete

Does an accepted Release Complete belong to the context instance that its entry in the CU's registry refers to?
`gen_attr.py` writes one Promela model per configuration, and `run_matrix.py` runs the 314 configurations. The CU's
registry functions are transcribed from `nr_ebar_f1_lifecycle.c` and its callers; they read only wire fields (CU UE
identifier, association number, DU UE identifier) and the local cookie.

## What is modelled

- One CU; two DUs, each on its own SCTP association with an epoch; one UE (two UEs at smaller bounds). Each UE has a
  constant CU UE identifier. A context instance is one UE context at one DU, created by a UE Context Setup; the UE
  leaves a DU by handover and can come back as a new instance.
- DU: on Setup Request it picks any free DU UE identifier from a pool of two (immediate reuse allowed) and answers
  Setup Response or Setup Failure. On Release Command it looks the context up by DU UE identifier only (`DUL=0`). If
  found, it releases the context and answers Release Complete; if not, it answers a Release Complete that echoes
  the identifiers and releases nothing (`UNK=1`), as the DU of OpenAirInterface does. Switches: lookup by both
  identifiers (`DUL=1`), silent on unknown identifiers (`UNK=0`), deferred release (`DUDELAY=1`).
- Transport: a queue of capacity 3 per association and direction.
  - `T1`: one ordered stream per association (the patched OpenAirInterface CU and DU send every F1AP message on
    stream 0 with ordered delivery).
  - `T2a`: one stream per UE, kept across that UE's contexts.
  - `T2b`: each context instance picks stream 0 or 1 at setup, and the DU answers on the stream of the command.
  - `T3`: any queued message may be delivered next. SCTP does not behave like this; the rows are for sensitivity.
  - An association close (budgeted) drops everything in flight, and the DU releases all its contexts without a
    Release Complete. Re-open keeps the association number and takes a new epoch.
- CU, RRC thread: attach; handover dispatch from the current instance to the other DU (`ebar_f1_begin` on the
  tuple, cookie read back by tuple, Setup Request to the target); on the target's Setup Response either handover
  complete (the tracked Release Command with that cookie is queued) or cancel. Risky behaviours, budgeted (`MAXF`):
  an untracked release of any active context, a repeat of an already issued Release Command (class `rep`; none in
  class `norep`), a handover cancel, an association close. `HOREL=1` lets the RRC dispatch a handover from a context
  it has already commanded to release.
- CU, F1 task: transmits the head of the RRC-to-F1 queue (`ebar_f1_transmit_command`) and calls
  `ebar_f1_capture_complete` on a Release Complete. A tracked message that is not accepted is dropped. Otherwise it
  goes to the RRC thread with its cookie, where `nr_ebar_dl_release_complete_captured` compares UE, association and
  DU UE identifier and consumes the entry.
- Ghost fields: on a Release Complete, the instance the DU actually released (0 if none), and the cookie of the
  command it answers. Only the assertions read them.
- Bounds of the main matrix: one UE, 4 instances, 3 handover dispatches, a shared budget `MAXF=2` over {1 untracked
  release, 1 repeat (`rep` only), 1 cancel, 1 close}, 3 registry slots, queues of 3. Two-UE rows: 2 dispatches,
  `MAXF=1`. Sensitivity row `F3`: `MAXF=3`.

Reuse of the CU UE identifier and any number of UE contexts with no order between them are modelled in
`../proverif_release_attribution/`.

## Properties

- `P1`: at every accepted capture, the Release Complete was sent for the instance that the entry's holding refers
  to.
- `P1w`: at every accepted capture, the instance the entry refers to has been released.
- `P2`: an entry (cookie) settles at most once.
- `P3`: in runs without association loss, the Release Complete that answers a tracked command is accepted for its
  own entry, unless that entry was already settled by a completion for the same instance.
- Witnesses (a "violation" means reachable): `W1` correct settlement after a second dispatch; `W2` a completion of
  another instance reaches a tracked entry and is refused; `W3` correct settlement on a reused (CU UE identifier,
  association, DU UE identifier) tuple.

Each ablation removes one check (variant `A_<name>`):

| Name | Removes |
|---|---|
| `NOTX` | the `transmitted` test at capture |
| `NOEP` | the epoch test at capture and at transmit |
| `NOEPC` | the epoch test at capture only |
| `NOEPT` | the epoch test at transmit only |
| `NODU` | the DU UE identifier comparison at capture and at the RRC consume |
| `NOONCE` | single use (capture ignores `received`, consume keeps the entry) |
| `NOEXCL` | the exclusivity at `begin` (a second entry for the same tuple is admitted) |

Row names are `<transport>_<class>_<variant>_<property>`. The variant is `none` (all checks), `A_<check>` (one check
removed), a sensitivity switch (`DUpair`, `DUsilent`, `DUdelay`, `HOafterREL`, `F3`) or `2UE`.

## Running

```
export SPIN=/path/to/spin
bash run.sh --jobs 2             # work and output directory: $EBAR_RUNS/release_complete (default /tmp/ebar_runs)
python3 regen_trails.py T2b_rep_none_P1 T2b_norep_none_P1 T2b_norep_none_P1w T2b_norep_none_P3 \
  T2b_norep_A_NOONCE_P2 T2b_norep_none_W1 T2b_norep_none_W3 T3_norep_A_NOONCE_P2 T1_rep_DUdelay_P1 \
  T1_rep_F3_P1 T2b_norep_2UE_P1 T2b_norep_2UE_P3
python3 rebuild_results.py       # RESULTS.json of the work directory, with the trails of regen_trails.py
bash collect.sh                  # copy RESULTS.json, trails and two example models here, rewrite tables.md
python3 make_tables.py RESULTS.json          # print the result tables
```

Every row is an exhaustive depth-first search (`-DCOLLAPSE -DSAFETY`, `-m200000`, at most 1.9 GB per pan run) with
a time-out of 1,800 s (status `TIMEOUT`; no stored row reaches it). The row times in `RESULTS.json` add up to
6,333.9 s (longest row 51.6 s). Each row keeps `runs/<row>/result.json` in the work directory, so a second `run.sh`
resumes.

Trails: a violated row is searched again with a breadth-first build (`-DBFS`), and its trail, the shortest, is
stored; that gives 82 trails. For the other 87 violated rows the breadth-first build of SPIN 6.5.2 reports no error.
For the twelve of them named in the `regen_trails.py` line above, `regen_trails.py` writes a trail from the
depth-first build, shortened with `pan -i`, and `rebuild_results.py` adds it to `RESULTS.json` (`trail_method`
`bfs` or `dfs -i`). The other 75 have no stored trail. `trails/` thus holds 94 counterexamples replayed with
`spin -t` (protocol steps only), one for each of 94 of the 169 violated rows; "no trail saved" in the tables marks a
violated row without one.

`collect.sh` replaces the stored `RESULTS.json`, `trails/`, the two models and `tables.md` in this directory.
`rel_attr_T1_norep_P1.pml` and `rel_attr_T2b_norep_P1.pml` are two of the generated models.

## Results

`tables.md` (written by `make_tables.py`) has every table with state counts. There, "without NOEP" is the row
`A_NOEP`, "holds (N st)" is an exhaustive search with N stored states, and "violated (k-step trail)" a violation. The
main rows:

T1, one ordered stream per association:

| Class | Checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|---|
| `norep` | all | holds (357,034 st) | holds (383,106 st) | holds (357,034 st) | holds (357,034 st) |
| `norep` | epoch test removed (`A_NOEP`) | violated (14) | holds (407,874 st) | holds (381,802 st) | holds (409,338 st) |
| `norep` | DU UE identifier comparison removed (`A_NODU`) | violated (24) | violated (24) | holds (354,350 st) | holds (354,382 st) |
| `norep` | `A_NOTX`, `A_NOEPC`, `A_NOEPT`, `A_NOONCE` or `A_NOEXCL` | holds | holds | holds | holds |
| `rep` | all | violated (25) | holds (482,458 st) | holds (454,178 st) | holds (454,506 st) |
| `rep` | DU UE identifier comparison removed (`A_NODU`) | violated (23) | violated (23) | holds (451,446 st) | violated (25) |
| `rep` | single use removed (`A_NOONCE`) | violated (25) | holds (339,378 st) | violated (27) | holds (317,194 st) |

T2b (a new context instance may use another stream), both classes: with all checks P1 and P1w violated (18 steps),
P3 violated (20 steps), P2 holds (6,408,909 states in `norep`, 6,408,906 in `rep`); with single use removed
(`A_NOONCE`), P2 is violated (22 steps in `norep`) and P3 holds. T3 shows the same pattern (P2 holds with 1,426,574 states in `norep` and
2,051,986 in `rep`).

Two UEs (`MAXF=1`, all checks): T1 and T2a hold P1, P1w, P2 and P3 in both classes (largest 2,276,566 states); T2b
violates P1 (18 steps), P1w and P3, and holds P2 (6,233,143 states). No two-UE row shows a failure across UEs.

Sensitivity under T1 with all checks: in class `norep`, lookup by both identifiers, a DU silent on unknown
identifiers, deferred release and `MAXF=3` hold every property, and `HOafterREL` violates P1 (16 steps). In class
`rep`, a DU silent on unknown identifiers holds every property; lookup by both identifiers (25), deferred release
(28), `HOafterREL` (16; P3 20) and `MAXF=3` (26) violate P1. Every T2b sensitivity row violates P1, P1w and P3 and
holds P2.

Witnesses with all checks: W1 and W3 are reached under every transport (14 and 18 steps where a trail is saved);
W2 is not reachable under T1 `norep` (357,034 states) and reached everywhere else.

What T1 (one ordered stream per association) needs:

- With all checks, P1 holds if the CU sends one Release Command per DU context and dispatches no handover from a
  context under release. Without these two conditions P1w still holds in every T1 row with all checks: the instance
  has been released whenever its entry settles.
- The epoch test (at capture or at transmit) and the DU UE identifier comparison are needed.
- Single use is needed only for P2, and only when the CU can repeat commands.
- The `transmitted` test and the exclusivity at `begin` change no result.
