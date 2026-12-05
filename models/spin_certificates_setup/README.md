# SPIN model of settlement after F1 Setup

`setup.pml` asks when the CU may settle a claim whose DU context belonged to an F1 association that was lost. The
model has one claim, whose context is live at the DU when the old association is lost. The exchange after the loss
is split into its events: the DU sends F1 Setup Request, the CU answers with Setup Response, the DU processes the
response and clears its contexts, later messages follow. Delay and a further loss of the association are allowed
between any two events (`MAXAB=2`). The recovery model (`../spin_certificates_recovery/`) treats the same exchange as
one step.

## Switches and properties

- `SETTLE`: when the CU settles.
  - 0: when it sends Setup Response.
  - 1: at the first DU message on the new association after that.
  - 2: at the DU's answer to a request the CU sends after Setup Response (transaction number checked).
  - 3: as 2, with a full F1 Reset as the request. The DU's Reset handler clears all UE contexts before it
    acknowledges (TS 38.473 clause 8.2.1.2.1).
- `DUEARLY=1`: the DU may send a message after Setup Request and before it has processed Setup Response.
- `ASYNC=1`: the DU only starts clearing when it receives Setup Response and finishes in a later step.
- Safety, `assert(!du_ctx_old)` at each settlement (CLEARED and NOGHOST in the comment of `setup.pml`): when the
  claim is settled, the DU holds no context of the older association.
- Progress, `ltl progress { (<>[] up) -> <> settled }`: if the association stays up from some point on, the claim
  is settled.

## Running

```
SPIN=/path/to/spin bash run_setup.sh [work dir]
```

Safety runs `pan -E -i` built with `-DSAFETY -DNOCLAIM`; progress runs `pan -E -a -f -N progress`. The script writes
`RESULTS.txt` (switches, errors, states stored, trail length) and `trails/<configuration>.trail.txt` (`spin -t -p`
steps of the CU, DU and environment) into this directory and replaces the stored files; run a copy of the directory
to keep them. All 32 runs take a few seconds.

## Results

From `RESULTS.txt`; trail lengths are lines of the stored trail. The settlement assertions stay active in the
progress runs. Every "violated" in the Progress column is a violation of that assertion; no run found an acceptance
cycle.

| SETTLE | DUEARLY | ASYNC | Safety | Progress |
|---|---|---|---|---|
| 0 | 0 | 0 | violated, trail 22 lines; 7 states | violated, trail 22 lines; 3 states |
| 0 | 0 | 1 | violated, trail 22 lines; 7 states | violated, trail 22 lines; 3 states |
| 0 | 1 | 0 | violated, trail 22 lines; 9 states | violated, trail 22 lines; 3 states |
| 0 | 1 | 1 | violated, trail 22 lines; 9 states | violated, trail 22 lines; 3 states |
| 1 | 0 | 0 | holds; 84 states | holds; 86 states |
| 1 | 0 | 1 | violated, trail 34 lines; 120 states | violated, trail 34 lines; 14 states |
| 1 | 1 | 0 | violated, trail 29 lines; 16 states | violated, trail 29 lines; 5 states |
| 1 | 1 | 1 | violated, trail 29 lines; 17 states | violated, trail 29 lines; 5 states |
| 2 | 0 | 0 | holds; 490 states | holds; 625 states |
| 2 | 0 | 1 | violated, trail 40 lines; 622 states | violated, trail 40 lines; 39 states |
| 2 | 1 | 0 | holds; 898 states | holds; 1,233 states |
| 2 | 1 | 1 | violated, trail 40 lines; 948 states | violated, trail 54 lines; 16 states |
| 3 | 0 | 0 | holds; 490 states | holds; 625 states |
| 3 | 0 | 1 | holds; 794 states | holds; 1,111 states |
| 3 | 1 | 0 | holds; 898 states | holds; 1,233 states |
| 3 | 1 | 1 | holds; 1,370 states | holds; 1,999 states |

Settling at the Setup Response fails in every configuration. Settling on the first later DU message fails when the
DU may send early or clears asynchronously. Settling on the answer to a generic request fails when the DU clears
asynchronously. Only the acknowledgement of a Reset sent after the Setup Response holds in all eight configurations,
and with it the claim is settled once the association stays up.
