# Setup answer of the handover target held back until after the time-out (SETUPLATE, K = 1)

Times in ms after UE1's booking time-out; UE2's key in ms from o (d = o + 3100.0 ms). Outcome as expected (testbed/oai/SCENARIOS.md) in 10 of 10 runs. The time-out after o, TARGET_SETUP_PENDING, the source context's removal, the deferred release, the target DU's command and matched Complete of each run: `setup_answer_held.jsonl`.

| Run | UE1 booked | Source DU: command received | Source Complete matched | Answer delivered | Taken as late (note) | Target release commanded | Target context removed (t_rm) | Permit returned | Permit − answer | Permit − t_rm | UE2's reservation | UE2's key confirmed (ms from o) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `SETUPLATE_u01_20261125T121705Z` | -802.6 | 0.4 | 4.0 | 200.9 | 203.2 (cu_ue_id_reused) | 203.2 | 206.5 | 206.7 | 5.8 | 0.2 | ARMED | 1063.8 |
| `SETUPLATE_u02_20261125T121822Z` | -803.4 | 0.6 | 1.7 | 198.9 | 203.9 (cu_ue_id_reused) | 204.1 | 204.9 | 205.1 | 6.2 | 0.2 | ARMED | 1138.4 |
| `SETUPLATE_u03_20261125T121938Z` | -803.5 | 0.4 | 4.5 | 199.0 | 199.0 (ue_object_gone) | 199.1 | 200.6 | 207.5 | 8.5 | 6.9 | ARMED | 1080.6 |
| `SETUPLATE_u04_20261125T122055Z` | -803.0 | 0.5 | 2.6 | 200.2 | 200.2 (cu_ue_id_reused) | 200.2 | 200.9 | 201.2 | 1.0 | 0.3 | ARMED | 1163.2 |
| `SETUPLATE_u05_20261125T122212Z` | -801.0 | 2.1 | 3.5 | 203.0 | 203.1 (cu_ue_id_reused) | 203.1 | 204.7 | 205.1 | 2.1 | 0.4 | ARMED | 1105.3 |
| `SETUPLATE_u06_20261125T122329Z` | -803.1 | 0.5 | 1.4 | 202.3 | 205.5 (cu_ue_id_reused) | 205.5 | 207.4 | 207.7 | 5.4 | 0.3 | ARMED | 1137.7 |
| `SETUPLATE_u07_20261125T122446Z` | -801.6 | 0.4 | 1.5 | 201.0 | 201.0 (cu_ue_id_reused) | 201.1 | 202.2 | 202.5 | 1.5 | 0.3 | ARMED | 1085.5 |
| `SETUPLATE_u08_20261125T122602Z` | -804.0 | 0.4 | 3.2 | 199.0 | 199.3 (cu_ue_id_reused) | 199.3 | 200.7 | 204.8 | 5.8 | 4.1 | ARMED | 1112.7 |
| `SETUPLATE_u09_20261125T122719Z` | -803.0 | 0.7 | 4.3 | 201.0 | 201.1 (cu_ue_id_reused) | 201.1 | 202.2 | 202.5 | 1.5 | 0.3 | ARMED | 1115.5 |
| `SETUPLATE_u10_20261125T122836Z` | -802.8 | 0.6 | 1.5 | 201.2 | 201.4 (cu_ue_id_reused) | 201.4 | 203.4 | 203.7 | 2.5 | 0.3 | ARMED | 1058.2 |
