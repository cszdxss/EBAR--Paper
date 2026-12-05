# Explicit-state search of a timer-based scheme

`timer_scheme_search.py` searches small models exhaustively, breadth first, and prints the shortest run to each
violated property. It compares a timer-based scheme with the rules of EBAR. Time advances in ticks.

The timer-based scheme has per-procedure transaction identifiers, a lock that admits one procedure per UE, and a
takeover of the refresh by a handover that is atomic in the CU's owner thread. Every start is admitted on the number
of procedures executing at that instant, against K and the start credit. There is no reservation when a refresh is
taken on and no recheck of the account at a takeover.

## Models

- **A**, admission: two refreshes taken on, a handover that may take a refresh over, an ordinary procedure of a
  third UE, capacity K and start credit C (`C_start`) per tick. A started procedure holds its unit for exactly three
  ticks (`L = 3`). The start window is `[due, due + J]` with `J = 1`; the search chooses due times 1 to 5. A
  dedicated refresh confirms its key `B = 2` ticks after its start; `B_H` is the same delay for a handover (2 unless
  a row says otherwise). The replacement window admits a takeover only if `now + B_H` is not after the deadline. No
  faults in this model.
- **G**, the takeover checks on model A: every step follows the EBAR rules except one takeover per run, which is
  made without any check. A takeover is unsafe if, after it, a state can still be reached with more than K
  procedures live, more than C starts in a tick, or a refresh not confirmed by its deadline. Each takeover is
  classed by three checks, all with the replacement window:
  - `R1+window`: the complete recheck of R1;
  - `containment+window`: a takeover only inside the refresh's reserved start window, without reading the account;
  - `no-credit+window`: the refresh's own reservation left in the account.
- **B**, the takeover racing the timer: cancel synchronous or asynchronous, timer callback with or without a
  recheck, check and commit in one step or split, per-UE lock (mutex) on or off.
- **C**, release evidence and identifiers: one refresh procedure P1 of UE A and a later UE N whose DU context reuses
  P1's DU UE identifier; release by command and Release Complete; delayed and lost evidence; DU reset; resent
  release commands.
- **D**, uncertain outcome after a time-out: command lost, UE access fails, Complete lost or late; no retry (R4) or a
  retry from the same NH toward the same cell.

Two UEs (three in A and G with the ordinary procedure), K at most 2, no message loss unless a row says so.

## Properties

Each property is stated as the requirement; the tables list the ones that are violated.

- `CAP`: at most K procedures are live.
- `CSTART`: at most C procedures start in a tick.
- `PROMISE`: a refresh taken on is confirmed by its deadline in a run without faults.
- `ONCE`: the accepted NH enters at most one derivation.
- `PERUE`: at most one procedure of a UE executes at a time.
- `SOUND`: every live procedure is held in the account.
- `UNREL`: a release command removes only the context it was issued for.
- `ATTR`: evidence of a context settles only that context's holding.
- `LEAK`: a holding whose procedure is gone is eventually settled.
- `INJ`: a Complete confirms only the attempt it answers.
- `MISMATCH`: the CU confirms only a key the UE holds.

## Running

```
python3 -I timer_scheme_search.py            # all models: rewrites RESULTS.json and runs/model_*.txt
python3 -I timer_scheme_search.py B C D      # selected models
```

One thread; all five models together take about 15 s, and the search is deterministic.

- `RESULTS.json`: per row the states, the violated properties with the length of the shortest run, the run itself
  and the configuration.
- `runs/model_<X>.txt`: every shortest run step by step, and the state it ends in as `field=value` pairs (the fields
  of a UE joined by `/`, an en dash for an empty field).

## Results

Rows A–D; the number after a property is the length of its shortest run in steps.

