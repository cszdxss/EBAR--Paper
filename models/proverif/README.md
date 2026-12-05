# ProVerif models

ProVerif 2.05 models under a Dolev–Yao attacker that can delay, reorder, drop, replay and inject messages. The eight
models in this directory check key separation, settlement agreement of the dedicated intra-cell exchange, and key
confirmation. The twelve models in `handover_settlement/` check settlement of the consuming handover when the
gNB-CU UE F1AP identifier is reused. Every property has a must-fail control.

## Key separation, intra-cell settlement, key confirmation

```
sh run.sh                                   # proverif on PATH
PROVERIF=/path/to/proverif sh run.sh
```

`run.sh` runs the eight models and writes `results/<model>.log` (full output with attack traces),
`results/RESULTS.txt` (the `RESULT` lines) and `results/CHECK.txt` (each result against `EXPECTED.txt`). It exits
with 0 when every result matches. Takes about a second. It overwrites `results/`, so run a copy to keep the stored
files.

### Modelling choices

- Key derivation functions are free functions (`kdf_nh`, `kdf_gnb` for TS 33.501 Annex A.10 and A.11); cell
  parameters are public. In `keysep.pv` the attacker also holds the previous source's key and NH material.
- The attribution models follow the dedicated intra-cell refresh in F1AP's message format: three UE Context
  Modification exchanges. Step 1 prepares, step 2 delivers the command, step 3 retires the synchronization after the
  Complete. The DU forwards the Complete in an UL RRC Message Transfer. Only the step-3 response settles the
  holding. A response carries its procedure code and the UE's two F1AP identifiers and nothing that names its
  request (TS 38.473 clause 9.2.2); the identifiers are public constants shared by every procedure. The CU's F1 task
  records the R2 tag by position and never sends it; the procedure identity appears only in events.
- F1-C protection: TS 33.501 requires the gNB-CU and gNB-DU to support confidentiality, integrity and replay
  protection on F1-C (clause 5.3.9) and leaves their use to the operator (clause 9.8.2, NOTE 2).
  `attribution_R2_protected.pv` has integrity and replay protection with in-sequence delivery: each DU-to-CU
  message carries a sequence number under a MAC with the association key, and the CU accepts only the next number.
  `attribution_R2_noreplay.pv` keeps the MAC and drops the number; `attribution_R2_unprotected.pv` makes the key
  public. CU-to-DU requests are not authenticated in these four models.
- The F1 task queues every message it receives to the RRC thread with the tag of the request outstanding when it
  arrived. The queue is asynchronous, so the RRC thread may take the Complete before the command acknowledgement.
  With R2 only a response tagged step 3 settles; `attribution_noR2_protected.pv` reads a response by the UE's
  current phase instead.
- The Complete is integrity-protected under the new key and verified as in `confirm_fresh.pv`. COUNT is not
  modelled. `confirm_reused.pv` relies on PDCP re-establishment restarting SRB COUNTs at 0 (TS 38.323
  clause 5.1.2), so a reused key repeats the MAC-I input of the first Complete.
- The four attribution models set `preciseActions`. Without it ProVerif reports "cannot be proved" for the two
  controls without protection or without replay protection, because it cannot reconstruct their traces.

The consuming handover is modelled in `handover_settlement/`. The R2 tag is the step; each procedure has its own
queue.

### Results

From `results/RESULTS.txt`.

