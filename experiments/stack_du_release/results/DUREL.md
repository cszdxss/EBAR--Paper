# DUREL: a UE context the DU removed on its own

10 runs (plan lines 607-616 of `testbed/oai/plans/plan.tsv`). UE1's part in ms after UE1's booking, UE2's part in ms after o; median (range). Written by `analysis/durel_summary.py`.

## Outcome classes

- as designed: DU removed UE1's context on its own; the CU's later Release Command answered for an unknown context, nothing removed; UE1's claim settled; UE2's key confirmed by d: 10

## UE2's chain

1. (10 runs) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → ORDINARY_HO_RIDE → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → RELEASE_REQUESTED → RESOURCE_RELEASED

## Times

| Quantity | Value |
|---|---|
| UE1's booking, before o | 1296.6 (1255.0–1317.5) |
| DU: the removal command received (UL_FAILURE_DROP), after the booking | 301.9 (301.2–304.1) |
| DU: UE1's context removed on its own (CLEANUP_COMPLETE ul_failure_self_release) | 303.1 (302.2–304.8) |
| DU: UE Context Release Request sent to the CU between its removal and the command | 0: 10 |
| CU: UE1's booking timed out (ORDINARY_TIMEOUT) | 802.4 (801.2–805.3) |
| CU: time-out reason | no_release_evidence: 10 |
| CU: Release Command for UE1's context at this DU transmitted (tracked) | 802.7 (801.4–805.6) |
| DU: the command received (REL_CMD_RECEIVED), context known | 803.0 (801.8–805.8); context_known 0: 10 |
| DU: answered for an unknown context (REL_UNKNOWN_UE_ECHO), Release Complete enqueued | 803.0 (801.9–805.9); enqueued 1: 10 |
| DU: anything removed at the command (100 ms after it) | 0 of 10 |
| CU: release evidence routed (tracked), branch | 803.9 (802.5–807.3); ordinary_release: 10 |
| CU: the release of the handover's target context waited for (ORDINARY_RELEASE_DEFERRED) | 803.9 (802.5–807.3) |
| CU: ORDINARY_RELEASED, reason | 804.9 (802.9–811.1); release_complete_late: 10 |
| CU: UE1's claim settled (HOLDING_SETTLED) | 804.9 (802.9–811.2) |
| CU: settled minus the command's arrival at the DU | 2.0 (1.1–6.2) |
| CU: UE1's context removed | 806.3 (804.4–811.3) |
| the stale RNTI given to another UE at that DU between the removal and the command | 0: 10 |
| UE2 arrives with UE1's former CU UE number | 10 of 10 |
| UE2: authorization (ms after o) | 851.3 (850.8–853.0) |
| UE2: executor of the key | F1 handover: 10 |
| UE2: key confirmed (ms after o) | 1139.8 (1094.3–1154.7) |
| UE2: key confirmed by d | 10 of 10 |
| UE2: permit returned (ms after o), record | 1141.4 (1095.5–1155.6); RESOURCE_RELEASED: 10 |
| UE2: derivations from the arrival's NH | 1: 10 |

Key tags: UE2's ciphering key tag after the procedure equals the one given to our CU-UP in 10 of 10 runs.

Cross-check against result.json: no difference.
Driver's record (`du_drop` in result.json) agrees: command after the DU's own removal in 10 of 10, nothing removed at the command in 10 of 10, CU settled in 10 of 10.