| Row | Variant | Violated (steps) | States |
|---|---|---|---|
| A0 | timer scheme, K=1, two timers only (no handover, no ordinary procedure) | PROMISE (4) | 723 |
| A1 | timer scheme, K=1, no handover (dedicated only) | PROMISE (4) | 3,817 |
| A2 | timer scheme, K=1, handover of UE0 | PROMISE (4) | 15,853 |
| A3 | timer scheme, K=2, handovers of UE0 and UE1 | PROMISE (5) | 292,967 |
| A4 | dedicated only, reservations, ordinary admitted on instantaneous count | PROMISE (4) | 2,998 |
| A5 | dedicated only, reservations, ordinary admitted on full account | no violation | 2,179 |
| A6 | dedicated only, reservations, K=2, ordinary on instantaneous count | PROMISE (4) | 6,720 |
| A7 | reservations, take-over on instantaneous count (reservations, without R1) | PROMISE (4) | 10,130 |
| A8 | reservations, take-over checks own reservation only (ticket) | CAP (3), PROMISE (4) | 10,787 |
| A9 | reservations, take-over only inside own reservation (containment, no account read) | no violation | 8,800 |
| A10 | reservations, take-over on full account minus own reservation (R1) | no violation | 10,047 |
| A11 | = A10, K=2, handovers of both UEs | no violation | 216,730 |
| A12 | K=2, C=1, take-over checks K but not the start credit | CSTART (3), PROMISE (4) | 178,595 |
| A13 | K=2, C=1, take-over checks K and start credit (R1 with C_start) | no violation | 164,398 |
| A14 | R1, no window, handover as fast as the refresh (B_H=2) | no violation | 10,047 |
| A15 | R1, no window, handover slower (B_H=3) | PROMISE (3) | 10,047 |
| A16 | R1 and window, handover slower (B_H=3) | no violation | 9,300 |
| A17 | containment, no window, handover slower (B_H=3) | PROMISE (3) | 8,800 |
| A18 | dedicated only, reservations, K=2, C=1, ordinary checks K only | CSTART (3), PROMISE (4) | 5,060 |
| B1 | timer scheme: async cancel, no callback check, atomic take-over, per-UE mutex | ONCE (7) | 220 |
| B2 | timer scheme with synchronous cancel, no callback check | ONCE (8) | 134 |
| B3 | timer scheme without per-UE mutex | ONCE (6), PERUE (6) | 304 |
| B4 | callback check, but take-over check and commit split | ONCE (9) | 273 |
| B5 | callback check, take-over split, synchronous cancel | ONCE (9) | 184 |
| B6 | callback check + atomic take-over (EBAR serialized commit) | no violation | 204 |
| B7 | = B6 without per-UE mutex | no violation | 204 |
| B8 | = B6 with synchronous cancel | no violation | 135 |
| C1 | settle on confirmation (R3 removed), no faults | SOUND (1) | 72 |
| C2 | settle on release evidence or on a timeout (timer scheme, safe time-out) | SOUND (5) | 97 |
| C3 | evidence matched by DU UE id only, id reused, no faults | ATTR (5), LEAK (12), SOUND (6) | 96 |
| C4 | evidence matched by id + exchange tag, resend of the release command on timeout | LEAK (16), UNREL (9) | 197 |
| C5 | evidence matched by id + exchange tag, one command per context, DU reset ignored | LEAK (8) | 200 |
| C6 | id + exchange tag, one command per context, reset settles by epoch, one fault | LEAK (11) | 152 |
| C7 | = C6 without identifier reuse, id-only matching | LEAK (11) | 64 |
| D1 | R4: no retry | no violation | 56 |
| D2 | timer scheme: retry after timeout, Completes matched by transaction id | ONCE (4) | 219 |
| D3 | timer scheme: retry after timeout, Completes matched by key only | INJ (6), MISMATCH (7), ONCE (4) | 219 |

The variant texts are the row labels in `RESULTS.json`. In A8, "ticket" is a takeover check that looks only at the
refresh's own reservation, as a one-use ticket bound to the refresh would. In model D the CU's observations are the
same whether the UE applied the key without its Complete arriving or never applied it (one shared observation sequence
in `runs/model_D.txt`).

Model G, counts of takeovers. "Safe" counts the safe takeovers, admitted or refused; the last three columns are the
safe takeovers each check admits. No check admits an unsafe takeover.

| Row | Instance | States | Takeovers | Safe | Unsafe | R1+window admits | Only inside the reserved start window | Own reservation left in the account |
|---|---|---|---|---|---|---|---|---|
| G1 | K=1, handover of UE0 | 14,726 | 339 | 256 | 83 | 256 | 158 | 13 |
| G4 | K=1, the handover confirms a tick later than a dedicated refresh (B_H=3) | 13,979 | 339 | 177 | 162 | 177 | 79 | 13 |
| G2 | K=2, handovers of UE0 and UE1 | 340,633 | 4,614 | 3,886 | 728 | 3,856 | 2,844 | 976 |
| G3 | K=2, C=1, handovers of UE0 and UE1 | 250,726 | 2,946 | 2,125 | 821 | 2,083 | 1,530 | 378 |

With K=1 the R1 check admits every safe takeover and refuses every unsafe one. With K=2 it refuses 30 (G2) and 42
(G3) safe takeovers: it counts another refresh's reservation for every start that refresh could make in its start
window, although the refresh makes only one.
