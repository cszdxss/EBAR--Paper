# An outgoing Xn handover takes the refresh over

70 runs (plan lines 617-686 of `testbed/oai/plans/plan.tsv`, ten per scenario, one per line). Times in ms after o, the instant our CU records for sending UE2's Path Switch Request; median (range) over the runs of a scenario. Planned start S = o + 1700 ms, d = o + 3100 ms. Written by `analysis/xn_takeover_summary.py`.

## XNT_TAKEN

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- taken over by the Xn handover: command dispatched, key confirmed after the other gNB's UE Context Release, settled on our DU's Release Complete: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (8 runs: XNT_TAKEN_x01_20261125T150024Z, XNT_TAKEN_x02_20261125T153325Z, XNT_TAKEN_x03_20261125T154756Z, XNT_TAKEN_x05_20261125T160329Z, XNT_TAKEN_x06r_20261125T172123Z, XNT_TAKEN_x07_20261125T162034Z, XNT_TAKEN_x09_20261125T164504Z, XNT_TAKEN_x10_20261125T165249Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-ack/rx → XN_COMMAND_DISPATCHED → Xn:handover-ack-rrc-result → Xn:sn-status-transfer/tx → Xn:ue-context-release/rx → TAKEOVER_RELEASE_WAIT → TAKEOVER_EVIDENCED → KEY_CONFIRMED → XN_SETTLEMENT_PENDING → RESOURCE_RELEASED → XN_SETTLED → MATERIAL_ENDED → CONTEXT_CLEARED
2. (2 runs: XNT_TAKEN_x04_20261125T155545Z, XNT_TAKEN_x08_20261125T162818Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → Xn:handover-request/tx → XN_HO_DISPATCHED → Xn:handover-ack/rx → XN_COMMAND_DISPATCHED → Xn:handover-ack-rrc-result → Xn:sn-status-transfer/tx → Xn:ue-context-release/rx → TAKEOVER_RELEASE_WAIT → TAKEOVER_EVIDENCED → KEY_CONFIRMED → XN_SETTLEMENT_PENDING → RESOURCE_RELEASED → XN_SETTLED → MATERIAL_ENDED → CONTEXT_CLEARED
   Same records as chain 1; only the order of XN_HO_DISPATCHED, Xn:handover-request/tx differs, logged 0.3 ms apart at most (two threads of the CU-CP).

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.3 (2.9–5.6) |
| Xn trigger(s) dequeued at our CU | 851.2 (850.9–852.9) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 851.5 (851.2–853.1) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 853.1 (852.3–856.7) |
| Handover Request Acknowledge rx | 872.1 (866.7–878.1) |
| handover command dispatched (XN_COMMAND_DISPATCHED, commit point) | 872.6 (866.9–878.2) |
| other gNB: Handover Request rx | 853.5 (852.6–857.4) |
| other gNB: UE2's RRCReconfigurationComplete | 1139.5 (1114.4–1177.1) |
| other gNB: Path Switch Request Acknowledge | 1143.0 (1118.5–1183.2) |
| other gNB: XnAP UE Context Release tx | 1143.8 (1119.3–1184.1) |
| our CU: the other gNB's XnAP UE Context Release rx | 1144.3 (1119.6–1184.6) |
| TAKEOVER_EVIDENCED (E1 Bearer Context Release Complete) | 1145.5 (1120.2–1186.7) |
| key confirmed minus the other gNB's release rx | 0.9 (0.6–2.1) |
| permit returned minus the other gNB's release rx | 3.1 (1.4–4.5) |
| permit returned at or after our DU's UE Context Release Complete for UE2  | 10 of 10 |
| re-arm branch | None: 10 |
| key confirmed (KEY_CONFIRMED) | 1145.5 (1120.2–1186.7) |
| key confirmed by d | 10 of 10 |
| executor of the confirmed key | Xn handover: 10 |
| settled: XN_SETTLED (our DU's Release Complete, attributed) | 1147.2 (1121.1–1187.9) |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 1147.2 (1121.1–1187.9) |
| permit returned, record | RESOURCE_RELEASED: 10 |
| failure condition | None: 10 |
| authorizations of the task (count per run) | 1: 10 |
| UE2's context removed at our CU | 1147.3 (1121.2–1188.1) |
| NH taken / restored at our CU (records per run) | 1/0: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,0,641280: 10 |
| pairs stored with the material (PCI per DERIVATION_PAIR_STORED) | 0: 10 |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 0: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 6594.1 (6566.2–6611.7) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 10 of 10 runs with a confirmed key (site: other gNB)
- the KgNB* our CU sent equals the key the other gNB received: 10 of 10; and the key of the other gNB's E1 request: 10 of 10

Cross-check against result.json: no difference.

## XNT_REFUSED_EARLY

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- refused before the commit point, re-armed (start kept), key confirmed by the dedicated refresh: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (9 runs: XNT_REFUSED_EARLY_x01_20261125T151729Z, XNT_REFUSED_EARLY_x02_20261125T152533Z, XNT_REFUSED_EARLY_x03_20261125T154913Z, XNT_REFUSED_EARLY_x04_20261125T155703Z, XNT_REFUSED_EARLY_x05_20261125T160446Z, XNT_REFUSED_EARLY_x06_20261125T161407Z, XNT_REFUSED_EARLY_x07_20261125T162150Z, XNT_REFUSED_EARLY_x09_20261125T163720Z, XNT_REFUSED_EARLY_x10_20261125T165406Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-preparation-failure/rx → XN_REARMED → XN_HO_ROLLBACK → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED
2. (1 run: XNT_REFUSED_EARLY_x08_20261125T162935Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → XN_REARMED → Xn:handover-preparation-failure/rx → XN_HO_ROLLBACK → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED
   Same records as chain 1; only the order of XN_REARMED, Xn:handover-preparation-failure/rx differs, logged 0.1 ms apart at most (two threads of the CU-CP).

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.0 (2.8–5.1) |
| Xn trigger(s) dequeued at our CU | 851.8 (851.3–854.1) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 852.2 (851.6–854.3) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 853.6 (852.9–856.4) |
| Handover Preparation Failure rx | 854.8 (853.4–857.7) |
| Handover Preparation Failure rx, minus S | -845.2 (-846.6–-842.3) |
| other gNB: Handover Request rx | 854.1 (853.2–857.3) |
| re-arm (XN_REARMED) | 854.9 (853.4–857.8) |
| re-arm branch | kept: 10 |
| start in force after the re-arm | 1700.0 |
| dedicated refresh authorized (FALLBACK_AUTHORIZED) | 1701.1 (1700.6–1704.6) |
| dedicated refresh authorized, minus S | 1.1 (0.6–4.6) |
| dedicated refresh authorized, minus the refusal | 846.5 (843.8–849.4) |
| key confirmed (KEY_CONFIRMED) | 1979.0 (1849.2–2043.2) |
| key confirmed by d | 10 of 10 |
| executor of the confirmed key | dedicated refresh: 10 |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 1980.5 (1849.9–2043.9) |
| permit returned, record | SAMECELL_RESOURCES_RETIRED: 10 |
| failure condition | None: 10 |
| authorizations of the task (count per run) | 2: 10 |
| NH taken / restored at our CU (records per run) | 2/1: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,1,621312: 10 |
| pairs stored with the material (PCI per DERIVATION_PAIR_STORED) | 0,1: 10 |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 1: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 6585.8 (6568.1–6621.0) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 10 of 10 runs with a confirmed key (site: our CU)
- the key of the refused preparation is never the key in use (no E1 request at either gNB carries it): 10 of 10; it differs from the key of the E1 request of the confirmed refresh: 10 of 10; it reached the other gNB as a received key: 0 of 10

Cross-check against result.json: no difference.

## XNT_REFUSED_LATE

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- refused before the commit point, re-armed (start reinstalled), key confirmed by the dedicated refresh: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (9 runs: XNT_REFUSED_LATE_x01_20261125T151852Z, XNT_REFUSED_LATE_x02_20261125T152650Z, XNT_REFUSED_LATE_x03_20261125T154116Z, XNT_REFUSED_LATE_x04_20261125T155820Z, XNT_REFUSED_LATE_x05_20261125T160604Z, XNT_REFUSED_LATE_x07_20261125T162308Z, XNT_REFUSED_LATE_x08_20261125T163052Z, XNT_REFUSED_LATE_x09_20261125T163837Z, XNT_REFUSED_LATE_x10_20261125T164621Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-preparation-failure/rx → XN_REARM_DEFERRED → ARMED → XN_REARMED → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED
2. (1 run: XNT_REFUSED_LATE_x06_20261125T161524Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → Xn:handover-request/tx → XN_HO_DISPATCHED → Xn:handover-preparation-failure/rx → XN_REARM_DEFERRED → ARMED → XN_REARMED → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED
   Same records as chain 1; only the order of XN_HO_DISPATCHED, Xn:handover-request/tx differs, logged 0.0 ms apart at most (two threads of the CU-CP).

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.5 (2.7–5.8) |
| Xn trigger(s) dequeued at our CU | 1602.0 (1600.7–1604.0) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 1602.2 (1600.9–1604.2) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 1604.1 (1602.1–1605.7) |
| Handover Preparation Failure rx | 2005.7 (2003.3–2007.6) |
| Handover Preparation Failure rx, minus S | 305.7 (303.3–307.6) |
| other gNB: Handover Request rx | 1604.5 (1602.5–1606.1) |
| re-arm (XN_REARMED) | 2008.0 (2004.2–2010.5) |
| re-arm branch | reinstalled: 10 |
| start in force after the re-arm | 2028.0 (2024.2–2030.4) |
| dedicated refresh authorized (FALLBACK_AUTHORIZED) | 2031.5 (2026.5–2035.2) |
| dedicated refresh authorized, minus S | 331.6 (326.5–335.2) |
| dedicated refresh authorized, minus the refusal | 26.2 (20.6–29.1) |
| key confirmed (KEY_CONFIRMED) | 2319.2 (2215.1–2365.1) |
| key confirmed by d | 10 of 10 |
| executor of the confirmed key | dedicated refresh: 10 |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 2320.2 (2216.1–2366.0) |
| permit returned, record | SAMECELL_RESOURCES_RETIRED: 10 |
| failure condition | None: 10 |
| authorizations of the task (count per run) | 2: 10 |
| NH taken / restored at our CU (records per run) | 2/1: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,1,621312: 10 |
| pairs stored with the material (PCI per DERIVATION_PAIR_STORED) | 0,1: 10 |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 1: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 6589.4 (6561.7–6640.2) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 10 of 10 runs with a confirmed key (site: our CU)
- the key of the refused preparation is never the key in use (no E1 request at either gNB carries it): 10 of 10; it differs from the key of the E1 request of the confirmed refresh: 10 of 10; it reached the other gNB as a received key: 0 of 10

Cross-check against result.json: no difference.

## XNT_NO_ARRIVAL

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- command dispatched, no arrival: one failure after commit (occupancy_overrun), context retired, no key: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (10 runs) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-ack/rx → XN_COMMAND_DISPATCHED → Xn:handover-ack-rrc-result → Xn:sn-status-transfer/tx → OBLIGATION_FAILED → RETIRE_REQUESTED → HOLDING_SETTLED → MATERIAL_ENDED → CONTEXT_CLEARED

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.0 (2.9–4.9) |
| Xn trigger(s) dequeued at our CU | 852.1 (851.1–852.9) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 852.7 (851.3–854.0) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 854.2 (852.3–855.5) |
| Handover Request Acknowledge rx | 870.4 (866.2–873.9) |
| handover command dispatched (XN_COMMAND_DISPATCHED, commit point) | 871.0 (866.5–874.1) |
| other gNB: Handover Request rx | 854.5 (852.6–855.8) |
| re-arm branch | None: 10 |
| key confirmed by d | 0 of 10 |
| executor of the confirmed key | None: 10 |
| settled: HOLDING_SETTLED | 1657.3 (1654.8–1663.0) |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 1657.3 (1654.8–1663.0) |
| permit returned, record | HOLDING_SETTLED: 10 |
| failure (OBLIGATION_FAILED) | 1654.0 (1652.0–1658.5) |
| failure condition | occupancy_overrun: 10 |
| failure minus the authorization | 802.3 (800.1–804.8) |
| failure minus the command dispatch | 784.5 (780.7–788.4) |
| authorizations of the task (count per run) | 1: 10 |
| retirement requested (RETIRE_REQUESTED) | 1654.1 (1652.1–1658.6) |
| permit returned minus the failure | 2.8 (2.0–4.5) |
| UE2's context removed at our CU | 1659.1 (1656.3–1663.1) |
| NH taken / restored at our CU (records per run) | 1/0: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,1,621312: 10 |
| pairs stored with the material (PCI per DERIVATION_PAIR_STORED) | 0: 10 |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 0: 10 |
| UE2 ignored a handover command (test switch) | 10 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 9593.6 (9572.0–9619.3) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 0 of 0 runs with a confirmed key
- runs without a confirmed key: 10; UE2 changed its PDCP key after o in 10; that key is one given to a CU-UP of either gNB in 0

Cross-check against result.json: no difference.

## XNT_SAME_CELL

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- refused before the commit point, re-armed (start kept), key confirmed by the dedicated refresh; the second trigger refused by the pair check (no second Handover Request): 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (10 runs) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → DERIVATION_PAIR_STORED → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-preparation-failure/rx → XN_REARMED → XN_HO_ROLLBACK → DERIVATION_PAIR_REFUSED → UNRESERVED_HO_REJECTED → FALLBACK_AUTHORIZED → DERIVATION_PAIR_STORED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 3.6 (2.6–5.4) |
| Xn trigger(s) dequeued at our CU | 851.0 (850.8–853.2); 1100.9 (1100.6–1101.9) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 851.2 (850.9–853.5) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 853.2 (852.1–855.3) |
| Handover Preparation Failure rx | 853.8 (852.7–856.5) |
| Handover Preparation Failure rx, minus S | -846.2 (-847.3–-843.5) |
| other gNB: Handover Request rx | 853.3 (852.4–856.0) |
| re-arm (XN_REARMED) | 853.8 (852.8–856.6) |
| re-arm branch | kept: 10 |
| start in force after the re-arm | 1700.0 |
| dedicated refresh authorized (FALLBACK_AUTHORIZED) | 1702.0 (1700.2–1705.7) |
| dedicated refresh authorized, minus S | 2.0 (0.2–5.7) |
| dedicated refresh authorized, minus the refusal | 848.2 (844.4–851.9) |
| key confirmed (KEY_CONFIRMED) | 1996.0 (1844.2–2042.3) |
| key confirmed by d | 10 of 10 |
| executor of the confirmed key | dedicated refresh: 10 |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 1997.4 (1845.1–2043.5) |
| permit returned, record | SAMECELL_RESOURCES_RETIRED: 10 |
| failure condition | None: 10 |
| authorizations of the task (count per run) | 2: 10 |
| NH taken / restored at our CU (records per run) | 2/1: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,1,621312: 10 |
| pairs stored with the material (PCI per DERIVATION_PAIR_STORED) | 0,1: 10 |
| pair refused (DERIVATION_PAIR_REFUSED executor) | xn: 10 |
| pair refused at | 1101.2 (1100.7–1102.1) |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 1: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 6587.5 (6556.5–6602.0) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 10 of 10 runs with a confirmed key (site: our CU)
- the key of the refused preparation is never the key in use (no E1 request at either gNB carries it): 10 of 10; it differs from the key of the E1 request of the confirmed refresh: 10 of 10; it reached the other gNB as a received key: 0 of 10

Cross-check against result.json: no difference.

## XNT_TAKEN_C0

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- the outgoing Xn handover refused at the trigger (XN_HO_NOT_VERTICAL), no Handover Request; key confirmed by the dedicated refresh: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (10 runs) PREPARED → ARMED → XN_HO_NOT_VERTICAL → UNRESERVED_HO_REJECTED → FALLBACK_AUTHORIZED → RRC_SENT_BOUND → UP_EVIDENCED → UP_COMPLETED → KEY_CONFIRMED → SAMECELL_RESOURCES_RETIRED

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.2 (3.1–4.9) |
| Xn trigger(s) dequeued at our CU | 851.4 (850.8–853.6) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 1702.6 (1700.1–1705.0) |
| Handover Requests sent (count per run) | 0: 10 |
| re-arm branch | None: 10 |
| dedicated refresh authorized (FALLBACK_AUTHORIZED) | 1702.6 (1700.1–1705.0) |
| dedicated refresh authorized, minus S | 2.6 (0.1–5.0) |
| key confirmed (KEY_CONFIRMED) | 1945.2 (1840.7–2045.3) |
| key confirmed by d | 10 of 10 |
| executor of the confirmed key | dedicated refresh: 10 |
| permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED) | 1947.0 (1841.7–2046.1) |
| permit returned, record | SAMECELL_RESOURCES_RETIRED: 10 |
| failure condition | None: 10 |
| authorizations of the task (count per run) | 1: 10 |
| NH taken / restored at our CU (records per run) | 1/0: 10 |
| UE2's derivations from the arrival's NH | 1: 10 |
| UE2's derivations: target pair (branch, PCI, SSB ARFCN) | vertical_after_nh_sync,1,621312: 10 |
| other gNB: Handover Requests received (count per run) | 0: 10 |
| other gNB: refusals by its test switch (count per run) | 0: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 0: 10 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_BOOKED/admitted: 10 |
| UE1's later ordinary handover, instant | 6593.0 (6572.3–6608.7) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 10 of 10 runs with a confirmed key (site: our CU)

Cross-check against result.json: no difference.

## XNT_REFUSED_EARLY_C1

Runs: 10. Switches at our CU as the scenario name says: 10 of 10.

**Outcome classes**

- the refused preparation failed the task with its authorization (invalidated); no key: 10

**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)

1. (9 runs: XNT_REFUSED_EARLY_C1_x01_20261125T152416Z, XNT_REFUSED_EARLY_C1_x02_20261125T153207Z, XNT_REFUSED_EARLY_C1_x03_20261125T154638Z, XNT_REFUSED_EARLY_C1_x04_20261125T155427Z, XNT_REFUSED_EARLY_C1_x05_20261125T160211Z, XNT_REFUSED_EARLY_C1_x06_20261125T160958Z, XNT_REFUSED_EARLY_C1_x07_20261125T161917Z, XNT_REFUSED_EARLY_C1_x09_20261125T164347Z, XNT_REFUSED_EARLY_C1_x10_20261125T165131Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → XN_HO_DISPATCHED → Xn:handover-request/tx → Xn:handover-preparation-failure/rx → ROLLBACK_BLOCKED → XN_HO_NOT_DISPATCHED → OBLIGATION_FAILED → RETIRE_REQUESTED → MATERIAL_ENDED → CONTEXT_CLEARED
2. (1 run: XNT_REFUSED_EARLY_C1_x08_20261125T163602Z) PREPARED → ARMED → OPPORTUNITY_AUTHORIZED → XN_HO_RIDE → Xn:handover-request/tx → XN_HO_DISPATCHED → Xn:handover-preparation-failure/rx → ROLLBACK_BLOCKED → XN_HO_NOT_DISPATCHED → OBLIGATION_FAILED → RETIRE_REQUESTED → MATERIAL_ENDED → CONTEXT_CLEARED
   Same records as chain 1; only the order of XN_HO_DISPATCHED, Xn:handover-request/tx differs, logged 0.0 ms apart at most (two threads of the CU-CP).

**Times** (ms after o; median (range) over the runs)

| Quantity | Value |
|---|---|
| planned start S | 1700.0 |
| last authorization instant of the material (MATERIAL_REGISTERED) | 2600.0 |
| arrival's XnAP UE Context Release toward the other gNB (tx) | 4.3 (2.8–5.4) |
| Xn trigger(s) dequeued at our CU | 851.3 (850.6–852.3) |
| first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED) | 851.3 (850.6–852.3) |
| Handover Requests sent (count per run) | 1: 10 |
| Handover Request tx | 853.6 (851.9–855.1) |
| Handover Preparation Failure rx | 854.4 (852.6–855.8) |
| Handover Preparation Failure rx, minus S | -845.6 (-847.4–-844.2) |
| other gNB: Handover Request rx | 854.0 (852.3–855.4) |
| re-arm branch | None: 10 |
| key confirmed by d | 0 of 10 |
| executor of the confirmed key | None: 10 |
| permit returned, record | None: 10 |
| failure (OBLIGATION_FAILED) | 855.8 (854.0–859.7) |
| failure condition | invalidated: 10 |
| failure minus the authorization | 4.9 (2.2–7.8) |
| authorizations of the task (count per run) | 1: 10 |
| retirement requested (RETIRE_REQUESTED) | 855.9 (854.1–859.7) |
| UE2's context removed at our CU | 997.8 (993.4–1005.0) |
| NH taken / restored at our CU (records per run) | 1/0: 10 |
| UE2's derivations from the arrival's NH | 0: 10 |
| other gNB: Handover Requests received (count per run) | 1: 10 |
| other gNB: refusals by its test switch (count per run) | 1: 10 |
| UE2 ignored a handover command (test switch) | 0 of 10 |
| re-establishment requests at our CU after o | 0: 10 |
| RRC Setup Complete at our CU after UE2's removal | 1: 2, 0: 8 |
| UE1's later ordinary handover (answer/reason) | ORDINARY_REFUSED/busy: 10 |
| UE1's later ordinary handover, instant | 6587.1 (6578.5–6621.5) |

**Key tags** (compared in the logs, never listed)

- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: 0 of 0 runs with a confirmed key
- the key of the refused preparation is never the key in use (no E1 request at either gNB carries it): 10 of 10; no refresh confirmed a key; it reached the other gNB as a received key: 0 of 10
- runs without a confirmed key: 10; UE2 changed its PDCP key after o in 0; that key is one given to a CU-UP of either gNB in 0

Cross-check against result.json: no difference.

## The switch-off controls: what each loses that the evaluated build keeps

| Pair | Quantity | Control | Evaluated build | Records |
|---|---|---|---|---|
| XNT_TAKEN_C0 vs XNT_TAKEN | outgoing Xn handover of UE2 sent (Handover Request tx) | 0 of 10 | 10 of 10 | XnAP_EVENT handover-request tx; XN_HO_NOT_VERTICAL |
|  | UE2 handed to the other gNB (RRCReconfigurationComplete there) | 0 of 10 | 10 of 10 | source CU-CP log |
|  | key confirmed by d | 10 of 10 | 10 of 10 | KEY_CONFIRMED |
|  | executor of the key | dedicated refresh: 10 | Xn handover: 10 | last of XN_HO_RIDE / FALLBACK_AUTHORIZED before KEY_CONFIRMED |
|  | key confirmed (ms after o) | 1945.2 (1840.7–2045.3) | 1145.5 (1120.2–1186.7) | KEY_CONFIRMED |
|  | permit returned | 10 of 10 | 10 of 10 | permit-return records |
|  | UE1's later handover booked | 10 of 10 | 10 of 10 | ORDINARY_BOOKED ue=UE1 |
| XNT_REFUSED_EARLY_C1 vs XNT_REFUSED_EARLY | task kept after the refusal (re-armed) | 0 of 10 | 10 of 10 | XN_REARMED; control: ROLLBACK_BLOCKED, XN_HO_NOT_DISPATCHED, OBLIGATION_FAILED |
|  | key confirmed by d | 0 of 10 | 10 of 10 | KEY_CONFIRMED |
|  | NH restored after the refusal | 0 of 10 | 10 of 10 | EBAR-H1 FRESH_NH_TAKEN / FRESH_NH_RESTORED |
|  | UE2 derives one key from the NH | 0 of 10 | 10 of 10 | UE2 EBAR-H1-UE KEYDERIV |
|  | permit returned | 0 of 10 | 10 of 10 | permit-return records |
|  | UE1's later handover booked | 0 of 10 | 10 of 10 | ORDINARY_BOOKED / ORDINARY_REFUSED reason ue=UE1 |
|  | UE1's later handover answer | ORDINARY_REFUSED/busy: 10 | ORDINARY_BOOKED/admitted: 10 |  |
|  | UE2's context kept at our CU (not removed during the run) | 0 of 10 | 10 of 10 | 'Remove UE context' of UE2's CU UE id |
|  | UE2's context removed at (ms after o) | 997.8 (993.4–1005.0) | - |  |
|  | a new RRC connection of a UE at our CU after UE2's removal (RRCSetupComplete) | 2 of 10 | - |  |
|  | that RRC Setup Complete at (ms after o) | 3108.6 (2429.4–3787.8) [n=2] | - |  |
|  | failure (ms after o) / condition | 855.8 (854.0–859.7) / invalidated | - | OBLIGATION_FAILED |
