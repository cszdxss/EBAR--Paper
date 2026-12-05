# ProVerif models of Release Complete attribution without order between UE contexts

The CU returns the permit of a handover only when a UE Context Release Complete has been attributed for every DU
context of the procedure. These models ask whether a Release Complete that the CU accepts for an entry was sent for
the DU context that the entry's Release Command addressed, and whether that context belonged to the same UE context.
The UE-associated messages of different UE contexts have no order between them. Most models have an unbounded number
of UE contexts and F1 associations. The models cover the CU's release table (`nr_ebar_release_state.h`) as the
evaluated build uses it and, for comparison, three rules on the CU UE identifier. The `du_drop_*` models add a DU
that removes a context on its own and matches a Release Command by both F1AP identifiers (last section).

Related: `../proverif/handover_settlement/` (exactly two UE contexts) and
`../spin_release_attribution/` (the CU's registry code with bounded queues).

## What is modelled

- Parties: the CU, the DU (DU A; in one model also DU B on a second association) and the adversary. The adversary
  schedules every CU step, DU step and delivery and may delay, drop and reorder any message.
- Messages: UE Context Setup Request and Response, UE Context Release Command and Complete. Each carries the
  association's epoch, the gNB-CU UE F1AP identifier and the gNB-DU UE F1AP identifier, all public. F1-C has
  integrity (a MAC under the association key) and replay protection: in the two-context models a sequence number per
  stream, in the other models each authentic message accepted at most once on each side (ProVerif restrictions on
  `CuAccept` and `DuAccept`). The owner of a DU context is a ghost field under the MAC that only the queries read.
- Order: none between UE contexts, except in the `*_one_stream` models. In the two-context models (`two_ctx_*`,
  `table_*two_ctx*`) each UE context has its own ordered stream (`per_ue_stream`); the `one_stream` models put both
  on one ordered stream of the association, for comparison. The other models have no streams; within one UE context
  the messages are causally ordered (the Setup Response before the Release Command, the Complete after it).
- DU (all models except `du_drop_*`): looks a context up by its DU UE identifier only. A known context is released
  and answered with a Release Complete carrying the CU UE identifier the DU stored. For an unknown identifier the DU
  answers with a Complete that echoes the command's identifiers and releases nothing (two-context models, and once in
  each gap between two holders in the `table_*holders*` models). The DU gives a DU UE identifier to a new context
  only after it has released the previous holder, and may do so at once; in `unbounded_fresh_cu_id`,
  `unbounded_any_cu_id` and `unbounded_chain_cu_id_after_complete` it may reuse an identifier at any time.
- Two-context scenario (as in `../proverif/handover_settlement/`): UE context C1 has its source DU context `du1` on
  DU A and an open holding for its handover P1. The CU sends C1's Release Command, retires C1, sets up C2's DU
  context, dispatches C2's handover P2 and sends C2's Release Command.
- Unbounded models: every association runs an unbounded number of slots. A slot is one identifier held by successive
  UE contexts. In `holders<N>` models the N successive holders run in one process, so the order of a slot's own
  events is exact; waits between parallel branches are signals on private channels.

### The CU's release table (`table_*`)

The key of an entry is (association, epoch, gNB-DU UE F1AP identifier); the CU UE identifier is not part of it. The
CU sends no Release Command for a key while a command for that key is outstanding; the command waits. A Release
Complete is matched by association, epoch and DU UE identifier to the outstanding entry of that key, whatever CU UE
identifier it carries. An outstanding command does not expire. In the two-context models C2 receives C1's CU UE
identifier; in the `table_*holders*` models each holder has its own CU UE identifier, which the table never reads.

`table_expiry_*` give outstanding commands an expiry, as the build's switch `OAI_EBAR_RS_AGEING=1` does. The
adversary decides when a command has expired. `replaced`: the expired entry never matches again and the next holder's
command for the key is sent with a new entry. `resent`: the expired command is sent once more under the same entry,
and the DU answers both copies. `table_expiry_resent_holders2_ue_order` adds a ghost stream index so that each UE
context's Completes arrive in order. The generators `gen_table_bounded.py` and `gen_table_holders.py` name the three
cases `noage` (`table_*` without expiry), `orphan` (`table_expiry_replaced_*`) and `resend` (`table_expiry_resent_*`).

