# Runs on the second RAN implementation

21 runs, one per plan line. Times in ms from the handover trigger at the CU, median (range). The key identifiers of CU and UE are compared, not copied.

| | `S2_A` | `S2_B` | `S2_C` | `S2_EC` | `S2_EB` |
|---|---|---|---|---|---|
| runs | 5 | 5 | 5 | 3 | 3 |
| designed key derivation, target PCI | horizontal, 2 | vertical, 1 | vertical, 2 | vertical, 2 | vertical, 1 |
| UE arrived over Xn before the scenario's handover | 5 of 5 | 5 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| derivation as designed (CU and UE, target cell) | 5 of 5 | 5 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| NCC change as designed (CU and UE) | 5 of 5 | 5 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| NCC at the CU, before to after | 0 to 0 | 0 to 2 | 0 to 2 | 0 to 2 | 0 to 2 |
| key identifiers equal at CU and UE (before and after) | 5 of 5 | 5 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| one random access for the handover | 5 of 5 | 4 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| target routine succeeded | 5 of 5 | 5 of 5 | 5 of 5 | 3 of 3 | 3 of 3 |
| target routine | 155 (148 to 184) | 160 (144 to 165) | 167 (149 to 243) | 163 (149 to 163) | 155 (139 to 159) |
| UE Context Modification Response of the target | 155 (148 to 183) | 159 (144 to 165) | 167 (149 to 243) | 163 (149 to 163) | 154 (139 to 159) |
| UE Context Release Complete of the source | 291 (289 to 325) | 298 (285 to 301) | 307 (285 to 382) | 302 (286 to 302) | 296 (279 to 296) |
| largest gap between echo replies around the handover | 402 (236 to 421) | 410 (188 to 2523) | 415 (380 to 515) | 427 (395 to 428) | 397 (371 to 398) |
| controller branch taken |  |  |  | carried 3 of 3 | dedicated 3 of 3 |
| designed branch |  |  |  | carried (3 of 3) | dedicated (3 of 3) |
| controller decision after arming (s), median (range) |  |  |  | 15.140 (14.936 to 15.148) | 7.723 (7.503 to 8.126) |
| due time after arming (s) |  |  |  | 30 | 8 |
