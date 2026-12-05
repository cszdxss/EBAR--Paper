# A refresh that fails before authorization leaves the NH and the UE free

20 runs (plan lines 687-706 of `testbed/oai/plans/plan.tsv`, ten rounds, alternating). Times in ms after o; median (range). Written by `analysis/armfail_summary.py`.

## ARMFAIL_REOFFER

Runs: 10.

**Outcome classes**

- failed before authorization (armed_past_due_jitter), collected; UE2's handover booked and released; second offer of the same material accepted; key confirmed by the dedicated refresh by d: 10

**Ordered event chain**

1. (10 runs) PREPARED → ARMED → TEST_DISPATCH_HELD → OBLIGATION_FAILED → UNAUTHORIZED_FAILURE_COLLECTED → ORDINARY_BOOKED → ORDINARY_RELEASED → PREPARED → ARMED → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED

**Times and facts** (ms after o)

| Quantity | Value |
|---|---|
| switches as the label says | 10 of 10 |
| planned start S | 900.0 |
| dispatch held (TEST_DISPATCH_HELD) | 902.8 (900.7–905.0) |
| failure of the first task (OBLIGATION_FAILED) | 922.8 (920.7–924.9) |
| failure minus S | 22.8 (20.7–24.9) |
| failure condition | armed_past_due_jitter: 10 |
| an authorization before the failure | 0 of 10 |
| record collected (UNAUTHORIZED_FAILURE_COLLECTED) | 922.8 (920.8–924.9) |
| collected minus the failure | 0.0 (0.0–0.1) |
| UE2's handover request: answer/reason | ORDINARY_BOOKED/admitted: 10 |
| UE2's handover request: answered at | 1001.2 (1000.7–1002.4) |
| UE2's handover released (ORDINARY_RELEASED) | 1296.7 (1254.4–1342.8) |
| second offer: PREPARED records after the failure (count per run) | 1: 10 |
| second offer: prepared at | 1302.3 (1301.5–1344.6) |
| second offer: a new operation | 10 of 10 |
| second offer: the same material (generation, NCC, o, d) | 10 of 10 |
| second offer: PREPARED code | 0: 10 |
| second offer: answer (code) | ARMED (0): 10 |
| second offer: answered at | 1305.2 (1304.1–1348.9) |
| second offer: planned start | 1400.0 |
| second offer: dedicated refresh authorized | 1403.4 (1401.0–1405.2) |
| key confirmed (KEY_CONFIRMED of the second offer) | 1636.3 (1537.3–1736.4) |
| key confirmed by d | 10 of 10 |
| executor of the key | dedicated refresh: 10 |
| permit returned, record | 1637.6 (1538.6–1737.2); SAMECELL_RESOURCES_RETIRED: 10 |
| NH taken at our CU (records per run) | 1: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| pairs stored with the material (PCI) | 2: 10 |
| the failed record still listed at the end of the run (EBAR_V76_RECORD phase=4) | 0 of 10 |
| UE2's context removed at our CU during the run | 0 of 10 |

Key tags: UE2's ciphering key tag after the procedure equals the one given to our CU-UP: 10 of 10 runs with a confirmed key; UE2 changed its PDCP key after o in 10 of 10 runs.

Cross-check against result.json: no difference.

## ARMFAIL_REOFFER_CTRL

Runs: 10.

**Outcome classes**

- failed before authorization (armed_past_due_jitter), record kept; UE2's handover refused (material_locked); second offer INSTALL_REJECTED; no key: 10

**Ordered event chain**

1. (10 runs) PREPARED → ARMED → TEST_DISPATCH_HELD → OBLIGATION_FAILED → ORDINARY_REFUSED → PREPARED → INSTALL_REJECTED

**Times and facts** (ms after o)

| Quantity | Value |
|---|---|
| switches as the label says | 10 of 10 |
| planned start S | 900.0 |
| dispatch held (TEST_DISPATCH_HELD) | 900.9 (900.2–903.1) |
| failure of the first task (OBLIGATION_FAILED) | 921.2 (920.3–923.2) |
| failure minus S | 21.2 (20.3–23.2) |
| failure condition | armed_past_due_jitter: 10 |
| an authorization before the failure | 0 of 10 |
| UE2's handover request: answer/reason | ORDINARY_REFUSED/material_locked: 10 |
| UE2's handover request: answered at | 1001.3 (1000.8–1002.1) |
| second offer: PREPARED records after the failure (count per run) | 1: 10 |
| second offer: prepared at | 1302.0 (1301.5–1303.3) |
| second offer: a new operation | 0 of 10 |
| second offer: the same material (generation, NCC, o, d) | 10 of 10 |
| second offer: PREPARED code | 1: 10 |
| second offer: answer (code) | INSTALL_REJECTED (6): 10 |
| second offer: answered at | 1305.2 (1303.6–1307.3) |
| key confirmed by d | 0 of 10 |
| executor of the key | None: 10 |
| permit returned, record | -; None: 10 |
| NH taken at our CU (records per run) | 0: 10 |
| UE2's derivations from the arrival's NH | 0: 10 |
| pairs stored with the material (PCI) | none: 10 |
| the failed record still listed at the end of the run (EBAR_V76_RECORD phase=4) | 10 of 10 |
| UE2's context removed at our CU during the run | 0 of 10 |

Key tags: UE2's ciphering key tag after the procedure equals the one given to our CU-UP: 0 of 0 runs with a confirmed key; UE2 changed its PDCP key after o in 0 of 10 runs.

Cross-check against result.json: no difference.

## The control: what bars what

| Quantity | Control (ARMED_FAILURE_FREE=0) | Evaluated build | Records |
|---|---|---|---|
| the failed record collected | 0 of 10 | 10 of 10 | UNAUTHORIZED_FAILURE_COLLECTED |
| UE2's own handover admitted | 0 of 10 | 10 of 10 | ORDINARY_BOOKED / ORDINARY_REFUSED reason=material_locked of UE2 |
| second offer of the same material accepted | 0 of 10 | 10 of 10 | PREPARED (code 1 and the failed operation in the control), then ARMED / INSTALL_REJECTED |
| the NH used (taken for a refresh) | 0 of 10 | 10 of 10 | EBAR-H1 FRESH_NH_TAKEN |
| key confirmed by d | 0 of 10 | 10 of 10 | KEY_CONFIRMED |
| UE2 derives one key from the NH | 0 of 10 | 10 of 10 | UE2 KEYDERIV |
| the failed record still listed at the end | 10 of 10 | 0 of 10 | EBAR_V76_RECORD phase=4 |