| Model | Question | Query | Result |
|---|---|---|---|
| `keysep.pv` | Dedicated intra-cell refresh, key derived vertically from the fresh NH: is it secret? | `not attacker(m_dedicated[])` | true (secret) |
| | Consuming intra-CU handover, vertical from the fresh NH | `not attacker(m_consuming[])` | true (secret) |
| | Target keeps the key the source computed | `not attacker(m_retained[])` | false (leaked) |
| | Consuming handover derived horizontally from that key | `not attacker(m_horizontal[])` | false (leaked) |
| | Consuming handover keyed from an NH the source already held | `not attacker(m_stale[])` | false (leaked) |
| `attribution_R2_protected.pv` | Is settlement reachable? | `not event(CUsettles(x))` | false (reachable) |
| | Does every settlement follow a distinct DU release of the same procedure? R2, integrity and replay protection | `inj-event(CUsettles(x)) ==> inj-event(DUreleased(x))` | true |
| `attribution_R2_noreplay.pv` | Same, integrity without replay protection | injective; non-injective | false; false |
| `attribution_R2_unprotected.pv` | Same, F1-C unprotected | injective; non-injective | false; false |
| `attribution_noR2_protected.pv` | Same, integrity and replay protection, R2 removed | injective; non-injective | false; false |
| `confirm_fresh.pv` | Does every key confirmation follow a distinct application of that key by the UE? | `inj-event(CUconfirms(k_2)) ==> inj-event(UEapplied(k_2))` | true |
| `confirm_known.pv` | Same, the attacker knows the key | injective; non-injective | false; false |
| `confirm_reused.pv` | Same, two attempts share one key (the accepted NH derived twice toward one cell) | injective; non-injective | false; true |

Attack traces of the failing variants (in the logs):

- `attribution_R2_noreplay`: a step-1 response recorded in another procedure of the same UE is replayed after the
  step-3 request, is attributed to step 3 by position and settles the holding; the DU never released.
- `attribution_R2_unprotected`: the attacker forges the step-3 response.
- `attribution_noR2_protected`: no accepted message is forged or replayed. The RRC thread takes the Complete before
  the queued command acknowledgement and then takes the acknowledgement as the final response (in the logged trace
  the DU takes its second request before the CU sends it, which unauthenticated requests allow).
- `confirm_known`: the attacker forges the Complete.
- `confirm_reused`: the Complete of the first attempt is accepted again in the second.

## `handover_settlement/`: the consuming handover and reuse of the CU UE identifier

When the CU settles the holding of the consuming handover on the source DU's UE Context Release Complete, has the
DU released the source context that this procedure's Release Command addressed, and did that context belong to the
same UE context? And does this still hold when the gNB-CU UE F1AP identifier is reused?

### What is modelled

- Parties: the CU (one serialized owner thread), the source DU (DU A, association A), in two-DU models a second DU
  (DU B, association B), and the attacker, which schedules every CU step, DU step and delivery. Wherever more than
  one thing can happen next, the attacker sends a selector and the process branches on it.
- Scenario:
  1. UE context C1 has its source DU context on A (DU UE identifier `du1`) and an open holding for its consuming
     handover P1. The CU sends the Release Command for that context and opens an entry (C1, P1, A, CU UE
     identifier, `du1`).
  2. The CU retires C1. C2 is created and receives C1's gNB-CU UE F1AP identifier (one constant `cuid` for both).
  3. C2's DU context is set up on DU A (same-DU models) or DU B (two-DU models). DU A may give it `du1` once C1's
     context is released; DU B may give it `du1` at any time.
  4. C2 is dispatched on its consuming handover P2; the CU sends the Release Command for C2's source context and
     opens its entry.
- DU: on an authentic Release Command it releases the context with that DU UE identifier and sends a Release
  Complete. For an unknown identifier it returns a Complete that echoes the identifiers and releases nothing, as
  the patched OpenAirInterface DU does.
- The owner of a DU context (C1 or C2) is a model-only label carried under the MAC, so that the queries can name the
  true origin of a message; no participant compares it. C1 and C2 stand for the CU's local UE-context nonces, which
  the CU stores in its entries and never sends.
- Every message carries a sequence number under the association MAC, and the receiver accepts only the next number
  of its stream (integrity, replay protection, SCTP in-order delivery). "One ordered stream per association": all
  UE-associated messages of the association share one sequence. "Per-UE stream": C1's and C2's messages have their
  own sequences and can overtake each other. CU-to-DU messages are authenticated and replay-protected as well.
