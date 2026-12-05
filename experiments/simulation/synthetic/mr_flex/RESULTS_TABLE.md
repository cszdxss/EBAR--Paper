# MR-flex and opportunity-sparsity results (synthetic held-out workloads)

All numbers come from `RESULTS.json`; seeds and plan in `study_plan.json`. K=2, C=2, task-level isolation ON, model guard 20 ms (the margin kept before a re-planned start: the first candidate is now + 2 x 20 ms). Every offered key and request of every trace is in every denominator. MRF = MR-flex. Key and target delays, traces with an account stop and ordinary moves of each cell are in `RESULTS.json` (`comparisons`).

## 1. Checks

* Directed tests of the MR-flex admission (hand-built cells and traces, no seeds): 31 passed, 0 failed.
* Self-check, flex admission disabled, original held-out seeds: 2280 runs, 0 mismatching; per mode ED (runs 40, mismatching_runs 0, detail_compared 40), MR (runs 560, mismatching_runs 0, detail_compared 100), MRF (runs 560, mismatching_runs 0, detail_compared 100), WC (runs 560, mismatching_runs 0, detail_compared 80), WD (runs 560, mismatching_runs 0, detail_compared 100); MRF-with-flex-off reproduces MR run by run.
* ED/WD/MR/WC runs of this study vs the MR study run records: 6880 compared, 0 mismatching.
* Planned starts chosen (training seeds only): T1 = bounded/WD 900, bounded/MR 1500, bounded/MRF 900, bounded/WC 1500, tail/WD 100, tail/MR 100, tail/MRF 100, tail/WC 40; T2 = WC's training-selected planned start shared by all waiting modes. WD/MR/WC equal to the MR study: bounded/WD yes, bounded/MR yes, bounded/WC yes, tail/WD yes, tail/MR yes, tail/WC yes.

## 2. Held-out test seeds (40 traces per law) - Primary: preset planned starts (ED 40 ms; WD/MR/MRF/WC 900 ms) - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | - | 0 |
| WD | 900 | 2,338 | 2,338 | 2,264 / 2,364 | 3,717 | 2,338 | 0 | - | 0 |
| MR | 900 | 2,342 | 2,342 | 2,290 / 2,364 | 3,757 | 2,342 | 0 | 70 | 0 |
| MRF | 900 | 2,323 | 2,323 | 2,348 / 2,364 | 3,808 | 2,323 | 0 | 435 | 0 |
| WC | 900 | 2,245 | 2,245 | 2,364 / 2,364 | 3,377 | 1,857 | 388 | - | 0 |

Decomposition: timely keys: WD 2,338 / MR 2,342 / MRF 2,323 / WC 2,245 (MRF-WD -15 = 16% of WC-WD -93 (MR: -4%)); satisfied targets: WD 2,264 / MR 2,290 / MRF 2,348 / WC 2,364 (MRF-WD +84 = 84% of WC-WD +100 (MR: 26%)); physical procedures WD 3,717 / MR 3,757 / MRF 3,808 / WC 3,377; dedicated syncs WD 2,338 / MR 2,342 / MRF 2,323 / WC 1,857.