### Rules on the CU UE identifier (`two_ctx_*`, `unbounded_*`, `holders*`)

The CU opens an entry per Release Command with (association, CU UE identifier, DU UE identifier) and settles it on a
Complete with the same three values. Rules: `fresh_cu_id` (no two UE contexts of one epoch receive the same CU UE
identifier), `wait_on_key` (no command while one with the same three values is outstanding), `cu_id_after_complete`
(a CU UE identifier is reused only after its previous holder's Complete). Controls: `two_ctx_entry_only` (none of the
rules), `unbounded_any_cu_id`, `*_cu_id_after_retirement` (reuse once the previous holder's command has been sent).
`unbounded_chain_*` chain the holders by tokens on private channels; `*_no_precise_actions` have `preciseActions` off.

## Queries

- Settlement reachable (R-settle; R-settle C2 for C2): `not event(Settled(..))`, for C1 and C2 in the two-context
  models.
- Reuse reached (R-reuse): in the two-context models `DuAlloc(du1) && Settled(C2,P2)` (C2's DU context took `du1`
  and C2's holding settled); elsewhere a DU UE identifier freed by one DU context was taken by another whose holding
  settled. In the `*holders*` models also the settlement of the last holder (R-last, `SettledLast`).
- Q1, injective agreement: `inj-event(Settled(c,p)) ==> inj-event(Commanded(c,p,e,u,d)) && inj-event(DuReleased(e,u,d,c))`,
  every settlement of c's procedure p follows p's own Release Command for (e, u, d) and a distinct DU release of that
  context owned by c.
- Q2: the same, non-injective.
- Q3: `event(SettledOn(c,p,g)) ==> c = g`, the Complete that settles c's holding was sent for a DU context of c.

For the reachability queries ProVerif's "false" means reachable. For Q1 to Q3 "false" means that ProVerif
reconstructed an attack trace, which is at the end of that query's section in the log.

## Running

```
PROVERIF=/path/to/proverif bash run.sh [model ...]     # default: every .pv here
PROVERIF=/path/to/proverif bash run.sh --gen table_expiry_resent_two_ctx_per_ue_stream
python3 -I gen_table_bounded.py [-o DIR]               # each generator writes its models here or into DIR
```

`run.sh` needs bash. It runs each model under a time-out (`TIMEOUT`, default 1200 s; `TIMEOUTS.txt` gives
`ctrl_du_drop_no_held_check_holders3` 7200 s) and a virtual-memory limit (`MEMLIMIT_KB`, default 6 GiB). It writes
`<model>.log` and `<model>.time` into `OUTDIR` (default `results/`, beside the stored logs), compares the model's
RESULT lines with `EXPECTED.txt`, writes `OUTDIR/CHECK.txt`, and exits with 0 when every model matches.

`--gen` first runs the seven generators without `-o`, so they write into this directory. Each generator writes its
stored `.pv` files again exactly as they are here. `table_expiry_resent_two_ctx_per_ue_stream.pv` (about 34 MB) is
not stored; `gen_table_bounded.py` writes it. `unbounded_fresh_cu_id`, `unbounded_any_cu_id` and
`unbounded_cu_id_after_retirement` are written by hand. `gen_rules_bounded.py` loads
`../proverif/handover_settlement/gen.py` and overrides only the parts a rule changes; `gen_du_drop_two_ctx.py` loads
`gen_table_bounded.py`.

Run times on one core: the 20 models of the release table and the CU rules that have a result take about 30
minutes together, the longest about 7 minutes. The eight `du_drop_*` and `ctrl_du_drop_*` models take about 90
minutes, the longest (`ctrl_du_drop_no_held_check_holders3`) about 66 minutes. A run of every model also starts the
eight models without a complete result (listed below the results table), which end at the memory limit or at the
time-out.

`results/` keeps the log of every model compressed (`<model>.log.gz`, content as written by ProVerif) and
`RESULTS.txt`. For every model, in the order of `EXPECTED.txt`, `RESULTS.txt` gives the `<model>.time` line of the
stored run (exit status and wall time; "no time record" for `unbounded_chain_cu_id_after_retirement` and
`table_expiry_resent_holders3`) and its RESULT lines. `run.sh` prints the `.time` lines and the comparison, not this
file. The stored runs used one CPU core, the time-outs above and a 6 GiB virtual-memory limit.

## Results

From `results/RESULTS.txt`. "reached" = the reachability query is false; "true" = proved; "false" = attack trace
reconstructed. Only the rows marked "one stream" have an order between UE contexts.

| Model | CU rule | UE contexts, order | Settlement | Reuse | Last holder | Q1 | Q2 | Q3 | Wall time |
|---|---|---|---|---|---|---|---|---|---|
| `table_two_ctx_per_ue_stream` | release table | 2, stream per UE | reached / reached | reached | | true | true | true | 13.4 s |
| `table_two_ctx_one_stream` | release table | 2, one stream | reached / reached | reached | | true | true | true | 4.9 s |
| `table_holders3` | release table | 3 holders per DU UE identifier, unbounded | reached | reached | reached | true | true | true | 26.0 s |
| `table_holders4` | release table | 4 holders per DU UE identifier, unbounded | reached | reached | reached | true | true | true | 349.5 s |
| `table_expiry_replaced_two_ctx_per_ue_stream` | table with expiry, replaced | 2, stream per UE | reached / reached | reached | | false | false | false | 11.4 s |
| `table_expiry_replaced_two_ctx_one_stream` | table with expiry, replaced | 2, one stream | reached / reached | reached | | true | true | true | 2.6 s |
| `table_expiry_replaced_holders3` | table with expiry, replaced | 3 holders, unbounded | reached | reached | reached | false | false | false | 157.0 s |
| `table_expiry_resent_holders2` | table with expiry, resent | 2 holders, unbounded | reached | reached | reached | false | false | false | 183.6 s |
| `table_expiry_resent_holders2_ue_order` | table with expiry, resent | 2 holders, each UE's Completes in order | reached | reached | reached | false | false | false | 412.1 s |
| `table_expiry_resent_two_ctx_one_stream` | table with expiry, resent | 2, one stream | reached / reached | not decided | | true | true | not decided at 1200 s | 1200.1 s (time-out) |
| `two_ctx_entry_only` | control | 2, stream per UE | reached / reached | reached | | false | false | false | 5.6 s |
| `two_ctx_fresh_cu_id` | `fresh_cu_id` | 2, stream per UE | reached / reached | reached | | true | true | true | 4.8 s |
| `two_ctx_fresh_cu_id_two_du` | `fresh_cu_id`, C2 on DU B | 2, stream per UE | reached / reached | reached | | true | true | true | 2.0 s |
| `two_ctx_wait_on_key` | `wait_on_key` | 2, stream per UE | reached / reached | reached | | true | true | true | 4.6 s |
| `two_ctx_cu_id_after_complete` | `cu_id_after_complete` | 2, stream per UE | reached / reached | reached | | true | true | true | 0.8 s |
| `unbounded_fresh_cu_id` | `fresh_cu_id`, DU reuses identifiers at any time | unbounded | reached | reached | | true | true | true | 0.2 s |
| `unbounded_any_cu_id` | control | unbounded | reached | reached | | false | false | false | 0.5 s |
| `unbounded_cu_id_after_retirement` | control, 2 holders per CU UE identifier | unbounded | reached | reached | | false | false | false | 1.6 s |
| `holders3_wait_on_key` | `wait_on_key` | 3 holders per CU UE identifier, unbounded | reached | reached | reached | true | true | true | 356.7 s |
| `holders3_cu_id_after_retirement` | control | 3 holders, unbounded | reached | reached | reached | false | false | false | 251.9 s |
| `holders2_cu_id_after_complete` | `cu_id_after_complete` | 2 holders, unbounded | reached | cannot be proved | cannot be proved | true | true | true | 20.8 s |

Eight models have no complete result (`results/RESULTS.txt`): `table_expiry_resent_two_ctx_one_stream` reaches
the 1200 s time-out after four results (in the table above); `holders3_cu_id_after_complete` (and its
`_no_precise_actions` version), `holders3_cu_id_after_retirement_no_precise_actions`, `table_expiry_resent_holders3`,
`table_expiry_resent_two_ctx_per_ue_stream` and `unbounded_chain_*` end at the memory limit or before a result.

Attack traces in words (no message is forged or replayed in any of them):

- `table_expiry_replaced_*`: C1's Complete is delayed; the DU gives `du1` to C2, and C2's Setup Response overtakes
  C1's Complete. C1's entry has expired, C2's command opens a new entry for the key, and C1's Complete settles C2's
  holding before C2's context is released. With one ordered stream C1's Complete arrives before C2's Setup Response
  and the trace disappears.
- `table_expiry_resent_*`: C1's command is sent twice. The DU releases C1 on the first copy and gives `du1` to C2;
  the second copy, looked up by DU UE identifier, releases C2's context. That Complete overtakes C1's own and closes
  C1's entry, and C1's own Complete then settles C2's holding.
- `two_ctx_entry_only`: DU A releases C1's context and answers; C2, with the same CU UE identifier, is set up on
  `du1`, its Setup Response overtakes C1's Complete, and the CU sends C2's command. C1's Complete matches C2's entry
  and settles C2's holding before C2's source context is released. The other controls give the same trace, with the
  adversary choosing one CU UE identifier for two contexts (`unbounded_any_cu_id`) or a later holder settled by the
  previous holder's delayed Complete (`unbounded_cu_id_after_retirement`, `holders3_cu_id_after_retirement`).

## A DU that removes contexts on its own (`du_drop_*`)

The OpenAirInterface DU also removes a live context with no F1 message (after an uplink failure:
`UL_FAILURE_DROP` in `gNB_scheduler_primitives.c`) and may then give the same DU UE identifier to a new context.
The evaluated DU matches a UE Context Release Command by both F1AP identifiers. These models combine that DU with the
unchanged CU of the `table_*` models (release table without expiry; one entry per Release Command keyed by
association, epoch and DU UE identifier; one outstanding command per key; a Complete matched to the outstanding entry
of its key whatever CU UE identifier it carries).

- DU: may remove a live context on its own at any time and then reuse its DU UE identifier. A Release Command
  releases a context only if it names both the gNB-CU UE F1AP identifier that the DU stored at setup and the
  gNB-DU UE F1AP identifier. A command for a context that the DU does not hold, or that names another CU UE
  identifier, is answered with a Release Complete that repeats the command's identifiers and removes nothing
  ("not held").
- Ghost fields, read only by the queries: a Release Command carries the UE context it was sent for; a Complete
  for a removed context carries the context's owner; a "not held" answer repeats the command's ghost.
- `gen_du_drop_two_ctx.py` (loads `gen_table_bounded.py`) writes the two-context models: C2 set up on the same DU,
  per-UE streams or one ordered stream per association, and three rules for C2's CU UE identifier (C1's at once,
  another one, C1's only after C1's Complete). `gen_du_drop_holders.py` (based on `gen_table_holders.py`) writes
  the models with N successive holders of a DU UE identifier, each with its own CU UE identifier, unbounded
  associations and DU identifiers, no order between UE contexts.
- Controls: `ctrl_du_drop_no_cu_id_check_*`, the DU matches a command by its DU UE identifier alone;
  `ctrl_du_drop_no_held_check_holders3`, the DU may also answer a context's own command "not held" while it still
  holds the context.

Queries, in addition to those above:

| Name | Query | Meaning |
|---|---|---|
| R-drop | `not (DuDropped(e,u,d,cc) && Settled(cc,p))` | the claim of a context the DU removed on its own settles (false = reachable) |
| R-echo | `not event(DuEcho(..))` | a "not held" answer is sent (false = reachable) |
| Q1g, Q2g | `Settled ==> Commanded && DuGone` (injective / non-injective) | settlement follows the command and the removal of the commanded context, by the command or by the DU on its own |
| QR | `DuRemoved(gc,g) ==> gc = g` | a command removes only the context it was sent for |
| QE | `DuEcho(e,u,d,g) ==> DuGone(e,u,d,g)` | the DU answers "not held" to a command only after the commanded context is gone |

R-settle, R-reuse, R-last, Q1, Q2 and Q3 are as above. Q1 and Q2 require a release on the command, so they are false
in every model here: the DU can remove a context without one. `python3 -I tabulate_du_drop.py` prints this table from
`results/RESULTS.txt` ("-": no such query, or no result):

| Model | Scenario | DU matching | R-settle | R-settle C2 | R-reuse | R-last | R-drop | R-echo | Q1 | Q2 | Q1g | Q2g | Q3 | QR | QE | Wall time |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `du_drop_two_ctx_one_stream` | 2 contexts, C2 gets C1's CU id, one ordered stream per association | both | false | false | false | - | false | false | false | false | true | true | true | true | true | 10.9s |
| `du_drop_two_ctx_per_ue_stream` | 2 contexts, C2 gets C1's CU id, per-UE streams | both | false | false | false | - | false | false | false | false | true | true | false | false | true | 99.2s |
| `du_drop_two_ctx_fresh_cu_id_per_ue_stream` | 2 contexts, C2 gets another CU id, per-UE streams | both | false | false | false | - | false | false | false | false | true | true | true | true | true | 101.3s |
| `du_drop_two_ctx_cu_id_after_complete_per_ue_stream` | 2 contexts, C2 gets C1's CU id only after C1's Complete, per-UE streams | both | false | false | false | - | false | false | false | false | true | true | true | true | true | 14.7s |
| `du_drop_holders3` | 3 holders per DU UE id, own CU ids, unbounded, no order | both | false | - | false | false | false | false | false | false | true | true | true | true | true | 800.9s |
| `ctrl_du_drop_no_cu_id_check_two_ctx_fresh_cu_id_per_ue_stream` | as `du_drop_two_ctx_fresh_cu_id_per_ue_stream` | DU id only | false | false | false | - | false | false | false | false | true | true | false | false | true | 97.7s |
| `ctrl_du_drop_no_cu_id_check_holders3` | as `du_drop_holders3` | DU id only | false | - | false | false | false | false | false | false | true | true | false | false | true | 402.8s |
| `ctrl_du_drop_no_held_check_holders3` | as `du_drop_holders3`; the DU may answer a held context's own command "not held" | both | false | - | false | false | false | false | false | false | false | false | true | true | false | 3943.9s |


Traces in words (no message is forged or replayed):

- `du_drop_two_ctx_per_ue_stream`, QR and Q3: the CU sends C1's Release Command (CU UE identifier `cuid`, `du1`),
  retires C1 and gives `cuid` to C2; the DU removes C1's context on its own; C2's Setup Request overtakes C1's
  command and the DU gives `du1` to C2; C1's command now names both identifiers of C2's context and removes it
  (`DuRemoved(C1, C2)`), and C1's holding settles on C2's Complete. With one ordered stream per association, with
  another CU UE identifier for C2, or with C1's identifier given to C2 only after C1's Complete, Q1g, Q2g, Q3, QR and
  QE are true.
- `ctrl_du_drop_no_cu_id_check_*`: the late command of a removed context removes the next holder's context
  (`DuRemoved(C1, C2)`), and C1 settles on C2's Complete; Q1g and Q2g still hold, since every settlement follows the
  removal of the commanded context.
- `ctrl_du_drop_no_held_check_holders3`: the DU answers a held context's own command "not held" and keeps the
  context, and the CU settles the claim while the context is still at the DU (QE, Q1g, Q2g false).