- Exactly two UE contexts, one consuming handover each, at most two DUs, one command per DU context. `gen.py`
  unrolls the CU and the DUs into process trees; `preciseActions` is set.
- The attacker chooses when the CU sends the source Release Command. The release-request models allow one Release
  Request, for C1's source context.

### Queries

- `Q0`: `Settled(C1,P1)` and `Settled(C2,P2)` are reachable. `Q5`: the reuse case is reachable,
  `not (DuAlloc(du1) && Settled(C2,P2))` is false.
- `Q1`, injective: `inj-event(Settled(c,p)) ==> (inj-event(Commanded(c,p,e,cu,du)) && inj-event(DuReleased(e,cu,du,c)))`,
  every settlement of c's procedure p follows p's own Release Command for (e, cu, du) and a distinct DU release of
  that context owned by c.
- `Q2`: the same, non-injective.
- `Q3`: `event(SettledOn(c,p,g)) ==> c = g`, the Complete that settles c's holding was sent for a DU context of c.
- `Q4` (release-request models): `event(CuReleaseOnRequest(c)) ==> event(DuRequested(e,cu,du,c))`, a UE context
  released on a Release Request is the one whose DU context sent it. Both models also query
  `event(CuReleaseOnRequest(cc))`, which is false (reachable).
- `reset_ack.pv`, `settle_at_f1_setup.pv`: `inj-event(Settled(c,p)) ==> inj-event(DuReleased(e,cu,du,c))`.

### Running

```
cd handover_settlement
python3 -I gen.py                            # writes every model except reset_ack.pv and settle_at_f1_setup.pv
PROVERIF=/path/to/proverif bash run.sh [model ...]
```