Relocations: MR 70 admitted, 2438 refused attempts (relocation_core_5 84, relocation_ineligible 246, relocation_near_due 2105, relocation_used 3); MRF 435 admitted, 454 refused attempts (flex_no_plan 231, relocation_ineligible 209, relocation_used 14) (flex_no_plan causes: movement_refused_rc5 163, movement_refused_rc8 59, replacement_refused_rc7 9; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 361; due' later / earlier / equal to the old due: 381 / 53 / 1 (median shift 358 ms); requalified 435, due advanced by the search 435; relocated & timely 435, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,100 ms, MRF 1,098 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | -78 [-100, -57] | -1.95 [-2.50, -1.43] | 3 / 4 / 33 |
| WC-MRF | satisfied targets | +16 [+8, +25] | +0.40 [+0.20, +0.62] | 12 / 28 / 0 |
| WC-MRF | physical procedures | -431 [-464, -398] | -10.78 [-11.60, -9.95] | 0 / 0 / 40 |
| WC-MRF | dedicated synchronizations | -466 [-499, -432] | -11.65 [-12.47, -10.80] | 0 / 0 / 40 |
| MRF-WD | timely keys | -15 [-27, -3] | -0.38 [-0.68, -0.07] | 4 / 21 / 15 |
| MRF-WD | satisfied targets | +84 [+65, +105] | +2.10 [+1.62, +2.62] | 35 / 5 / 0 |
| MRF-WD | physical procedures | +91 [+65, +118] | +2.27 [+1.62, +2.95] | 32 / 6 / 2 |
| MRF-WD | dedicated synchronizations | -15 [-27, -3] | -0.38 [-0.68, -0.07] | 4 / 21 / 15 |
| MRF-MR | timely keys | -19 [-30, -8] | -0.47 [-0.75, -0.20] | 3 / 19 / 18 |
| MRF-MR | satisfied targets | +58 [+43, +75] | +1.45 [+1.07, +1.88] | 32 / 8 / 0 |
| MRF-MR | physical procedures | +51 [+30, +73] | +1.27 [+0.75, +1.82] | 23 / 12 / 5 |
| MRF-MR | dedicated synchronizations | -19 [-30, -8] | -0.47 [-0.75, -0.20] | 3 / 19 / 18 |
| WC-MR | timely keys | -97 [-118, -77] | -2.42 [-2.95, -1.93] | 1 / 3 / 36 |
| WC-MR | satisfied targets | +74 [+57, +92] | +1.85 [+1.43, +2.30] | 34 / 6 / 0 |
| WC-MR | physical procedures | -380 [-409, -351] | -9.50 [-10.22, -8.78] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -485 [-520, -450] | -12.12 [-13.00, -11.25] | 0 / 0 / 40 |
| WC-WD | timely keys | -93 [-112, -76] | -2.33 [-2.80, -1.90] | 1 / 3 / 36 |
| WC-WD | satisfied targets | +100 [+80, +121] | +2.50 [+2.00, +3.02] | 38 / 2 / 0 |
| WC-WD | physical procedures | -340 [-371, -309] | -8.50 [-9.28, -7.72] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -481 [-515, -447] | -12.03 [-12.88, -11.18] | 0 / 0 / 40 |

## 3. Held-out test seeds (40 traces per law) - Primary: preset planned starts (ED 40 ms; WD/MR/MRF/WC 900 ms) - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | - | 50 |
| WD | 900 | 945 | 869 | 1,256 / 2,364 | 1,376 | 895 | 0 | - | 76 |
| MR | 900 | 965 | 890 | 1,284 / 2,364 | 1,435 | 915 | 0 | 31 | 75 |
| MRF | 900 | 969 | 893 | 1,334 / 2,364 | 1,490 | 917 | 0 | 192 | 76 |
| WC | 900 | 1,160 | 1,081 | 1,570 / 2,364 | 1,674 | 910 | 203 | - | 79 |

Decomposition: timely keys: WD 869 / MR 890 / MRF 893 / WC 1,081 (MRF-WD +24 = 11% of WC-WD +212 (MR: 10%)); satisfied targets: WD 1,256 / MR 1,284 / MRF 1,334 / WC 1,570 (MRF-WD +78 = 25% of WC-WD +314 (MR: 9%)); physical procedures WD 1,376 / MR 1,435 / MRF 1,490 / WC 1,674; dedicated syncs WD 895 / MR 915 / MRF 917 / WC 910.

Relocations: MR 31 admitted, 1176 refused attempts (relocation_core_5 41, relocation_core_8 1, relocation_ineligible 105, relocation_near_due 1020, relocation_used 9); MRF 192 admitted, 242 refused attempts (flex_no_plan 159, relocation_ineligible 77, relocation_used 6) (flex_no_plan causes: movement_refused_rc5 85, movement_refused_rc8 51, replacement_refused_rc10 17, replacement_refused_rc7 6; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 167; due' later / earlier / equal to the old due: 176 / 16 / 0 (median shift 367.5 ms); requalified 182, due advanced by the search 180; relocated & timely 177, relocated & FAILED 15; fallback blocked by a pending relocation 10. Median key delay: MR 1,112 ms, MRF 1,115 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +188 [-24, +408] | +4.70 [-0.60, +10.20] | 16 / 7 / 17 |
| WC-MRF | satisfied targets | +236 [+77, +419] | +5.90 [+1.93, +10.47] | 23 / 13 / 4 |
| WC-MRF | physical procedures | +184 [-156, +541] | +4.60 [-3.90, +13.53] | 14 / 4 / 22 |
| WC-MRF | dedicated synchronizations | -7 [-202, +193] | -0.17 [-5.05, +4.83] | 12 / 3 / 25 |
| MRF-WD | timely keys | +24 [-143, +207] | +0.60 [-3.58, +5.17] | 6 / 16 / 18 |
| MRF-WD | satisfied targets | +78 [-57, +228] | +1.95 [-1.43, +5.70] | 19 / 11 / 10 |
| MRF-WD | physical procedures | +114 [-155, +412] | +2.85 [-3.88, +10.30] | 17 / 13 / 10 |
| MRF-WD | dedicated synchronizations | +22 [-148, +207] | +0.55 [-3.70, +5.17] | 6 / 16 / 18 |
| MRF-MR | timely keys | +3 [-153, +168] | +0.07 [-3.83, +4.20] | 4 / 19 / 17 |
| MRF-MR | satisfied targets | +50 [-82, +197] | +1.25 [-2.05, +4.92] | 18 / 15 / 7 |
| MRF-MR | physical procedures | +55 [-210, +330] | +1.38 [-5.25, +8.25] | 16 / 15 / 9 |
| MRF-MR | dedicated synchronizations | +2 [-157, +169] | +0.05 [-3.92, +4.22] | 4 / 19 / 17 |
| WC-MR | timely keys | +191 [-28, +412] | +4.78 [-0.70, +10.30] | 17 / 5 / 18 |
| WC-MR | satisfied targets | +286 [+117, +471] | +7.15 [+2.92, +11.78] | 28 / 7 / 5 |
| WC-MR | physical procedures | +239 [-100, +585] | +5.97 [-2.50, +14.62] | 16 / 4 / 20 |
| WC-MR | dedicated synchronizations | -5 [-206, +202] | -0.12 [-5.15, +5.05] | 13 / 4 / 23 |
| WC-WD | timely keys | +212 [+20, +417] | +5.30 [+0.50, +10.43] | 18 / 7 / 15 |
| WC-WD | satisfied targets | +314 [+156, +490] | +7.85 [+3.90, +12.25] | 31 / 5 / 4 |
| WC-WD | physical procedures | +298 [+6, +607] | +7.45 [+0.15, +15.18] | 18 / 5 / 17 |
| WC-WD | dedicated synchronizations | +15 [-157, +197] | +0.38 [-3.92, +4.92] | 13 / 4 / 23 |

## 4. Held-out test seeds (40 traces per law) - Tuned T1: each waiting mode at its own training-selected planned start - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | - | 0 |
| WD | 900 | 2,338 | 2,338 | 2,264 / 2,364 | 3,717 | 2,338 | 0 | - | 0 |
| MR | 1500 | 2,329 | 2,329 | 2,307 / 2,364 | 3,749 | 2,329 | 0 | 282 | 0 |
| MRF | 900 | 2,323 | 2,323 | 2,348 / 2,364 | 3,808 | 2,323 | 0 | 435 | 0 |
| WC | 1500 | 2,344 | 2,344 | 2,361 / 2,364 | 3,220 | 1,706 | 638 | - | 0 |

Decomposition: timely keys: WD 2,338 / MR 2,329 / MRF 2,323 / WC 2,344 (WC-WD +6, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 2,264 / MR 2,307 / MRF 2,348 / WC 2,361 (MRF-WD +84 = 87% of WC-WD +97 (MR: 44%)); physical procedures WD 3,717 / MR 3,749 / MRF 3,808 / WC 3,220; dedicated syncs WD 2,338 / MR 2,329 / MRF 2,323 / WC 1,706.

Relocations: MR 282 admitted, 3475 refused attempts (relocation_core_5 713, relocation_core_8 112, relocation_ineligible 585, relocation_near_due 2020, relocation_used 45); MRF 435 admitted, 454 refused attempts (flex_no_plan 231, relocation_ineligible 209, relocation_used 14) (flex_no_plan causes: movement_refused_rc5 163, movement_refused_rc8 59, replacement_refused_rc7 9; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 361; due' later / earlier / equal to the old due: 381 / 53 / 1 (median shift 358 ms); requalified 435, due advanced by the search 435; relocated & timely 435, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,690 ms, MRF 1,098 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +21 [+2, +42] | +0.53 [+0.05, +1.05] | 18 / 12 / 10 |
| WC-MRF | satisfied targets | +13 [+5, +22] | +0.33 [+0.12, +0.55] | 10 / 29 / 1 |
| WC-MRF | physical procedures | -588 [-627, -551] | -14.70 [-15.68, -13.78] | 0 / 0 / 40 |
| WC-MRF | dedicated synchronizations | -617 [-652, -583] | -15.43 [-16.30, -14.57] | 0 / 0 / 40 |
| MRF-WD | timely keys | -15 [-27, -3] | -0.38 [-0.68, -0.07] | 4 / 21 / 15 |
| MRF-WD | satisfied targets | +84 [+65, +105] | +2.10 [+1.62, +2.62] | 35 / 5 / 0 |
| MRF-WD | physical procedures | +91 [+65, +118] | +2.27 [+1.62, +2.95] | 32 / 6 / 2 |
| MRF-WD | dedicated synchronizations | -15 [-27, -3] | -0.38 [-0.68, -0.07] | 4 / 21 / 15 |
| MRF-MR | timely keys | -6 [-29, +15] | -0.15 [-0.72, +0.38] | 14 / 15 / 11 |
| MRF-MR | satisfied targets | +41 [+27, +57] | +1.02 [+0.68, +1.43] | 24 / 15 / 1 |
| MRF-MR | physical procedures | +59 [+29, +88] | +1.48 [+0.72, +2.20] | 26 / 5 / 9 |
| MRF-MR | dedicated synchronizations | -6 [-29, +15] | -0.15 [-0.72, +0.38] | 14 / 15 / 11 |
| WC-MR | timely keys | +15 [-2, +31] | +0.38 [-0.05, +0.78] | 18 / 12 / 10 |
| WC-MR | satisfied targets | +54 [+38, +72] | +1.35 [+0.95, +1.80] | 27 / 13 / 0 |
| WC-MR | physical procedures | -529 [-560, -498] | -13.22 [-14.00, -12.45] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -623 [-656, -591] | -15.57 [-16.40, -14.78] | 0 / 0 / 40 |
| WC-WD | timely keys | +6 [-11, +23] | +0.15 [-0.28, +0.57] | 15 / 13 / 12 |
| WC-WD | satisfied targets | +97 [+77, +119] | +2.42 [+1.93, +2.98] | 36 / 4 / 0 |
| WC-WD | physical procedures | -497 [-532, -462] | -12.43 [-13.30, -11.55] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -632 [-666, -600] | -15.80 [-16.65, -15.00] | 0 / 0 / 40 |

## 5. Held-out test seeds (40 traces per law) - Tuned T1: each waiting mode at its own training-selected planned start - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | - | 50 |
| WD | 100 | 1,916 | 1,866 | 2,176 / 2,364 | 3,253 | 1,916 | 0 | - | 50 |
| MR | 100 | 1,916 | 1,866 | 2,176 / 2,364 | 3,253 | 1,916 | 0 | 0 | 50 |
| MRF | 100 | 1,898 | 1,849 | 2,159 / 2,364 | 3,215 | 1,897 | 0 | 37 | 49 |
| WC | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,240 | 1,901 | 19 | - | 50 |

Decomposition: timely keys: WD 1,866 / MR 1,866 / MRF 1,849 / WC 1,870 (WC-WD +4, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 2,176 / MR 2,176 / MRF 2,159 / WC 2,176 (WC-WD +0, paired interval includes 0 (or zero), so no fraction is reported); physical procedures WD 3,253 / MR 3,253 / MRF 3,215 / WC 3,240; dedicated syncs WD 1,916 / MR 1,916 / MRF 1,897 / WC 1,901.

Relocations: MR 0 admitted, 49 refused attempts (relocation_ineligible 4, relocation_near_due 45); MRF 37 admitted, 9 refused attempts (flex_no_plan 5, relocation_ineligible 4) (flex_no_plan causes: replacement_refused_rc7 5; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 37; due' later / earlier / equal to the old due: 37 / 0 / 0 (median shift 782 ms); requalified 36, due advanced by the search 36; relocated & timely 35, relocated & FAILED 2; fallback blocked by a pending relocation 1. Median key delay: MR 315 ms, MRF 316 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +21 [-3, +63] | +0.53 [-0.07, +1.57] | 5 / 32 / 3 |
| WC-MRF | satisfied targets | +17 [-3, +54] | +0.42 [-0.07, +1.35] | 1 / 38 / 1 |
| WC-MRF | physical procedures | +25 [-26, +117] | +0.62 [-0.65, +2.92] | 4 / 18 / 18 |
| WC-MRF | dedicated synchronizations | +4 [-25, +54] | +0.10 [-0.62, +1.35] | 3 / 20 / 17 |
| MRF-WD | timely keys | -17 [-59, +6] | -0.42 [-1.48, +0.15] | 3 / 36 / 1 |
| MRF-WD | satisfied targets | -17 [-54, +3] | -0.42 [-1.35, +0.07] | 1 / 38 / 1 |
| MRF-WD | physical procedures | -38 [-126, +9] | -0.95 [-3.15, +0.23] | 5 / 34 / 1 |
| MRF-WD | dedicated synchronizations | -19 [-65, +6] | -0.47 [-1.62, +0.15] | 3 / 36 / 1 |
| MRF-MR | timely keys | -17 [-59, +6] | -0.42 [-1.48, +0.15] | 3 / 36 / 1 |
| MRF-MR | satisfied targets | -17 [-54, +3] | -0.42 [-1.35, +0.07] | 1 / 38 / 1 |
| MRF-MR | physical procedures | -38 [-126, +9] | -0.95 [-3.15, +0.23] | 5 / 34 / 1 |
| MRF-MR | dedicated synchronizations | -19 [-65, +6] | -0.47 [-1.62, +0.15] | 3 / 36 / 1 |
| WC-MR | timely keys | +4 [-2, +10] | +0.10 [-0.05, +0.25] | 7 / 30 / 3 |
| WC-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MR | physical procedures | -13 [-23, -3] | -0.33 [-0.57, -0.07] | 4 / 21 / 15 |
| WC-MR | dedicated synchronizations | -15 [-24, -6] | -0.38 [-0.60, -0.15] | 3 / 22 / 15 |
| WC-WD | timely keys | +4 [-2, +10] | +0.10 [-0.05, +0.25] | 7 / 30 / 3 |
| WC-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | physical procedures | -13 [-23, -3] | -0.33 [-0.57, -0.07] | 4 / 21 / 15 |
| WC-WD | dedicated synchronizations | -15 [-24, -6] | -0.38 [-0.60, -0.15] | 3 / 22 / 15 |

## 6. Held-out test seeds (40 traces per law) - Tuned T2: WC's training-selected planned start shared by WD, MR, MRF and WC - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | - | 0 |
| WD | 1500 | 2,325 | 2,325 | 2,211 / 2,364 | 3,641 | 2,325 | 0 | - | 0 |
| MR | 1500 | 2,329 | 2,329 | 2,307 / 2,364 | 3,749 | 2,329 | 0 | 282 | 0 |
| MRF | 1500 | 2,263 | 2,263 | 2,348 / 2,364 | 3,733 | 2,263 | 0 | 536 | 0 |
| WC | 1500 | 2,344 | 2,344 | 2,361 / 2,364 | 3,220 | 1,706 | 638 | - | 0 |

Decomposition: timely keys: WD 2,325 / MR 2,329 / MRF 2,263 / WC 2,344 (WC-WD +19, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 2,211 / MR 2,307 / MRF 2,348 / WC 2,361 (MRF-WD +137 = 91% of WC-WD +150 (MR: 64%)); physical procedures WD 3,641 / MR 3,749 / MRF 3,733 / WC 3,220; dedicated syncs WD 2,325 / MR 2,329 / MRF 2,263 / WC 1,706.

Relocations: MR 282 admitted, 3475 refused attempts (relocation_core_5 713, relocation_core_8 112, relocation_ineligible 585, relocation_near_due 2020, relocation_used 45); MRF 536 admitted, 1642 refused attempts (flex_no_plan 1054, relocation_ineligible 548, relocation_used 40) (flex_no_plan causes: movement_refused_rc5 654, movement_refused_rc8 193, replacement_refused_rc5 176, replacement_refused_rc7 31; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 260; due' later / earlier / equal to the old due: 295 / 240 / 1 (median shift 28.5 ms); requalified 536, due advanced by the search 529; relocated & timely 536, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,690 ms, MRF 1,681 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +81 [+61, +101] | +2.02 [+1.52, +2.52] | 31 / 7 / 2 |
| WC-MRF | satisfied targets | +13 [+6, +20] | +0.33 [+0.15, +0.50] | 13 / 26 / 1 |
| WC-MRF | physical procedures | -513 [-546, -480] | -12.82 [-13.65, -12.00] | 0 / 0 / 40 |
| WC-MRF | dedicated synchronizations | -557 [-590, -525] | -13.93 [-14.75, -13.12] | 0 / 0 / 40 |
| MRF-WD | timely keys | -62 [-82, -42] | -1.55 [-2.05, -1.05] | 4 / 5 / 31 |
| MRF-WD | satisfied targets | +137 [+114, +161] | +3.42 [+2.85, +4.03] | 39 / 1 / 0 |
| MRF-WD | physical procedures | +92 [+55, +130] | +2.30 [+1.38, +3.25] | 28 / 4 / 8 |
| MRF-WD | dedicated synchronizations | -62 [-82, -42] | -1.55 [-2.05, -1.05] | 4 / 5 / 31 |
| MRF-MR | timely keys | -66 [-81, -52] | -1.65 [-2.02, -1.30] | 0 / 6 / 34 |
| MRF-MR | satisfied targets | +41 [+27, +57] | +1.02 [+0.68, +1.43] | 25 / 14 / 1 |
| MRF-MR | physical procedures | -16 [-38, +5] | -0.40 [-0.95, +0.12] | 9 / 14 / 17 |
| MRF-MR | dedicated synchronizations | -66 [-81, -52] | -1.65 [-2.02, -1.30] | 0 / 6 / 34 |
| WC-MR | timely keys | +15 [-2, +31] | +0.38 [-0.05, +0.78] | 18 / 12 / 10 |
| WC-MR | satisfied targets | +54 [+38, +72] | +1.35 [+0.95, +1.80] | 27 / 13 / 0 |
| WC-MR | physical procedures | -529 [-560, -498] | -13.22 [-14.00, -12.45] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -623 [-656, -591] | -15.57 [-16.40, -14.78] | 0 / 0 / 40 |
| WC-WD | timely keys | +19 [-1, +40] | +0.47 [-0.03, +1.00] | 19 / 9 / 12 |
| WC-WD | satisfied targets | +150 [+126, +175] | +3.75 [+3.15, +4.38] | 39 / 1 / 0 |
| WC-WD | physical procedures | -421 [-459, -383] | -10.53 [-11.47, -9.57] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -619 [-655, -584] | -15.47 [-16.38, -14.60] | 0 / 0 / 40 |

## 7. Held-out test seeds (40 traces per law) - Tuned T2: WC's training-selected planned start shared by WD, MR, MRF and WC - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | - | 50 |
| WD | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | - | 50 |
| MR | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 0 | 50 |
| MRF | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 9 | 50 |
| WC | 40 | 1,920 | 1,870 | 2,176 / 2,364 | 3,240 | 1,901 | 19 | - | 50 |

Decomposition: timely keys: WD 1,870 / MR 1,870 / MRF 1,870 / WC 1,870 (WC-WD +0, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 2,176 / MR 2,176 / MRF 2,176 / WC 2,176 (WC-WD +0, paired interval includes 0 (or zero), so no fraction is reported); physical procedures WD 3,259 / MR 3,259 / MRF 3,259 / WC 3,240; dedicated syncs WD 1,920 / MR 1,920 / MRF 1,920 / WC 1,901.

Relocations: MR 0 admitted, 19 refused attempts (relocation_ineligible 1, relocation_near_due 18); MRF 9 admitted, 10 refused attempts (flex_no_plan 9, relocation_ineligible 1) (flex_no_plan causes: replacement_refused_rc7 9; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 9; due' later / earlier / equal to the old due: 9 / 0 / 0 (median shift 810 ms); requalified 9, due advanced by the search 9; relocated & timely 9, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 255 ms, MRF 255.5 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +0 [-3, +3] | +0.00 [-0.07, +0.07] | 1 / 38 / 1 |
| WC-MRF | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MRF | physical procedures | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-MRF | dedicated synchronizations | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| MRF-WD | timely keys | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-WD | physical procedures | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-WD | dedicated synchronizations | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-MR | timely keys | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-MR | physical procedures | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MRF-MR | dedicated synchronizations | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MR | timely keys | +0 [-3, +3] | +0.00 [-0.07, +0.07] | 1 / 38 / 1 |
| WC-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MR | physical procedures | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-MR | dedicated synchronizations | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-WD | timely keys | +0 [-3, +3] | +0.00 [-0.07, +0.07] | 1 / 38 / 1 |
| WC-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | physical procedures | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-WD | dedicated synchronizations | -19 [-27, -11] | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |

## 8. Original held-out seeds (20 traces per law; additional comparison) - Primary: preset planned starts (ED 40 ms; WD/MR/MRF/WC 900 ms) - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | - | 0 |
| WD | 900 | 1,176 | 1,176 | 1,129 / 1,173 | 1,842 | 1,176 | 0 | - | 0 |
| MR | 900 | 1,176 | 1,176 | 1,144 / 1,173 | 1,859 | 1,176 | 0 | 43 | 0 |
| MRF | 900 | 1,164 | 1,164 | 1,169 / 1,173 | 1,889 | 1,164 | 0 | 209 | 0 |
| WC | 900 | 1,132 | 1,132 | 1,173 / 1,173 | 1,674 | 937 | 195 | - | 0 |

Decomposition: timely keys: WD 1,176 / MR 1,176 / MRF 1,164 / WC 1,132 (MRF-WD -12 = 27% of WC-WD -44 (MR: -0%)); satisfied targets: WD 1,129 / MR 1,144 / MRF 1,169 / WC 1,173 (MRF-WD +40 = 91% of WC-WD +44 (MR: 34%)); physical procedures WD 1,842 / MR 1,859 / MRF 1,889 / WC 1,674; dedicated syncs WD 1,176 / MR 1,176 / MRF 1,164 / WC 937.

Relocations: MR 43 admitted, 1049 refused attempts (relocation_core_5 29, relocation_core_8 2, relocation_ineligible 117, relocation_near_due 901); MRF 209 admitted, 196 refused attempts (flex_no_plan 84, relocation_ineligible 109, relocation_used 3) (flex_no_plan causes: movement_refused_rc5 56, movement_refused_rc8 25, replacement_refused_rc7 3; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 171; due' later / earlier / equal to the old due: 186 / 23 / 0 (median shift 363 ms); requalified 209, due advanced by the search 209; relocated & timely 209, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,107 ms, MRF 1,103 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | -32 [-49, -16] | -1.60 [-2.45, -0.80] | 3 / 3 / 14 |
| WC-MRF | satisfied targets | +4 [+0, +9] | +0.20 [+0.00, +0.45] | 3 / 17 / 0 |
| WC-MRF | physical procedures | -215 [-244, -188] | -10.75 [-12.20, -9.40] | 0 / 0 / 20 |
| WC-MRF | dedicated synchronizations | -227 [-252, -205] | -11.35 [-12.60, -10.25] | 0 / 0 / 20 |
| MRF-WD | timely keys | -12 [-26, +1] | -0.60 [-1.30, +0.05] | 4 / 7 / 9 |
| MRF-WD | satisfied targets | +40 [+26, +55] | +2.00 [+1.30, +2.75] | 16 / 4 / 0 |
| MRF-WD | physical procedures | +47 [+26, +68] | +2.35 [+1.30, +3.40] | 16 / 2 / 2 |
| MRF-WD | dedicated synchronizations | -12 [-26, +1] | -0.60 [-1.30, +0.05] | 4 / 7 / 9 |
| MRF-MR | timely keys | -12 [-27, +2] | -0.60 [-1.35, +0.10] | 5 / 6 / 9 |
| MRF-MR | satisfied targets | +25 [+14, +37] | +1.25 [+0.70, +1.85] | 12 / 8 / 0 |
| MRF-MR | physical procedures | +30 [+14, +46] | +1.50 [+0.70, +2.30] | 14 / 4 / 2 |
| MRF-MR | dedicated synchronizations | -12 [-27, +2] | -0.60 [-1.35, +0.10] | 5 / 6 / 9 |
| WC-MR | timely keys | -44 [-57, -31] | -2.20 [-2.85, -1.55] | 1 / 2 / 17 |
| WC-MR | satisfied targets | +29 [+18, +41] | +1.45 [+0.90, +2.05] | 14 / 6 / 0 |
| WC-MR | physical procedures | -185 [-215, -157] | -9.25 [-10.75, -7.85] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -239 [-263, -216] | -11.95 [-13.15, -10.80] | 0 / 0 / 20 |
| WC-WD | timely keys | -44 [-57, -30] | -2.20 [-2.85, -1.50] | 1 / 2 / 17 |
| WC-WD | satisfied targets | +44 [+31, +58] | +2.20 [+1.55, +2.90] | 17 / 3 / 0 |
| WC-WD | physical procedures | -168 [-201, -136] | -8.40 [-10.05, -6.80] | 0 / 0 / 20 |
| WC-WD | dedicated synchronizations | -239 [-263, -216] | -11.95 [-13.15, -10.80] | 0 / 0 / 20 |

## 9. Original held-out seeds (20 traces per law; additional comparison) - Primary: preset planned starts (ED 40 ms; WD/MR/MRF/WC 900 ms) - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | - | 24 |
| WD | 900 | 634 | 598 | 750 / 1,173 | 933 | 615 | 0 | - | 36 |
| MR | 900 | 612 | 575 | 740 / 1,173 | 908 | 592 | 0 | 21 | 37 |
| MRF | 900 | 565 | 525 | 727 / 1,173 | 870 | 540 | 0 | 94 | 40 |
| WC | 900 | 724 | 687 | 872 / 1,173 | 1,025 | 576 | 126 | - | 37 |

Decomposition: timely keys: WD 598 / MR 575 / MRF 525 / WC 687 (WC-WD +89, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 750 / MR 740 / MRF 727 / WC 872 (MRF-WD -23 = -19% of WC-WD +122 (MR: -8%)); physical procedures WD 933 / MR 908 / MRF 870 / WC 1,025; dedicated syncs WD 615 / MR 592 / MRF 540 / WC 576.

Relocations: MR 21 admitted, 549 refused attempts (relocation_core_5 14, relocation_ineligible 66, relocation_near_due 469); MRF 94 admitted, 121 refused attempts (flex_no_plan 59, relocation_ineligible 60, relocation_used 2) (flex_no_plan causes: movement_refused_rc5 26, movement_refused_rc8 17, replacement_refused_rc10 13, replacement_refused_rc7 3; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 74; due' later / earlier / equal to the old due: 83 / 11 / 0 (median shift 394 ms); requalified 93, due advanced by the search 91; relocated & timely 86, relocated & FAILED 8; fallback blocked by a pending relocation 1. Median key delay: MR 1,117 ms, MRF 1,114 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +162 [+7, +335] | +8.10 [+0.35, +16.75] | 10 / 1 / 9 |
| WC-MRF | satisfied targets | +145 [+48, +258] | +7.25 [+2.40, +12.90] | 16 / 3 / 1 |
| WC-MRF | physical procedures | +155 [-67, +405] | +7.75 [-3.35, +20.25] | 7 / 2 / 11 |
| WC-MRF | dedicated synchronizations | +36 [-106, +195] | +1.80 [-5.30, +9.75] | 6 / 0 / 14 |
| MRF-WD | timely keys | -73 [-136, -20] | -3.65 [-6.80, -1.00] | 1 / 8 / 11 |
| MRF-WD | satisfied targets | -23 [-96, +41] | -1.15 [-4.80, +2.05] | 11 / 5 / 4 |
| MRF-WD | physical procedures | -63 [-167, +25] | -3.15 [-8.35, +1.25] | 12 / 4 / 4 |
| MRF-WD | dedicated synchronizations | -75 [-139, -21] | -3.75 [-6.95, -1.05] | 1 / 8 / 11 |
| MRF-MR | timely keys | -50 [-100, -9] | -2.50 [-5.00, -0.45] | 1 / 8 / 11 |
| MRF-MR | satisfied targets | -13 [-83, +45] | -0.65 [-4.15, +2.25] | 12 / 5 / 3 |
| MRF-MR | physical procedures | -38 [-122, +31] | -1.90 [-6.10, +1.55] | 13 / 4 / 3 |
| MRF-MR | dedicated synchronizations | -52 [-104, -9] | -2.60 [-5.20, -0.45] | 1 / 8 / 11 |
| WC-MR | timely keys | +112 [-37, +270] | +5.60 [-1.85, +13.50] | 9 / 2 / 9 |
| WC-MR | satisfied targets | +132 [+34, +236] | +6.60 [+1.70, +11.80] | 16 / 2 / 2 |
| WC-MR | physical procedures | +117 [-92, +339] | +5.85 [-4.60, +16.95] | 8 / 1 / 11 |
| WC-MR | dedicated synchronizations | -16 [-147, +122] | -0.80 [-7.35, +6.10] | 6 / 0 / 14 |
| WC-WD | timely keys | +89 [-72, +256] | +4.45 [-3.60, +12.80] | 8 / 3 / 9 |
| WC-WD | satisfied targets | +122 [+14, +234] | +6.10 [+0.70, +11.70] | 15 / 2 / 3 |
| WC-WD | physical procedures | +92 [-136, +330] | +4.60 [-6.80, +16.50] | 8 / 2 / 10 |
| WC-WD | dedicated synchronizations | -39 [-181, +107] | -1.95 [-9.05, +5.35] | 6 / 0 / 14 |

## 10. Original held-out seeds (20 traces per law; additional comparison) - Tuned T1: each waiting mode at its own training-selected planned start - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | - | 0 |
| WD | 900 | 1,176 | 1,176 | 1,129 / 1,173 | 1,842 | 1,176 | 0 | - | 0 |
| MR | 1500 | 1,175 | 1,175 | 1,144 / 1,173 | 1,857 | 1,175 | 0 | 118 | 0 |
| MRF | 900 | 1,164 | 1,164 | 1,169 / 1,173 | 1,889 | 1,164 | 0 | 209 | 0 |
| WC | 1500 | 1,181 | 1,181 | 1,173 / 1,173 | 1,619 | 889 | 292 | - | 0 |

Decomposition: timely keys: WD 1,176 / MR 1,175 / MRF 1,164 / WC 1,181 (WC-WD +5, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 1,129 / MR 1,144 / MRF 1,169 / WC 1,173 (MRF-WD +40 = 91% of WC-WD +44 (MR: 34%)); physical procedures WD 1,842 / MR 1,857 / MRF 1,889 / WC 1,619; dedicated syncs WD 1,176 / MR 1,175 / MRF 1,164 / WC 889.

Relocations: MR 118 admitted, 1767 refused attempts (relocation_core_5 337, relocation_core_8 35, relocation_ineligible 260, relocation_near_due 1079, relocation_used 56); MRF 209 admitted, 196 refused attempts (flex_no_plan 84, relocation_ineligible 109, relocation_used 3) (flex_no_plan causes: movement_refused_rc5 56, movement_refused_rc8 25, replacement_refused_rc7 3; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 171; due' later / earlier / equal to the old due: 186 / 23 / 0 (median shift 363 ms); requalified 209, due advanced by the search 209; relocated & timely 209, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,698 ms, MRF 1,103 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +17 [+3, +31] | +0.85 [+0.15, +1.55] | 9 / 8 / 3 |
| WC-MRF | satisfied targets | +4 [+0, +9] | +0.20 [+0.00, +0.45] | 3 / 17 / 0 |
| WC-MRF | physical procedures | -270 [-309, -233] | -13.50 [-15.45, -11.65] | 0 / 0 / 20 |
| WC-MRF | dedicated synchronizations | -275 [-311, -242] | -13.75 [-15.55, -12.10] | 0 / 0 / 20 |
| MRF-WD | timely keys | -12 [-26, +1] | -0.60 [-1.30, +0.05] | 4 / 7 / 9 |
| MRF-WD | satisfied targets | +40 [+26, +55] | +2.00 [+1.30, +2.75] | 16 / 4 / 0 |
| MRF-WD | physical procedures | +47 [+26, +68] | +2.35 [+1.30, +3.40] | 16 / 2 / 2 |
| MRF-WD | dedicated synchronizations | -12 [-26, +1] | -0.60 [-1.30, +0.05] | 4 / 7 / 9 |
| MRF-MR | timely keys | -11 [-25, +2] | -0.55 [-1.25, +0.10] | 4 / 8 / 8 |
| MRF-MR | satisfied targets | +25 [+13, +37] | +1.25 [+0.65, +1.85] | 14 / 5 / 1 |
| MRF-MR | physical procedures | +32 [+9, +55] | +1.60 [+0.45, +2.75] | 13 / 3 / 4 |
| MRF-MR | dedicated synchronizations | -11 [-25, +2] | -0.55 [-1.25, +0.10] | 4 / 8 / 8 |
| WC-MR | timely keys | +6 [-1, +14] | +0.30 [-0.05, +0.70] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +29 [+20, +39] | +1.45 [+1.00, +1.95] | 15 / 5 / 0 |
| WC-MR | physical procedures | -238 [-273, -204] | -11.90 [-13.65, -10.20] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -286 [-319, -254] | -14.30 [-15.95, -12.70] | 0 / 0 / 20 |
| WC-WD | timely keys | +5 [-5, +15] | +0.25 [-0.25, +0.75] | 7 / 7 / 6 |
| WC-WD | satisfied targets | +44 [+31, +58] | +2.20 [+1.55, +2.90] | 17 / 3 / 0 |
| WC-WD | physical procedures | -223 [-268, -182] | -11.15 [-13.40, -9.10] | 0 / 0 / 20 |
| WC-WD | dedicated synchronizations | -287 [-325, -251] | -14.35 [-16.25, -12.55] | 0 / 0 / 20 |

## 11. Original held-out seeds (20 traces per law; additional comparison) - Tuned T1: each waiting mode at its own training-selected planned start - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | - | 24 |
| WD | 100 | 943 | 919 | 1,053 / 1,173 | 1,579 | 942 | 0 | - | 24 |
| MR | 100 | 943 | 919 | 1,053 / 1,173 | 1,579 | 942 | 0 | 0 | 24 |
| MRF | 100 | 942 | 918 | 1,053 / 1,173 | 1,578 | 941 | 0 | 14 | 24 |
| WC | 40 | 947 | 923 | 1,053 / 1,173 | 1,571 | 935 | 11 | - | 24 |

Decomposition: timely keys: WD 919 / MR 919 / MRF 918 / WC 923 (WC-WD +4, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 1,053 / MR 1,053 / MRF 1,053 / WC 1,053 (WC-WD +0, paired interval includes 0 (or zero), so no fraction is reported); physical procedures WD 1,579 / MR 1,579 / MRF 1,578 / WC 1,571; dedicated syncs WD 942 / MR 942 / MRF 941 / WC 935.

Relocations: MR 0 admitted, 22 refused attempts (relocation_near_due 22); MRF 14 admitted, 7 refused attempts (flex_no_plan 7) (flex_no_plan causes: replacement_refused_rc7 7; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 14; due' later / earlier / equal to the old due: 14 / 0 / 0 (median shift 775 ms); requalified 14, due advanced by the search 14; relocated & timely 14, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 322 ms, MRF 324.5 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +5 [-1, +11] | +0.25 [-0.05, +0.55] | 6 / 12 / 2 |
| WC-MRF | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MRF | physical procedures | -7 [-14, -1] | -0.35 [-0.70, -0.05] | 1 / 13 / 6 |
| WC-MRF | dedicated synchronizations | -6 [-12, -1] | -0.30 [-0.60, -0.05] | 1 / 13 / 6 |
| MRF-WD | timely keys | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| MRF-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MRF-WD | physical procedures | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| MRF-WD | dedicated synchronizations | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| MRF-MR | timely keys | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| MRF-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MRF-MR | physical procedures | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| MRF-MR | dedicated synchronizations | -1 [-4, +2] | -0.05 [-0.20, +0.10] | 1 / 17 / 2 |
| WC-MR | timely keys | +4 [-2, +10] | +0.20 [-0.10, +0.50] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MR | physical procedures | -8 [-15, -2] | -0.40 [-0.75, -0.10] | 1 / 12 / 7 |
| WC-MR | dedicated synchronizations | -7 [-13, -1] | -0.35 [-0.65, -0.05] | 1 / 12 / 7 |
| WC-WD | timely keys | +4 [-2, +10] | +0.20 [-0.10, +0.50] | 5 / 13 / 2 |
| WC-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | physical procedures | -8 [-15, -2] | -0.40 [-0.75, -0.10] | 1 / 12 / 7 |
| WC-WD | dedicated synchronizations | -7 [-13, -1] | -0.35 [-0.65, -0.05] | 1 / 12 / 7 |

## 12. Original held-out seeds (20 traces per law; additional comparison) - Tuned T2: WC's training-selected planned start shared by WD, MR, MRF and WC - bounded law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | - | 0 |
| WD | 1500 | 1,180 | 1,180 | 1,094 / 1,173 | 1,802 | 1,180 | 0 | - | 0 |
| MR | 1500 | 1,175 | 1,175 | 1,144 / 1,173 | 1,857 | 1,175 | 0 | 118 | 0 |
| MRF | 1500 | 1,144 | 1,144 | 1,164 / 1,173 | 1,861 | 1,144 | 0 | 237 | 0 |
| WC | 1500 | 1,181 | 1,181 | 1,173 / 1,173 | 1,619 | 889 | 292 | - | 0 |

Decomposition: timely keys: WD 1,180 / MR 1,175 / MRF 1,144 / WC 1,181 (WC-WD +1, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 1,094 / MR 1,144 / MRF 1,164 / WC 1,173 (MRF-WD +70 = 89% of WC-WD +79 (MR: 63%)); physical procedures WD 1,802 / MR 1,857 / MRF 1,861 / WC 1,619; dedicated syncs WD 1,180 / MR 1,175 / MRF 1,144 / WC 889.

Relocations: MR 118 admitted, 1767 refused attempts (relocation_core_5 337, relocation_core_8 35, relocation_ineligible 260, relocation_near_due 1079, relocation_used 56); MRF 237 admitted, 724 refused attempts (flex_no_plan 443, relocation_ineligible 230, relocation_used 51) (flex_no_plan causes: movement_refused_rc5 288, movement_refused_rc8 59, replacement_refused_rc5 87, replacement_refused_rc7 9; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 118; due' later / earlier / equal to the old due: 129 / 108 / 0 (median shift 39 ms); requalified 237, due advanced by the search 232; relocated & timely 237, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 1,698 ms, MRF 1,687 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +37 [+24, +50] | +1.85 [+1.20, +2.50] | 18 / 1 / 1 |
| WC-MRF | satisfied targets | +9 [+4, +14] | +0.45 [+0.20, +0.70] | 8 / 12 / 0 |
| WC-MRF | physical procedures | -242 [-274, -210] | -12.10 [-13.70, -10.50] | 0 / 0 / 20 |
| WC-MRF | dedicated synchronizations | -255 [-286, -224] | -12.75 [-14.30, -11.20] | 0 / 0 / 20 |
| MRF-WD | timely keys | -36 [-52, -22] | -1.80 [-2.60, -1.10] | 0 / 5 / 15 |
| MRF-WD | satisfied targets | +70 [+54, +87] | +3.50 [+2.70, +4.35] | 20 / 0 / 0 |
| MRF-WD | physical procedures | +59 [+34, +85] | +2.95 [+1.70, +4.25] | 14 / 3 / 3 |
| MRF-WD | dedicated synchronizations | -36 [-52, -22] | -1.80 [-2.60, -1.10] | 0 / 5 / 15 |
| MRF-MR | timely keys | -31 [-45, -19] | -1.55 [-2.25, -0.95] | 0 / 5 / 15 |
| MRF-MR | satisfied targets | +20 [+13, +28] | +1.00 [+0.65, +1.40] | 13 / 7 / 0 |
| MRF-MR | physical procedures | +4 [-13, +25] | +0.20 [-0.65, +1.25] | 5 / 9 / 6 |
| MRF-MR | dedicated synchronizations | -31 [-45, -19] | -1.55 [-2.25, -0.95] | 0 / 5 / 15 |
| WC-MR | timely keys | +6 [-1, +14] | +0.30 [-0.05, +0.70] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +29 [+20, +39] | +1.45 [+1.00, +1.95] | 15 / 5 / 0 |
| WC-MR | physical procedures | -238 [-273, -204] | -11.90 [-13.65, -10.20] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -286 [-319, -254] | -14.30 [-15.95, -12.70] | 0 / 0 / 20 |
| WC-WD | timely keys | +1 [-8, +10] | +0.05 [-0.40, +0.50] | 5 / 10 / 5 |
| WC-WD | satisfied targets | +79 [+62, +98] | +3.95 [+3.10, +4.90] | 20 / 0 / 0 |
| WC-WD | physical procedures | -183 [-225, -142] | -9.15 [-11.25, -7.10] | 0 / 1 / 19 |
| WC-WD | dedicated synchronizations | -291 [-325, -259] | -14.55 [-16.25, -12.95] | 0 / 0 / 20 |

## 13. Original held-out seeds (20 traces per law; additional comparison) - Tuned T2: WC's training-selected planned start shared by WD, MR, MRF and WC - tail law

| Mode | Planned start ms | Accepted | Timely keys | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Relocations | FAILED tasks |
|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | - | 24 |
| WD | 40 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | - | 24 |
| MR | 40 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 0 | 24 |
| MRF | 40 | 944 | 920 | 1,053 / 1,173 | 1,579 | 943 | 0 | 4 | 24 |
| WC | 40 | 947 | 923 | 1,053 / 1,173 | 1,571 | 935 | 11 | - | 24 |

Decomposition: timely keys: WD 921 / MR 921 / MRF 920 / WC 923 (WC-WD +2, paired interval includes 0 (or zero), so no fraction is reported); satisfied targets: WD 1,053 / MR 1,053 / MRF 1,053 / WC 1,053 (WC-WD +0, paired interval includes 0 (or zero), so no fraction is reported); physical procedures WD 1,580 / MR 1,580 / MRF 1,579 / WC 1,571; dedicated syncs WD 944 / MR 944 / MRF 943 / WC 935.

Relocations: MR 0 admitted, 9 refused attempts (relocation_near_due 9); MRF 4 admitted, 5 refused attempts (flex_no_plan 5) (flex_no_plan causes: replacement_refused_rc7 5; MR's rule would have admitted 0 of them). MRF admissions whose envelope ends after the old due: 4; due' later / earlier / equal to the old due: 4 / 0 / 0 (median shift 808.5 ms); requalified 4, due advanced by the search 4; relocated & timely 4, relocated & FAILED 0; fallback blocked by a pending relocation 0. Median key delay: MR 262 ms, MRF 263 ms.

| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MRF | timely keys | +3 [+0, +6] | +0.15 [+0.00, +0.30] | 3 / 17 / 0 |
| WC-MRF | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MRF | physical procedures | -8 [-12, -4] | -0.40 [-0.60, -0.20] | 0 / 12 / 8 |
| WC-MRF | dedicated synchronizations | -8 [-12, -4] | -0.40 [-0.60, -0.20] | 0 / 12 / 8 |
| MRF-WD | timely keys | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| MRF-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MRF-WD | physical procedures | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| MRF-WD | dedicated synchronizations | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| MRF-MR | timely keys | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| MRF-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MRF-MR | physical procedures | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| MRF-MR | dedicated synchronizations | -1 [-3, +0] | -0.05 [-0.15, +0.00] | 0 / 19 / 1 |
| WC-MR | timely keys | +2 [+0, +5] | +0.10 [+0.00, +0.25] | 2 / 18 / 0 |
| WC-MR | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MR | physical procedures | -9 [-13, -5] | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| WC-MR | dedicated synchronizations | -9 [-13, -5] | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| WC-WD | timely keys | +2 [+0, +5] | +0.10 [+0.00, +0.25] | 2 / 18 / 0 |
| WC-WD | satisfied targets | +0 [+0, +0] | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | physical procedures | -9 [-13, -5] | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| WC-WD | dedicated synchronizations | -9 [-13, -5] | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |

## 14. Opportunity sparsity (test seeds; ED 40 ms, WD/MR/MRF/WC 900 ms)

Arms: **assoc** = thin the eligible flag of every ASSOCIATED request (origin_key set) only; background requests unchanged (primary); **all** = thin associated requests as in the primary arm AND background requests (all eligible in the generator) with keep probability p, so the eligible fraction of ALL requests is about p (secondary, planned). p = 0.85 is the unthinned main test cell.

Check: ED and WD cells are identical to the unthinned cells for every arm, law and p: yes.

**Arm assoc, bounded law** - timely keys / satisfied targets / physical procedures / dedicated syncs

| p (realized assoc / all eligible) | ED | WD | MR (reloc.) | MRF (reloc.) | WC | WC consumed / accepted | WC without dedicated sync / accepted | WC rides assoc / bg |
|---|---|---|---|---|---|---|---|---|
| 0.10 (0.111 / 0.381) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,338 / 2,281 / 3,741 / 2,338 (44) | 2,328 / 2,326 / 3,789 / 2,328 (224) | 2,198 / 2,361 / 3,553 / 2,038 | 160 / 2,198 = 7.3% | 7.3% | 36 / 124 |
| 0.25 (0.276 / 0.495) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,339 / 2,283 / 3,744 / 2,339 (50) | 2,325 / 2,330 / 3,788 / 2,325 (270) | 2,209 / 2,361 / 3,510 / 1,995 | 214 / 2,209 = 9.7% | 9.7% | 89 / 125 |
| 0.50 (0.517 / 0.663) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,340 / 2,287 / 3,749 / 2,340 (59) | 2,327 / 2,340 / 3,796 / 2,327 (334) | 2,220 / 2,362 / 3,461 / 1,945 | 275 / 2,220 = 12.4% | 12.4% | 154 / 121 |
| 0.85 (0.859 / 0.902) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,342 / 2,290 / 3,757 / 2,342 (70) | 2,323 / 2,348 / 3,808 / 2,323 (435) | 2,245 / 2,364 / 3,377 / 1,857 | 388 / 2,245 = 17.3% | 17.3% | 270 / 118 |

| p | Contrast | Timely keys | Satisfied targets | Physical procedures | Dedicated syncs |
|---|---|---|---|---|---|
| 0.10 | WC-MRF | -130 [-152, -108] | +35 [+23, +48] | -236 [-263, -207] | -290 [-317, -263] |
| 0.10 | WC-ED | -19 [-41, +3] | -3 [-7, +0] | -185 [-212, -158] | -179 [-207, -151] |
| 0.10 | MRF-WD | -10 [-21, +1] | +62 [+44, +81] | +72 [+52, +94] | -10 [-21, +1] |
| 0.10 | WC-WD | -140 [-159, -122] | +97 [+77, +118] | -164 [-193, -134] | -300 [-326, -274] |
| 0.25 | WC-MRF | -116 [-137, -96] | +31 [+20, +42] | -278 [-302, -253] | -330 [-356, -303] |
| 0.25 | WC-ED | -8 [-30, +12] | -3 [-7, +0] | -228 [-254, -202] | -222 [-248, -195] |
| 0.25 | MRF-WD | -13 [-24, -2] | +66 [+48, +85] | +71 [+49, +95] | -13 [-24, -2] |
| 0.25 | WC-WD | -129 [-148, -112] | +97 [+77, +118] | -207 [-236, -178] | -343 [-370, -315] |
| 0.50 | WC-MRF | -107 [-128, -86] | +22 [+11, +33] | -335 [-360, -309] | -382 [-412, -352] |
| 0.50 | WC-ED | +3 [-20, +25] | -2 [-5, +0] | -277 [-305, -250] | -272 [-300, -245] |
| 0.50 | MRF-WD | -11 [-22, +0] | +76 [+58, +96] | +79 [+59, +102] | -11 [-22, +0] |
| 0.50 | WC-WD | -118 [-136, -100] | +98 [+78, +119] | -256 [-287, -225] | -393 [-423, -364] |
| 0.85 | WC-MRF | -78 [-100, -57] | +16 [+8, +25] | -431 [-464, -398] | -466 [-499, -432] |
| 0.85 | WC-ED | +28 [+5, +50] | +0 [+0, +0] | -361 [-390, -332] | -360 [-387, -333] |
| 0.85 | MRF-WD | -15 [-27, -3] | +84 [+65, +105] | +91 [+65, +118] | -15 [-27, -3] |
| 0.85 | WC-WD | -93 [-112, -76] | +100 [+80, +121] | -340 [-371, -309] | -481 [-515, -447] |

**Arm assoc, tail law** - timely keys / satisfied targets / physical procedures / dedicated syncs

| p (realized assoc / all eligible) | ED | WD | MR (reloc.) | MRF (reloc.) | WC | WC consumed / accepted | WC without dedicated sync / accepted | WC rides assoc / bg |
|---|---|---|---|---|---|---|---|---|
| 0.10 (0.107 / 0.378) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 892 / 1,276 / 1,429 / 917 (21) | 871 / 1,289 / 1,418 / 896 (94) | 1,016 / 1,504 / 1,679 / 953 | 88 / 1,091 = 8.1% | 12.6% | 28 / 60 |
| 0.25 (0.255 / 0.481) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 892 / 1,278 / 1,430 / 917 (22) | 869 / 1,284 / 1,415 / 894 (103) | 1,019 / 1,502 / 1,667 / 941 | 103 / 1,093 = 9.4% | 13.9% | 44 / 59 |
| 0.50 (0.518 / 0.664) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 891 / 1,282 / 1,433 / 916 (25) | 864 / 1,275 / 1,417 / 889 (145) | 1,062 / 1,533 / 1,683 / 931 | 157 / 1,136 = 13.8% | 18.0% | 101 / 56 |
| 0.85 (0.859 / 0.902) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 890 / 1,284 / 1,435 / 915 (31) | 893 / 1,334 / 1,490 / 917 (192) | 1,081 / 1,570 / 1,674 / 910 | 203 / 1,160 = 17.5% | 21.6% | 155 / 48 |

| p | Contrast | Timely keys | Satisfied targets | Physical procedures | Dedicated syncs |
|---|---|---|---|---|---|
| 0.10 | WC-MRF | +145 [-32, +339] | +215 [+82, +372] | +261 [-28, +583] | +57 [-114, +242] |
| 0.10 | WC-ED | -854 [-1066, -643] | -672 [-862, -496] | -1,580 [-1932, -1232] | -967 [-1166, -769] |
| 0.10 | MRF-WD | +2 [-111, +125] | +33 [-39, +110] | +42 [-139, +239] | +1 [-113, +125] |
| 0.10 | WC-WD | +147 [-43, +346] | +248 [+103, +411] | +303 [-3, +621] | +58 [-122, +247] |
| 0.25 | WC-MRF | +150 [-29, +347] | +218 [+86, +375] | +252 [-36, +574] | +47 [-122, +230] |
| 0.25 | WC-ED | -851 [-1065, -638] | -674 [-865, -496] | -1,592 [-1943, -1245] | -979 [-1176, -783] |
| 0.25 | MRF-WD | +0 [-113, +123] | +28 [-46, +106] | +39 [-143, +236] | -1 [-115, +123] |
| 0.25 | WC-WD | +150 [-42, +350] | +246 [+100, +410] | +291 [-16, +611] | +46 [-134, +236] |
| 0.50 | WC-MRF | +198 [+13, +396] | +258 [+112, +427] | +266 [-26, +586] | +42 [-128, +223] |
| 0.50 | WC-ED | -808 [-1027, -593] | -643 [-833, -467] | -1,576 [-1922, -1234] | -989 [-1181, -800] |
| 0.50 | MRF-WD | -5 [-120, +119] | +19 [-79, +110] | +41 [-146, +239] | -6 [-122, +119] |
| 0.50 | WC-WD | +193 [+10, +388] | +277 [+133, +441] | +307 [+20, +617] | +36 [-131, +214] |
| 0.85 | WC-MRF | +188 [-24, +408] | +236 [+77, +419] | +184 [-156, +541] | -7 [-202, +193] |
| 0.85 | WC-ED | -789 [-1002, -581] | -606 [-777, -442] | -1,585 [-1913, -1266] | -1,010 [-1191, -834] |
| 0.85 | MRF-WD | +24 [-143, +207] | +78 [-57, +228] | +114 [-155, +412] | +22 [-148, +207] |
| 0.85 | WC-WD | +212 [+20, +417] | +314 [+156, +490] | +298 [+6, +607] | +15 [-157, +197] |

**Arm all, bounded law** - timely keys / satisfied targets / physical procedures / dedicated syncs

| p (realized assoc / all eligible) | ED | WD | MR (reloc.) | MRF (reloc.) | WC | WC consumed / accepted | WC without dedicated sync / accepted | WC rides assoc / bg |
|---|---|---|---|---|---|---|---|---|
| 0.10 (0.111 / 0.107) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,339 / 2,266 / 3,721 / 2,339 (7) | 2,334 / 2,280 / 3,731 / 2,334 (65) | 2,171 / 2,360 / 3,621 / 2,118 | 53 / 2,171 = 2.4% | 2.4% | 36 / 17 |
| 0.25 (0.276 / 0.272) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,340 / 2,269 / 3,727 / 2,340 (20) | 2,331 / 2,295 / 3,742 / 2,331 (142) | 2,187 / 2,360 / 3,566 / 2,065 | 122 / 2,187 = 5.6% | 5.6% | 91 / 31 |
| 0.50 (0.517 / 0.518) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,341 / 2,276 / 3,737 / 2,341 (40) | 2,328 / 2,324 / 3,770 / 2,328 (268) | 2,214 / 2,362 / 3,498 / 1,989 | 225 / 2,214 = 10.2% | 10.2% | 156 / 69 |
| 0.85 (0.859 / 0.902) | 2,217 / 2,364 / 3,738 / 2,217 | 2,338 / 2,264 / 3,717 / 2,338 | 2,342 / 2,290 / 3,757 / 2,342 (70) | 2,323 / 2,348 / 3,808 / 2,323 (435) | 2,245 / 2,364 / 3,377 / 1,857 | 388 / 2,245 = 17.3% | 17.3% | 270 / 118 |

| p | Contrast | Timely keys | Satisfied targets | Physical procedures | Dedicated syncs |
|---|---|---|---|---|---|
| 0.10 | WC-MRF | -163 [-182, -145] | +80 [+62, +99] | -110 [-139, -81] | -216 [-235, -198] |
| 0.10 | WC-ED | -46 [-68, -24] | -4 [-8, -1] | -117 [-140, -93] | -99 [-124, -73] |
| 0.10 | MRF-WD | -4 [-9, +0] | +16 [+6, +27] | +14 [+3, +25] | -4 [-9, +0] |
| 0.10 | WC-WD | -167 [-186, -149] | +96 [+77, +117] | -96 [-123, -68] | -220 [-240, -201] |
| 0.25 | WC-MRF | -144 [-162, -128] | +65 [+50, +81] | -176 [-199, -153] | -266 [-288, -245] |
| 0.25 | WC-ED | -30 [-51, -9] | -4 [-8, -1] | -172 [-195, -148] | -152 [-175, -128] |
| 0.25 | MRF-WD | -7 [-14, -1] | +31 [+20, +43] | +25 [+12, +38] | -7 [-14, -1] |
| 0.25 | WC-WD | -151 [-169, -134] | +96 [+77, +117] | -151 [-179, -123] | -273 [-296, -250] |
| 0.50 | WC-MRF | -114 [-132, -96] | +38 [+25, +51] | -272 [-299, -244] | -339 [-367, -311] |
| 0.50 | WC-ED | -3 [-26, +20] | -2 [-5, +0] | -240 [-267, -214] | -228 [-254, -203] |
| 0.50 | MRF-WD | -10 [-20, +1] | +60 [+45, +76] | +53 [+34, +73] | -10 [-20, +1] |
| 0.50 | WC-WD | -124 [-142, -107] | +98 [+78, +119] | -219 [-250, -187] | -349 [-378, -321] |
| 0.85 | WC-MRF | -78 [-100, -57] | +16 [+8, +25] | -431 [-464, -398] | -466 [-499, -432] |
| 0.85 | WC-ED | +28 [+5, +50] | +0 [+0, +0] | -361 [-390, -332] | -360 [-387, -333] |
| 0.85 | MRF-WD | -15 [-27, -3] | +84 [+65, +105] | +91 [+65, +118] | -15 [-27, -3] |
| 0.85 | WC-WD | -93 [-112, -76] | +100 [+80, +121] | -340 [-371, -309] | -481 [-515, -447] |

**Arm all, tail law** - timely keys / satisfied targets / physical procedures / dedicated syncs

| p (realized assoc / all eligible) | ED | WD | MR (reloc.) | MRF (reloc.) | WC | WC consumed / accepted | WC without dedicated sync / accepted | WC rides assoc / bg |
|---|---|---|---|---|---|---|---|---|
| 0.10 (0.107 / 0.104) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 869 / 1,259 / 1,379 / 895 (5) | 890 / 1,289 / 1,423 / 916 (35) | 911 / 1,423 / 1,553 / 903 | 30 / 988 = 3.0% | 8.6% | 25 / 5 |
| 0.25 (0.255 / 0.248) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 850 / 1,241 / 1,352 / 875 (9) | 868 / 1,266 / 1,396 / 893 (58) | 940 / 1,433 / 1,569 / 909 | 55 / 1,017 = 5.4% | 10.6% | 42 / 13 |
| 0.50 (0.518 / 0.520) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 892 / 1,278 / 1,428 / 917 (18) | 918 / 1,299 / 1,495 / 943 (125) | 1,009 / 1,477 / 1,615 / 905 | 130 / 1,085 = 12.0% | 16.6% | 102 / 28 |
| 0.85 (0.859 / 0.902) | 1,870 / 2,176 / 3,259 / 1,920 | 869 / 1,256 / 1,376 / 895 | 890 / 1,284 / 1,435 / 915 (31) | 893 / 1,334 / 1,490 / 917 (192) | 1,081 / 1,570 / 1,674 / 910 | 203 / 1,160 = 17.5% | 21.6% | 155 / 48 |

| p | Contrast | Timely keys | Satisfied targets | Physical procedures | Dedicated syncs |
|---|---|---|---|---|---|
| 0.10 | WC-MRF | +21 [-142, +196] | +134 [+20, +257] | +130 [-138, +418] | -13 [-175, +163] |
| 0.10 | WC-ED | -959 [-1166, -750] | -753 [-954, -563] | -1,706 [-2069, -1341] | -1,017 [-1223, -809] |
| 0.10 | MRF-WD | +21 [-10, +77] | +33 [+9, +71] | +47 [-2, +135] | +21 [-10, +77] |
| 0.10 | WC-WD | +42 [-128, +219] | +167 [+48, +294] | +177 [-100, +469] | +8 [-160, +183] |
| 0.25 | WC-MRF | +72 [-90, +247] | +167 [+49, +292] | +173 [-90, +458] | +16 [-144, +189] |
| 0.25 | WC-ED | -930 [-1135, -723] | -743 [-945, -553] | -1,690 [-2043, -1334] | -1,011 [-1209, -810] |
| 0.25 | MRF-WD | -1 [-63, +71] | +10 [-38, +58] | +20 [-76, +132] | -2 [-66, +71] |
| 0.25 | WC-WD | +71 [-105, +254] | +177 [+56, +303] | +193 [-90, +488] | +14 [-158, +196] |
| 0.50 | WC-MRF | +91 [-74, +271] | +178 [+64, +306] | +120 [-130, +392] | -38 [-195, +127] |
| 0.50 | WC-ED | -861 [-1076, -644] | -699 [-900, -509] | -1,644 [-1999, -1290] | -1,015 [-1210, -819] |
| 0.50 | MRF-WD | +49 [-52, +166] | +43 [-50, +131] | +119 [-42, +308] | +48 [-54, +166] |
| 0.50 | WC-WD | +140 [-30, +320] | +221 [+100, +348] | +239 [-27, +523] | +10 [-145, +176] |
| 0.85 | WC-MRF | +188 [-24, +408] | +236 [+77, +419] | +184 [-156, +541] | -7 [-202, +193] |
| 0.85 | WC-ED | -789 [-1002, -581] | -606 [-777, -442] | -1,585 [-1913, -1266] | -1,010 [-1191, -834] |
| 0.85 | MRF-WD | +24 [-143, +207] | +78 [-57, +228] | +114 [-155, +412] | +22 [-148, +207] |
| 0.85 | WC-WD | +212 [+20, +417] | +314 [+156, +490] | +298 [+6, +607] | +15 [-157, +197] |

## 15. Relocation diagnostics across all main cells

| Set / scheme / law | MRF due | MRF admitted | MRF refused (flex_no_plan) | beyond old due | due' later / earlier / same | requalified | search advanced | relocated timely / FAILED | MR due | MR admitted | MR near_due refusals |
|---|---|---|---|---|---|---|---|---|---|---|---|
| test/primary/bounded | 900 | 435 | 231 | 361 | 381 / 53 / 1 | 435 | 435 | 435 / 0 | 900 | 70 | 2105 |
| test/primary/tail | 900 | 192 | 159 | 167 | 176 / 16 / 0 | 182 | 180 | 177 / 15 | 900 | 31 | 1020 |
| test/tuned_T1_per_mode/bounded | 900 | 435 | 231 | 361 | 381 / 53 / 1 | 435 | 435 | 435 / 0 | 1500 | 282 | 2020 |
| test/tuned_T1_per_mode/tail | 100 | 37 | 5 | 37 | 37 / 0 / 0 | 36 | 36 | 35 / 2 | 100 | 0 | 45 |
| test/tuned_T2_shared_WC_due/bounded | 1500 | 536 | 1054 | 260 | 295 / 240 / 1 | 536 | 529 | 536 / 0 | 1500 | 282 | 2020 |
| test/tuned_T2_shared_WC_due/tail | 40 | 9 | 9 | 9 | 9 / 0 / 0 | 9 | 9 | 9 / 0 | 40 | 0 | 18 |
| original_holdout/primary/bounded | 900 | 209 | 84 | 171 | 186 / 23 / 0 | 209 | 209 | 209 / 0 | 900 | 43 | 901 |
| original_holdout/primary/tail | 900 | 94 | 59 | 74 | 83 / 11 / 0 | 93 | 91 | 86 / 8 | 900 | 21 | 469 |
| original_holdout/tuned_T1_per_mode/bounded | 900 | 209 | 84 | 171 | 186 / 23 / 0 | 209 | 209 | 209 / 0 | 1500 | 118 | 1079 |
| original_holdout/tuned_T1_per_mode/tail | 100 | 14 | 7 | 14 | 14 / 0 / 0 | 14 | 14 | 14 / 0 | 100 | 0 | 22 |
| original_holdout/tuned_T2_shared_WC_due/bounded | 1500 | 237 | 443 | 118 | 129 / 108 / 0 | 237 | 232 | 237 / 0 | 1500 | 118 | 1079 |
| original_holdout/tuned_T2_shared_WC_due/tail | 40 | 4 | 5 | 4 | 4 / 0 / 0 | 4 | 4 | 4 / 0 | 40 | 0 | 9 |

## 16. Descriptive sweep of planned starts on the test seeds

**bounded law** - timely keys / satisfied targets / physical procedures / dedicated syncs (WC consumed moves; MR/MRF relocations)

| Planned start ms | WD | MR | MRF | WC |
|---|---|---|---|---|
| ED 40 | 2,217 / 2,364 / 3,738 / 2,217 | | | |
| 40 | 2,217 / 2,364 / 3,738 / 2,217 | 2,217 / 2,364 / 3,738 / 2,217 (0) | 2,217 / 2,364 / 3,738 / 2,217 (9) | 2,220 / 2,364 / 3,721 / 2,200 (20) |
| 100 | 2,214 / 2,364 / 3,734 / 2,214 | 2,214 / 2,364 / 3,734 / 2,214 (0) | 2,217 / 2,364 / 3,737 / 2,217 (40) | 2,221 / 2,364 / 3,690 / 2,170 (51) |
| 300 | 2,141 / 2,364 / 3,650 / 2,141 | 2,141 / 2,364 / 3,650 / 2,141 (0) | 2,135 / 2,364 / 3,650 / 2,135 (114) | 2,154 / 2,364 / 3,537 / 2,018 (136) |
| 500 | 1,926 / 2,362 / 3,428 / 1,926 | 1,926 / 2,362 / 3,428 / 1,926 (0) | 1,922 / 2,364 / 3,437 / 1,922 (167) | 1,911 / 2,364 / 3,245 / 1,725 (186) |
| 700 | 2,142 / 2,335 / 3,609 / 2,142 | 2,142 / 2,335 / 3,609 / 2,142 (0) | 2,123 / 2,359 / 3,624 / 2,123 (278) | 2,111 / 2,364 / 3,346 / 1,826 (285) |
| 900 | 2,338 / 2,264 / 3,717 / 2,338 | 2,342 / 2,290 / 3,757 / 2,342 (70) | 2,323 / 2,348 / 3,808 / 2,323 (435) | 2,245 / 2,364 / 3,377 / 1,857 (388) |
| 1100 | 2,368 / 2,231 / 3,727 / 2,368 | 2,370 / 2,292 / 3,794 / 2,370 (155) | 2,282 / 2,354 / 3,782 / 2,282 (516) | 2,297 / 2,364 / 3,330 / 1,811 (486) |
| 1300 | 2,278 / 2,255 / 3,655 / 2,278 | 2,276 / 2,320 / 3,719 / 2,276 (174) | 2,183 / 2,356 / 3,675 / 2,183 (510) | 2,322 / 2,364 / 3,276 / 1,759 (563) |
| 1500 | 2,325 / 2,211 / 3,641 / 2,325 | 2,329 / 2,307 / 3,749 / 2,329 (282) | 2,263 / 2,348 / 3,733 / 2,263 (536) | 2,344 / 2,361 / 3,220 / 1,706 (638) |
| 1700 | 2,352 / 2,142 / 3,610 / 2,352 | 2,331 / 2,267 / 3,719 / 2,331 (368) | 2,338 / 2,320 / 3,777 / 2,338 (576) | 2,353 / 2,360 / 3,132 / 1,628 (725) |
| 1900 | 2,275 / 2,106 / 3,486 / 2,275 | 2,287 / 2,278 / 3,663 / 2,287 (419) | 2,289 / 2,330 / 3,741 / 2,289 (616) | 2,312 / 2,361 / 3,063 / 1,556 (756) |
| 2100 | 2,322 / 2,006 / 3,452 / 2,322 | 2,319 / 2,268 / 3,694 / 2,319 (499) | 2,332 / 2,310 / 3,762 / 2,332 (685) | 2,337 / 2,362 / 3,028 / 1,519 (818) |
| 2300 | 2,338 / 1,896 / 3,359 / 2,338 | 2,303 / 2,260 / 3,674 / 2,303 (569) | 2,307 / 2,294 / 3,724 / 2,307 (690) | 2,340 / 2,362 / 2,966 / 1,456 (884) |
| 2580 | 2,271 / 1,830 / 3,236 / 2,271 | 2,281 / 2,243 / 3,654 / 2,281 (669) | 2,283 / 2,229 / 3,639 / 2,283 (636) | 2,319 / 2,364 / 2,888 / 1,378 (941) |

**tail law** - timely keys / satisfied targets / physical procedures / dedicated syncs (WC consumed moves; MR/MRF relocations)

| Planned start ms | WD | MR | MRF | WC |
|---|---|---|---|---|
| ED 40 | 1,870 / 2,176 / 3,259 / 1,920 | | | |
| 40 | 1,870 / 2,176 / 3,259 / 1,920 | 1,870 / 2,176 / 3,259 / 1,920 (0) | 1,870 / 2,176 / 3,259 / 1,920 (9) | 1,870 / 2,176 / 3,240 / 1,901 (19) |
| 100 | 1,866 / 2,176 / 3,253 / 1,916 | 1,866 / 2,176 / 3,253 / 1,916 (0) | 1,849 / 2,159 / 3,215 / 1,897 (37) | 1,830 / 2,143 / 3,143 / 1,835 (46) |
| 300 | 1,543 / 1,891 / 2,674 / 1,582 | 1,543 / 1,891 / 2,674 / 1,582 (0) | 1,565 / 1,931 / 2,724 / 1,603 (93) | 1,544 / 1,934 / 2,599 / 1,489 (94) |
| 500 | 1,045 / 1,581 / 1,891 / 1,074 | 1,045 / 1,581 / 1,891 / 1,074 (0) | 1,086 / 1,653 / 1,978 / 1,113 (115) | 1,035 / 1,657 / 1,785 / 959 (104) |
| 700 | 961 / 1,442 / 1,620 / 987 | 961 / 1,442 / 1,620 / 987 (0) | 1,063 / 1,565 / 1,847 / 1,088 (164) | 1,014 / 1,594 / 1,656 / 888 (153) |
| 900 | 869 / 1,256 / 1,376 / 895 | 890 / 1,284 / 1,435 / 915 (31) | 893 / 1,334 / 1,490 / 917 (192) | 1,081 / 1,570 / 1,674 / 910 (203) |
| 1100 | 781 / 1,158 / 1,219 / 802 | 814 / 1,212 / 1,306 / 834 (64) | 824 / 1,323 / 1,391 / 846 (210) | 1,028 / 1,525 / 1,524 / 809 (243) |
| 1300 | 841 / 1,280 / 1,351 / 863 | 849 / 1,305 / 1,399 / 869 (65) | 892 / 1,481 / 1,559 / 915 (230) | 969 / 1,512 / 1,413 / 730 (266) |
| 1500 | 803 / 1,195 / 1,273 / 825 | 878 / 1,338 / 1,460 / 900 (116) | 851 / 1,413 / 1,461 / 874 (230) | 949 / 1,503 / 1,362 / 690 (284) |
| 1700 | 733 / 1,127 / 1,147 / 754 | 825 / 1,261 / 1,348 / 849 (147) | 834 / 1,343 / 1,393 / 855 (244) | 957 / 1,474 / 1,307 / 653 (328) |
| 1900 | 718 / 1,105 / 1,119 / 736 | 797 / 1,302 / 1,324 / 817 (168) | 807 / 1,349 / 1,380 / 826 (245) | 969 / 1,504 / 1,337 / 658 (336) |
| 2100 | 722 / 1,085 / 1,102 / 744 | 776 / 1,294 / 1,272 / 798 (192) | 786 / 1,349 / 1,352 / 806 (266) | 988 / 1,519 / 1,331 / 637 (377) |
| 2300 | 734 / 1,056 / 1,097 / 755 | 872 / 1,368 / 1,430 / 898 (229) | 846 / 1,395 / 1,428 / 868 (287) | 1,053 / 1,585 / 1,383 / 642 (441) |
| 2580 | 210 / 671 / 366 / 243 | 292 / 948 / 566 / 323 (127) | 300 / 955 / 581 / 334 (123) | 327 / 1,015 / 480 / 179 (189) |

## 17. Training grid used for tuning (training seeds only)

| Law | Mode | Due | Objective (timely + targets) | Timely | Targets | Physical procedures | Relocations |
|---|---|---|---|---|---|---|---|
| bounded | WD | 40 | 2,338 | 1,115 | 1,223 | 1,864 | - |
| bounded | WD | 100 | 2,336 | 1,113 | 1,223 | 1,862 | - |
| bounded | WD | 300 | 2,280 | 1,057 | 1,223 | 1,808 | - |
| bounded | WD | 500 | 2,173 | 950 | 1,223 | 1,699 | - |
| bounded | WD | 700 | 2,262 | 1,047 | 1,215 | 1,778 | - |
| bounded | WD | 900 **(T1)** | 2,344 | 1,170 | 1,174 | 1,856 | - |
| bounded | WD | 1100 | 2,320 | 1,176 | 1,144 | 1,832 | - |
| bounded | WD | 1300 | 2,292 | 1,131 | 1,161 | 1,810 | - |
| bounded | WD | 1500 | 2,296 | 1,163 | 1,133 | 1,821 | - |
| bounded | WD | 1700 | 2,281 | 1,182 | 1,099 | 1,795 | - |
| bounded | WD | 1900 | 2,233 | 1,134 | 1,099 | 1,743 | - |
| bounded | WD | 2100 | 2,216 | 1,168 | 1,048 | 1,710 | - |
| bounded | WD | 2300 | 2,185 | 1,184 | 1,001 | 1,668 | - |
| bounded | WD | 2580 | 2,130 | 1,127 | 1,003 | 1,626 | - |
| bounded | MR | 40 | 2,338 | 1,115 | 1,223 | 1,864 | 0 |
| bounded | MR | 100 | 2,336 | 1,113 | 1,223 | 1,862 | 0 |
| bounded | MR | 300 | 2,280 | 1,057 | 1,223 | 1,808 | 0 |
| bounded | MR | 500 | 2,173 | 950 | 1,223 | 1,699 | 0 |
| bounded | MR | 700 | 2,262 | 1,047 | 1,215 | 1,778 | 0 |
| bounded | MR | 900 | 2,353 | 1,167 | 1,186 | 1,862 | 29 |
| bounded | MR | 1100 | 2,360 | 1,170 | 1,190 | 1,875 | 74 |
| bounded | MR | 1300 | 2,326 | 1,129 | 1,197 | 1,842 | 83 |
| bounded | MR | 1500 **(T1)** | 2,361 | 1,163 | 1,198 | 1,884 | 135 |
| bounded | MR | 1700 | 2,353 | 1,170 | 1,183 | 1,872 | 161 |
| bounded | MR | 1900 | 2,328 | 1,134 | 1,194 | 1,843 | 191 |
| bounded | MR | 2100 | 2,338 | 1,164 | 1,174 | 1,844 | 228 |
| bounded | MR | 2300 | 2,337 | 1,174 | 1,163 | 1,846 | 264 |
| bounded | MR | 2580 | 2,309 | 1,137 | 1,172 | 1,819 | 305 |
| bounded | MRF | 40 | 2,338 | 1,115 | 1,223 | 1,864 | 3 |
| bounded | MRF | 100 | 2,337 | 1,114 | 1,223 | 1,863 | 17 |
| bounded | MRF | 300 | 2,278 | 1,055 | 1,223 | 1,806 | 55 |
| bounded | MRF | 500 | 2,175 | 952 | 1,223 | 1,700 | 76 |
| bounded | MRF | 700 | 2,270 | 1,048 | 1,222 | 1,790 | 117 |
| bounded | MRF | 900 **(T1)** | 2,379 | 1,159 | 1,220 | 1,891 | 186 |
| bounded | MRF | 1100 | 2,349 | 1,133 | 1,216 | 1,867 | 233 |
| bounded | MRF | 1300 | 2,307 | 1,091 | 1,216 | 1,825 | 231 |
| bounded | MRF | 1500 | 2,355 | 1,139 | 1,216 | 1,873 | 247 |
| bounded | MRF | 1700 | 2,376 | 1,173 | 1,203 | 1,893 | 265 |
| bounded | MRF | 1900 | 2,342 | 1,135 | 1,207 | 1,861 | 282 |
| bounded | MRF | 2100 | 2,358 | 1,163 | 1,195 | 1,876 | 323 |
| bounded | MRF | 2300 | 2,361 | 1,181 | 1,180 | 1,877 | 333 |
| bounded | MRF | 2580 | 2,306 | 1,138 | 1,168 | 1,818 | 299 |
| bounded | WC | 40 | 2,338 | 1,115 | 1,223 | 1,853 | - |
| bounded | WC | 100 | 2,334 | 1,111 | 1,223 | 1,837 | - |
| bounded | WC | 300 | 2,278 | 1,055 | 1,223 | 1,741 | - |
| bounded | WC | 500 | 2,170 | 947 | 1,223 | 1,611 | - |
| bounded | WC | 700 | 2,275 | 1,052 | 1,223 | 1,671 | - |
| bounded | WC | 900 | 2,336 | 1,113 | 1,223 | 1,685 | - |
| bounded | WC | 1100 | 2,374 | 1,151 | 1,223 | 1,676 | - |
| bounded | WC | 1300 | 2,381 | 1,159 | 1,222 | 1,650 | - |
| bounded | WC | 1500 **(T1)** | 2,401 | 1,178 | 1,223 | 1,640 | - |
| bounded | WC | 1700 | 2,394 | 1,173 | 1,221 | 1,589 | - |
| bounded | WC | 1900 | 2,372 | 1,149 | 1,223 | 1,547 | - |
| bounded | WC | 2100 | 2,386 | 1,164 | 1,222 | 1,512 | - |
| bounded | WC | 2300 | 2,397 | 1,175 | 1,222 | 1,482 | - |
| bounded | WC | 2580 | 2,378 | 1,155 | 1,223 | 1,439 | - |
| tail | WD | 40 | 2,034 | 927 | 1,107 | 1,592 | - |
| tail | WD | 100 **(T1)** | 2,055 | 934 | 1,121 | 1,609 | - |
| tail | WD | 300 | 1,930 | 846 | 1,084 | 1,492 | - |
| tail | WD | 500 | 1,380 | 541 | 839 | 986 | - |
| tail | WD | 700 | 1,256 | 498 | 758 | 858 | - |
| tail | WD | 900 | 1,211 | 498 | 713 | 808 | - |
| tail | WD | 1100 | 1,255 | 546 | 709 | 860 | - |
| tail | WD | 1300 | 1,242 | 523 | 719 | 848 | - |
| tail | WD | 1500 | 1,167 | 484 | 683 | 781 | - |
| tail | WD | 1700 | 1,148 | 490 | 658 | 762 | - |
| tail | WD | 1900 | 1,025 | 400 | 625 | 658 | - |
| tail | WD | 2100 | 1,068 | 443 | 625 | 665 | - |
| tail | WD | 2300 | 1,050 | 447 | 603 | 647 | - |
| tail | WD | 2580 | 460 | 108 | 352 | 194 | - |
| tail | MR | 40 | 2,034 | 927 | 1,107 | 1,592 | 0 |
| tail | MR | 100 **(T1)** | 2,055 | 934 | 1,121 | 1,609 | 0 |
| tail | MR | 300 | 1,930 | 846 | 1,084 | 1,492 | 0 |
| tail | MR | 500 | 1,380 | 541 | 839 | 986 | 0 |
| tail | MR | 700 | 1,256 | 498 | 758 | 858 | 0 |
| tail | MR | 900 | 1,232 | 507 | 725 | 826 | 15 |
| tail | MR | 1100 | 1,281 | 543 | 738 | 877 | 39 |
| tail | MR | 1300 | 1,290 | 527 | 763 | 874 | 43 |
| tail | MR | 1500 | 1,280 | 520 | 760 | 879 | 65 |
| tail | MR | 1700 | 1,221 | 504 | 717 | 826 | 74 |
| tail | MR | 1900 | 1,239 | 491 | 748 | 832 | 88 |
| tail | MR | 2100 | 1,233 | 489 | 744 | 815 | 104 |
| tail | MR | 2300 | 1,315 | 551 | 764 | 891 | 137 |
| tail | MR | 2580 | 607 | 136 | 471 | 272 | 67 |
| tail | MRF | 40 | 2,034 | 927 | 1,107 | 1,592 | 1 |
| tail | MRF | 100 **(T1)** | 2,056 | 935 | 1,121 | 1,610 | 14 |
| tail | MRF | 300 | 1,914 | 834 | 1,080 | 1,474 | 44 |
| tail | MRF | 500 | 1,397 | 544 | 853 | 994 | 43 |
| tail | MRF | 700 | 1,269 | 495 | 774 | 872 | 66 |
| tail | MRF | 900 | 1,315 | 541 | 774 | 916 | 100 |
| tail | MRF | 1100 | 1,403 | 584 | 819 | 983 | 137 |
| tail | MRF | 1300 | 1,290 | 512 | 778 | 886 | 127 |
| tail | MRF | 1500 | 1,256 | 499 | 757 | 859 | 128 |
| tail | MRF | 1700 | 1,248 | 500 | 748 | 844 | 127 |
| tail | MRF | 1900 | 1,260 | 499 | 761 | 858 | 137 |
| tail | MRF | 2100 | 1,263 | 492 | 771 | 843 | 157 |
| tail | MRF | 2300 | 1,325 | 546 | 779 | 905 | 173 |
| tail | MRF | 2580 | 617 | 138 | 479 | 276 | 68 |
| tail | WC | 40 **(T1)** | 2,035 | 928 | 1,107 | 1,585 | - |
| tail | WC | 100 | 2,017 | 913 | 1,104 | 1,555 | - |
| tail | WC | 300 | 1,815 | 773 | 1,042 | 1,329 | - |
| tail | WC | 500 | 1,430 | 550 | 880 | 951 | - |
| tail | WC | 700 | 1,308 | 512 | 796 | 837 | - |
| tail | WC | 900 | 1,288 | 502 | 786 | 795 | - |
| tail | WC | 1100 | 1,301 | 520 | 781 | 784 | - |
| tail | WC | 1300 | 1,338 | 536 | 802 | 796 | - |
| tail | WC | 1500 | 1,396 | 556 | 840 | 813 | - |
| tail | WC | 1700 | 1,401 | 580 | 821 | 811 | - |
| tail | WC | 1900 | 1,363 | 549 | 814 | 761 | - |
| tail | WC | 2100 | 1,414 | 573 | 841 | 768 | - |
| tail | WC | 2300 | 1,424 | 586 | 838 | 767 | - |
| tail | WC | 2580 | 838 | 216 | 622 | 308 | - |