`gen.py` writes the models next to itself. `run.sh` (the one in `handover_settlement/`) runs the given models, or
every `.pv` file there in name order, with a 3000 s time-out per model. It writes `<model>.log` and `<model>.time`
into `OUTDIR` (default `results/`, beside the stored files) and prints the wall time and the `RESULT` lines of each
model. Stored: each log compressed (`results/<model>.log.gz`, content as written by ProVerif; the attack trace of
every false query is at the end of that query's section) and `results/RESULTS.txt`, the printed output of a run over
every model in the order of the table below:

```
bash run.sh entry_two_du entry_same_du entry_same_du_per_ue_stream entry_oldest_first_same_du_per_ue_stream \
  ids_only_two_du number_only_two_du ids_only_same_du entry_same_du_no_replay_protection \
  entry_same_du_release_request entry_same_du_release_request_assoc_only reset_ack settle_at_f1_setup \
  > results/RESULTS.txt
```

### Results

"true" = proved; "false" = ProVerif found and reconstructed an attack trace.

| Model | CU rule / F1-C | Q0 (C1 / C2) | Q1 | Q2 | Q3 | Q4 | Q5 reuse reached | Wall time |
|---|---|---|---|---|---|---|---|---|
| `entry_two_du` | entry per command, bound to the context object, association and both identifiers checked, accepted once; one ordered stream per association; C2 on DU B, which may also use `du1` | reached / reached | true | true | true | – | yes | 1.4 s |
| `entry_same_du` | same rule; C2 on DU A, which reuses `du1` after releasing C1's context | reached / reached | true | true | true | – | yes | 1.4 s |
| `entry_same_du_per_ue_stream` | same rule; C1 and C2 on separate ordered streams of association A; when two open entries collide, either may be chosen | reached / reached | false | false | false | – | yes | 4.2 s |
| `entry_oldest_first_same_du_per_ue_stream` | as above, a collision settles the oldest open entry | reached / reached | true | true | false | – | yes | 4.2 s |
| `ids_only_two_du` | holdings matched by (CU UE identifier, DU UE identifier) alone: no entry, no binding to the context object, no association check | reached / reached | false | false | false | – | yes | 3.8 s |
| `number_only_two_du` | holding of the UE that holds the CU UE identifier now | reached / reached | false | false | false | – | yes | 1.0 s |
| `ids_only_same_du` | identifiers alone, both contexts on one ordered stream of one association | reached / reached | true | true | true | – | yes | 1.8 s |
| `entry_same_du_no_replay_protection` | entry per command, F1-C integrity only (no sequence numbers; at most 4 CU receptions and 3 DU inputs per association) | reached / reached | false | false | false | – | yes | 455.4 s |
| `entry_same_du_release_request` | `entry_same_du`, the CU may hold C1's command back, and the DU may send a late Release Request for C1's context; the request is accepted only for a DU UE identifier the current holder has on that association | reached / reached | true | true | true | true | yes | 482.3 s |
| `entry_same_du_release_request_assoc_only` | as above, the request is accepted if it came from the current holder's DU association, DU UE identifier unchecked | reached / reached | true | true | true | false | yes | 170.2 s |
| `reset_ack` | C1's claim settled on a Reset Acknowledge (fresh transaction identifier) on the DU's new association; the DU keeps its contexts across the failure | reached (on the acknowledgement) | true | – | – | – | – | 0.1 s |
| `settle_at_f1_setup` | control: settled at the F1 Setup of the new association | reached | false | false | – | – | – | 0.1 s |

Attack traces in words:

- `number_only_two_du`: the CU sends C1's Release Command, retires C1, and C2 gets the number on DU B and is
  dispatched. DU A releases C1's context and sends its Complete, which the attacker delays. The CU looks up the UE
  that holds the number now, C2, and settles C2's holding while C2's source context is live.
- `ids_only_two_du`: as above, and DU B gives C2 the DU UE identifier `du1` as well; C1's delayed Complete matches
  C2's holding by both identifiers. No message is forged or replayed.
- `entry_same_du_per_ue_stream`: DU A releases C1's context, sends its Complete on C1's stream and gives `du1` to
  C2. On C2's stream the Setup Response overtakes C1's Complete; the CU dispatches C2 and sends C2's Release Command,
  so two open entries carry (A, `cuid`, `du1`). C1's Complete settles C2's holding before C2's context is released.
  With oldest-first selection every holding still settles only after its own context is gone (Q1 true), but C2's
  Complete can overtake C1's and settle C1's entry (Q3 false).
- `entry_same_du_no_replay_protection`: the attacker replays C1's Release Command to DU A, which has already
  released that context and answers with an echo Complete that releases nothing; the CU settles C1 on it. After C2
  has received `du1` and its Release Command is sent, the attacker delivers the echo again and the CU settles C2's
  holding, although the DU never released C2's context.
- `entry_same_du_release_request_assoc_only`: before DU A processes C1's Release Command, it sends a Release Request
  for C1's context (`cuid`, `du1`). The handler finds the holder of the number, C2, sees that the request came from
  C2's DU, and releases C2. Settlement is unaffected (Q1 true); the wrong release concerns the UE, not the account.
- `settle_at_f1_setup`: association A fails while DU A still holds C1's context; the CU settles C1's claim at the
  DU's F1 Setup on the new association, before the Reset has made the DU release the context.

The proved results (`entry_two_du`, `entry_same_du`, `entry_same_du_release_request`, `reset_ack`) assume:

- F1-C integrity and replay protection in both directions;
- one ordered stream per association for the UE-associated messages of successive holders of a number (here the same
  as a CU that never has two open entries with the same association and identifiers);
- one Release Command per DU context;
- an entry per command that names the association.

In `ids_only_same_du` (both identifiers, one ordered stream on a single association) the order of the stream alone
prevents the collision, so settlement there does not need the binding to the context object; the handling of the
Release Request does.

`../proverif_release_attribution/` asks the same question with no order between the messages of different UE
contexts and, in most models, for any number of UE contexts. It models the CU's release table and three rules on the
CU UE identifier.
