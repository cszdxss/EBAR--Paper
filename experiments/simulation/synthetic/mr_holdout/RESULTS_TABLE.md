# MR held-out results (mr_holdout)

All numbers come from `RESULTS.json`; seeds and plan in `study_plan.json`. K=2, C=2, task-level isolation ON, model guard 20 ms (the margin kept before a re-planned start: the first candidate is now + 2 x 20 ms). Every offered key and request of every trace is in every denominator.

## 1. Checks before any MR workload result

* **Reproduction of the stored ED/WD/WC held-out runs:** exact. Held-out executor: 240 runs, 0 mismatching run files, aggregates identical: yes. MR-enabled executor in ED/WD/WC mode: 240 runs, 0 mismatches, aggregates identical: yes. The original 20 held-out seeds are reported as an additional comparison.
* **Differential test against the real adapter relocation path:** 3458 directed cases, 8 excluded as fixture-invalid (stub has one serving cell), 3450 compared: **3450 agree, 0 disagree**. The adapter's relocation self-test on the unmodified code (RELOCATION_HOST): checks=37 failures=0.

| Family | Cases | Excluded | Agree | Disagree | MR relocated | MR due advanced |
|---|---|---|---|---|---|---|
| A_phase_grid_ED | 117 | 0 | 117 | 0 | - | - |
| A_phase_grid_MR | 351 | 0 | 351 | 0 | 153 | 153 |
| A_phase_grid_WC | 351 | 0 | 351 | 0 | - | - |
| A_phase_grid_WD | 351 | 0 | 351 | 0 | - | - |
| B_mr_service_variants | 2016 | 0 | 2016 | 0 | 1440 | 1200 |
| C_mr_vs_ordinary_movement | 144 | 0 | 144 | 0 | 123 | 123 |
| D1_mr_vs_future_reservation | 64 | 8 | 56 | 0 | 56 | 56 |
| D2_mr_after_other_fallback | 64 | 0 | 64 | 0 | 11 | 11 |

* **Planned starts chosen (training seeds only):** T1 per mode: bounded/WD 900, bounded/MR 1500, bounded/WC 1500, tail/WD 100, tail/MR 100, tail/WC 40; T2 = WC's training-selected planned start shared by WD/MR/WC: bounded 1500, tail 40.

## 2. Held-out test seeds (40 traces per law, 2400 keys) - Primary: fixed planned starts (ED 40 ms; WD/MR/WC 900 ms) - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | 1,521 | 996 / 475 | 0 | 0 | 244 / 333 | 246 |
| WD | 900 | 2,400 | 2,338 | 2,338 | 2,264 / 2,364 | 3,717 | 2,338 | 0 | 1,379 | 10,001 / 1,379 | 0 | 0 | 1,103 / 1,193 | 391 |
| MR | 900 | 2,400 | 2,342 | 2,342 | 2,290 / 2,364 | 3,757 | 2,342 | 0 | 1,415 (70) | 9,047 / 1,348 | 0 | 0 | 1,100 / 1,193 | 383.5 |
| WC | 900 | 2,400 | 2,245 | 2,245 | 2,364 / 2,364 | 3,377 | 1,857 | 388 | 1,132 | 1,105 / 439 | 0 | 0 | 1,117 / 1,601 | 243 |

Decomposition: timely keys: WD 2,338 -> MR 2,342 -> WC 2,245 (MR-WD +4 = -4% of WC-WD -93); satisfied targets: WD 2,264 -> MR 2,290 -> WC 2,364 (MR-WD +26 = 26% of WC-WD +100); physical procedures WD 3,717 / MR 3,757 / WC 3,377; dedicated syncs WD 2,338 / MR 2,342 / WC 1,857.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | -97 | -2.42 [-2.95, -1.93] | 1 / 3 / 36 |
| WC-MR | satisfied targets | +74 | +1.85 [+1.43, +2.30] | 34 / 6 / 0 |
| WC-MR | physical procedures | -380 | -9.50 [-10.22, -8.78] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -485 | -12.12 [-13.00, -11.25] | 0 / 0 / 40 |
| MR-WD | timely keys | +4 | +0.10 [-0.05, +0.25] | 6 / 33 / 1 |
| MR-WD | satisfied targets | +26 | +0.65 [+0.40, +0.93] | 18 / 21 / 1 |
| MR-WD | physical procedures | +40 | +1.00 [+0.68, +1.38] | 21 / 19 / 0 |
| MR-WD | dedicated synchronizations | +4 | +0.10 [-0.05, +0.25] | 6 / 33 / 1 |
| WC-WD | timely keys | -93 | -2.33 [-2.80, -1.90] | 1 / 3 / 36 |
| WC-WD | satisfied targets | +100 | +2.50 [+2.00, +3.02] | 38 / 2 / 0 |
| WC-WD | physical procedures | -340 | -8.50 [-9.28, -7.72] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -481 | -12.03 [-12.88, -11.18] | 0 / 0 / 40 |

## 3. Held-out test seeds (40 traces per law, 2400 keys) - Primary: fixed planned starts (ED 40 ms; WD/MR/WC 900 ms) - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 1,339 | 4,918 / 657 | 50 | 0 | 255 / 688 | 249 |
| WD | 900 | 2,400 | 945 | 869 | 1,256 / 2,364 | 1,376 | 895 | 0 | 481 | 25,230 / 1,568 | 76 | 37 | 1,116 / 1,543 | 0 |
| MR | 900 | 2,400 | 965 | 890 | 1,284 / 2,364 | 1,435 | 915 | 0 | 520 (31) | 24,601 / 1,559 | 75 | 36 | 1,112 / 1,541 | 0 |
| WC | 900 | 2,400 | 1,160 | 1,081 | 1,570 / 2,364 | 1,674 | 910 | 203 | 561 | 16,615 / 1,053 | 79 | 32 | 1,131 / 1,615 | 182.5 |

Decomposition: timely keys: WD 869 -> MR 890 -> WC 1,081 (MR-WD +21 = 10% of WC-WD +212); satisfied targets: WD 1,256 -> MR 1,284 -> WC 1,570 (MR-WD +28 = 9% of WC-WD +314); physical procedures WD 1,376 / MR 1,435 / WC 1,674; dedicated syncs WD 895 / MR 915 / WC 910.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +191 | +4.78 [-0.70, +10.30] | 17 / 5 / 18 |
| WC-MR | satisfied targets | +286 | +7.15 [+2.92, +11.78] | 28 / 7 / 5 |
| WC-MR | physical procedures | +239 | +5.97 [-2.50, +14.62] | 16 / 4 / 20 |
| WC-MR | dedicated synchronizations | -5 | -0.12 [-5.15, +5.05] | 13 / 4 / 23 |
| MR-WD | timely keys | +21 | +0.53 [-1.55, +3.05] | 5 / 30 / 5 |
| MR-WD | satisfied targets | +28 | +0.70 [-0.97, +2.45] | 12 / 25 / 3 |
| MR-WD | physical procedures | +59 | +1.48 [-1.95, +5.58] | 14 / 23 / 3 |
| MR-WD | dedicated synchronizations | +20 | +0.50 [-1.60, +3.02] | 5 / 30 / 5 |
| WC-WD | timely keys | +212 | +5.30 [+0.50, +10.43] | 18 / 7 / 15 |
| WC-WD | satisfied targets | +314 | +7.85 [+3.90, +12.25] | 31 / 5 / 4 |
| WC-WD | physical procedures | +298 | +7.45 [+0.15, +15.18] | 18 / 5 / 17 |
| WC-WD | dedicated synchronizations | +15 | +0.38 [-3.92, +4.92] | 13 / 4 / 23 |

## 4. Held-out test seeds (40 traces per law, 2400 keys) - Tuned T1: each waiting mode at its own training-selected planned start - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | 1,521 | 996 / 475 | 0 | 0 | 244 / 333 | 246 |
| WD | 900 | 2,400 | 2,338 | 2,338 | 2,264 / 2,364 | 3,717 | 2,338 | 0 | 1,379 | 10,001 / 1,379 | 0 | 0 | 1,103 / 1,193 | 391 |
| MR | 1500 | 2,400 | 2,329 | 2,329 | 2,307 / 2,364 | 3,749 | 2,329 | 0 | 1,420 (282) | 8,595 / 1,298 | 0 | 0 | 1,690 / 1,792 | 357 |
| WC | 1500 | 2,400 | 2,344 | 2,344 | 2,361 / 2,364 | 3,220 | 1,706 | 638 | 876 | 2,009 / 629 | 0 | 0 | 1,684 / 1,875 | 254 |

Decomposition: timely keys: WD 2,338 -> MR 2,329 -> WC 2,344 (WC-WD +6, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 2,264 -> MR 2,307 -> WC 2,361 (MR-WD +43 = 44% of WC-WD +97); physical procedures WD 3,717 / MR 3,749 / WC 3,220; dedicated syncs WD 2,338 / MR 2,329 / WC 1,706.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +15 | +0.38 [-0.05, +0.78] | 18 / 12 / 10 |
| WC-MR | satisfied targets | +54 | +1.35 [+0.95, +1.80] | 27 / 13 / 0 |
| WC-MR | physical procedures | -529 | -13.22 [-14.00, -12.45] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -623 | -15.57 [-16.40, -14.78] | 0 / 0 / 40 |
| MR-WD | timely keys | -9 | -0.23 [-0.78, +0.33] | 13 / 7 / 20 |
| MR-WD | satisfied targets | +43 | +1.07 [+0.47, +1.68] | 23 / 12 / 5 |
| MR-WD | physical procedures | +32 | +0.80 [-0.07, +1.65] | 20 / 7 / 13 |
| MR-WD | dedicated synchronizations | -9 | -0.23 [-0.78, +0.33] | 13 / 7 / 20 |
| WC-WD | timely keys | +6 | +0.15 [-0.28, +0.57] | 15 / 13 / 12 |
| WC-WD | satisfied targets | +97 | +2.42 [+1.93, +2.98] | 36 / 4 / 0 |
| WC-WD | physical procedures | -497 | -12.43 [-13.30, -11.55] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -632 | -15.80 [-16.65, -15.00] | 0 / 0 / 40 |

## 5. Held-out test seeds (40 traces per law, 2400 keys) - Tuned T1: each waiting mode at its own training-selected planned start - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 1,339 | 4,918 / 657 | 50 | 0 | 255 / 688 | 249 |
| WD | 100 | 2,400 | 1,916 | 1,866 | 2,176 / 2,364 | 3,253 | 1,916 | 0 | 1,337 | 5,098 / 702 | 50 | 0 | 315 / 748 | 252.5 |
| MR | 100 | 2,400 | 1,916 | 1,866 | 2,176 / 2,364 | 3,253 | 1,916 | 0 | 1,337 (0) | 5,098 / 702 | 50 | 0 | 315 / 748 | 252.5 |
| WC | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,240 | 1,901 | 19 | 1,320 | 4,809 / 631 | 50 | 0 | 256 / 693 | 248 |

Decomposition: timely keys: WD 1,866 -> MR 1,866 -> WC 1,870 (WC-WD +4, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 2,176 -> MR 2,176 -> WC 2,176 (WC-WD +0, paired interval includes 0, so no MR fraction is reported); physical procedures WD 3,253 / MR 3,253 / WC 3,240; dedicated syncs WD 1,916 / MR 1,916 / WC 1,901.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +4 | +0.10 [-0.05, +0.25] | 7 / 30 / 3 |
| WC-MR | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MR | physical procedures | -13 | -0.33 [-0.57, -0.07] | 4 / 21 / 15 |
| WC-MR | dedicated synchronizations | -15 | -0.38 [-0.60, -0.15] | 3 / 22 / 15 |
| MR-WD | timely keys | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | physical procedures | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | dedicated synchronizations | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | timely keys | +4 | +0.10 [-0.05, +0.25] | 7 / 30 / 3 |
| WC-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | physical procedures | -13 | -0.33 [-0.57, -0.07] | 4 / 21 / 15 |
| WC-WD | dedicated synchronizations | -15 | -0.38 [-0.60, -0.15] | 3 / 22 / 15 |

## 6. Held-out test seeds (40 traces per law, 2400 keys) - Tuned T2: WC's training-selected planned start shared by WD, MR and WC - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 2,217 | 2,217 | 2,364 / 2,364 | 3,738 | 2,217 | 0 | 1,521 | 996 / 475 | 0 | 0 | 244 / 333 | 246 |
| WD | 1500 | 2,400 | 2,325 | 2,325 | 2,211 / 2,364 | 3,641 | 2,325 | 0 | 1,316 | 12,702 / 1,412 | 0 | 0 | 1,703 / 1,793 | 402 |
| MR | 1500 | 2,400 | 2,329 | 2,329 | 2,307 / 2,364 | 3,749 | 2,329 | 0 | 1,420 (282) | 8,595 / 1,298 | 0 | 0 | 1,690 / 1,792 | 357 |
| WC | 1500 | 2,400 | 2,344 | 2,344 | 2,361 / 2,364 | 3,220 | 1,706 | 638 | 876 | 2,009 / 629 | 0 | 0 | 1,684 / 1,875 | 254 |

Decomposition: timely keys: WD 2,325 -> MR 2,329 -> WC 2,344 (WC-WD +19, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 2,211 -> MR 2,307 -> WC 2,361 (MR-WD +96 = 64% of WC-WD +150); physical procedures WD 3,641 / MR 3,749 / WC 3,220; dedicated syncs WD 2,325 / MR 2,329 / WC 1,706.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +15 | +0.38 [-0.05, +0.78] | 18 / 12 / 10 |
| WC-MR | satisfied targets | +54 | +1.35 [+0.95, +1.80] | 27 / 13 / 0 |
| WC-MR | physical procedures | -529 | -13.22 [-14.00, -12.45] | 0 / 0 / 40 |
| WC-MR | dedicated synchronizations | -623 | -15.57 [-16.40, -14.78] | 0 / 0 / 40 |
| MR-WD | timely keys | +4 | +0.10 [-0.20, +0.40] | 11 / 19 / 10 |
| MR-WD | satisfied targets | +96 | +2.40 [+1.88, +2.92] | 36 / 3 / 1 |
| MR-WD | physical procedures | +108 | +2.70 [+1.93, +3.50] | 32 / 7 / 1 |
| MR-WD | dedicated synchronizations | +4 | +0.10 [-0.20, +0.40] | 11 / 19 / 10 |
| WC-WD | timely keys | +19 | +0.47 [-0.03, +1.00] | 19 / 9 / 12 |
| WC-WD | satisfied targets | +150 | +3.75 [+3.15, +4.38] | 39 / 1 / 0 |
| WC-WD | physical procedures | -421 | -10.53 [-11.47, -9.57] | 0 / 0 / 40 |
| WC-WD | dedicated synchronizations | -619 | -15.47 [-16.38, -14.60] | 0 / 0 / 40 |

## 7. Held-out test seeds (40 traces per law, 2400 keys) - Tuned T2: WC's training-selected planned start shared by WD, MR and WC - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 1,339 | 4,918 / 657 | 50 | 0 | 255 / 688 | 249 |
| WD | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 1,339 | 4,918 / 657 | 50 | 0 | 255 / 688 | 249 |
| MR | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,259 | 1,920 | 0 | 1,339 (0) | 4,918 / 657 | 50 | 0 | 255 / 688 | 249 |
| WC | 40 | 2,400 | 1,920 | 1,870 | 2,176 / 2,364 | 3,240 | 1,901 | 19 | 1,320 | 4,809 / 631 | 50 | 0 | 256 / 693 | 248 |

Decomposition: timely keys: WD 1,870 -> MR 1,870 -> WC 1,870 (WC-WD +0, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 2,176 -> MR 2,176 -> WC 2,176 (WC-WD +0, paired interval includes 0, so no MR fraction is reported); physical procedures WD 3,259 / MR 3,259 / WC 3,240; dedicated syncs WD 1,920 / MR 1,920 / WC 1,901.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +0 | +0.00 [-0.07, +0.07] | 1 / 38 / 1 |
| WC-MR | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-MR | physical procedures | -19 | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-MR | dedicated synchronizations | -19 | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| MR-WD | timely keys | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | physical procedures | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| MR-WD | dedicated synchronizations | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | timely keys | +0 | +0.00 [-0.07, +0.07] | 1 / 38 / 1 |
| WC-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 40 / 0 |
| WC-WD | physical procedures | -19 | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |
| WC-WD | dedicated synchronizations | -19 | -0.47 [-0.68, -0.28] | 0 / 24 / 16 |

## 8. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Primary: fixed planned starts (ED 40 ms; WD/MR/WC 900 ms) - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | 736 | 448 / 227 | 0 | 0 | 250 / 337 | 243 |
| WD | 900 | 1,200 | 1,176 | 1,176 | 1,129 / 1,173 | 1,842 | 1,176 | 0 | 666 | 4,676 / 659 | 0 | 0 | 1,110 / 1,197 | 367 |
| MR | 900 | 1,200 | 1,176 | 1,176 | 1,144 / 1,173 | 1,859 | 1,176 | 0 | 683 (43) | 4,072 / 631 | 0 | 0 | 1,107 / 1,197 | 349 |
| WC | 900 | 1,200 | 1,132 | 1,132 | 1,173 / 1,173 | 1,674 | 937 | 195 | 542 | 530 / 199 | 0 | 0 | 1,131.5 / 1,596 | 238 |

Decomposition: timely keys: WD 1,176 -> MR 1,176 -> WC 1,132 (MR-WD +0 = -0% of WC-WD -44); satisfied targets: WD 1,129 -> MR 1,144 -> WC 1,173 (MR-WD +15 = 34% of WC-WD +44); physical procedures WD 1,842 / MR 1,859 / WC 1,674; dedicated syncs WD 1,176 / MR 1,176 / WC 937.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | -44 | -2.20 [-2.85, -1.55] | 1 / 2 / 17 |
| WC-MR | satisfied targets | +29 | +1.45 [+0.90, +2.05] | 14 / 6 / 0 |
| WC-MR | physical procedures | -185 | -9.25 [-10.75, -7.85] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -239 | -11.95 [-13.15, -10.80] | 0 / 0 / 20 |
| MR-WD | timely keys | +0 | +0.00 [-0.15, +0.15] | 1 / 18 / 1 |
| MR-WD | satisfied targets | +15 | +0.75 [+0.40, +1.15] | 10 / 10 / 0 |
| MR-WD | physical procedures | +17 | +0.85 [+0.35, +1.45] | 8 / 12 / 0 |
| MR-WD | dedicated synchronizations | +0 | +0.00 [-0.15, +0.15] | 1 / 18 / 1 |
| WC-WD | timely keys | -44 | -2.20 [-2.85, -1.50] | 1 / 2 / 17 |
| WC-WD | satisfied targets | +44 | +2.20 [+1.55, +2.90] | 17 / 3 / 0 |
| WC-WD | physical procedures | -168 | -8.40 [-10.05, -6.80] | 0 / 0 / 20 |
| WC-WD | dedicated synchronizations | -239 | -11.95 [-13.15, -10.80] | 0 / 0 / 20 |

## 9. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Primary: fixed planned starts (ED 40 ms; WD/MR/WC 900 ms) - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 636 | 2,918 / 338 | 24 | 1 | 262 / 689 | 244 |
| WD | 900 | 1,200 | 634 | 598 | 750 / 1,173 | 933 | 615 | 0 | 318 | 10,270 / 716 | 36 | 16 | 1,120 / 1,544 | 0 |
| MR | 900 | 1,200 | 612 | 575 | 740 / 1,173 | 908 | 592 | 0 | 316 (21) | 10,337 / 719 | 37 | 17 | 1,117 / 1,543 | 0 |
| WC | 900 | 1,200 | 724 | 687 | 872 / 1,173 | 1,025 | 576 | 126 | 323 | 6,418 / 438 | 37 | 13 | 1,140 / 1,712 | 198.5 |

Decomposition: timely keys: WD 598 -> MR 575 -> WC 687 (WC-WD +89, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 750 -> MR 740 -> WC 872 (MR-WD -10 = -8% of WC-WD +122); physical procedures WD 933 / MR 908 / WC 1,025; dedicated syncs WD 615 / MR 592 / WC 576.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +112 | +5.60 [-1.85, +13.50] | 9 / 2 / 9 |
| WC-MR | satisfied targets | +132 | +6.60 [+1.70, +11.80] | 16 / 2 / 2 |
| WC-MR | physical procedures | +117 | +5.85 [-4.60, +16.95] | 8 / 1 / 11 |
| WC-MR | dedicated synchronizations | -16 | -0.80 [-7.35, +6.10] | 6 / 0 / 14 |
| MR-WD | timely keys | -23 | -1.15 [-3.45, +0.05] | 1 / 16 / 3 |
| MR-WD | satisfied targets | -10 | -0.50 [-2.55, +0.80] | 6 / 12 / 2 |
| MR-WD | physical procedures | -25 | -1.25 [-5.15, +0.95] | 7 / 12 / 1 |
| MR-WD | dedicated synchronizations | -23 | -1.15 [-3.45, +0.05] | 1 / 16 / 3 |
| WC-WD | timely keys | +89 | +4.45 [-3.60, +12.80] | 8 / 3 / 9 |
| WC-WD | satisfied targets | +122 | +6.10 [+0.70, +11.70] | 15 / 2 / 3 |
| WC-WD | physical procedures | +92 | +4.60 [-6.80, +16.50] | 8 / 2 / 10 |
| WC-WD | dedicated synchronizations | -39 | -1.95 [-9.05, +5.35] | 6 / 0 / 14 |

## 10. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Tuned T1: each waiting mode at its own training-selected planned start - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | 736 | 448 / 227 | 0 | 0 | 250 / 337 | 243 |
| WD | 900 | 1,200 | 1,176 | 1,176 | 1,129 / 1,173 | 1,842 | 1,176 | 0 | 666 | 4,676 / 659 | 0 | 0 | 1,110 / 1,197 | 367 |
| MR | 1500 | 1,200 | 1,175 | 1,175 | 1,144 / 1,173 | 1,857 | 1,175 | 0 | 682 (118) | 4,212 / 633 | 0 | 0 | 1,698 / 1,797 | 348.5 |
| WC | 1500 | 1,200 | 1,181 | 1,181 | 1,173 / 1,173 | 1,619 | 889 | 292 | 438 | 879 / 309 | 0 | 0 | 1,694 / 1,882 | 255 |

Decomposition: timely keys: WD 1,176 -> MR 1,175 -> WC 1,181 (WC-WD +5, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 1,129 -> MR 1,144 -> WC 1,173 (MR-WD +15 = 34% of WC-WD +44); physical procedures WD 1,842 / MR 1,857 / WC 1,619; dedicated syncs WD 1,176 / MR 1,175 / WC 889.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +6 | +0.30 [-0.05, +0.70] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +29 | +1.45 [+1.00, +1.95] | 15 / 5 / 0 |
| WC-MR | physical procedures | -238 | -11.90 [-13.65, -10.20] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -286 | -14.30 [-15.95, -12.70] | 0 / 0 / 20 |
| MR-WD | timely keys | -1 | -0.05 [-0.55, +0.50] | 7 / 3 / 10 |
| MR-WD | satisfied targets | +15 | +0.75 [+0.10, +1.40] | 10 / 6 / 4 |
| MR-WD | physical procedures | +15 | +0.75 [-0.25, +1.70] | 13 / 2 / 5 |
| MR-WD | dedicated synchronizations | -1 | -0.05 [-0.55, +0.50] | 7 / 3 / 10 |
| WC-WD | timely keys | +5 | +0.25 [-0.25, +0.75] | 7 / 7 / 6 |
| WC-WD | satisfied targets | +44 | +2.20 [+1.55, +2.90] | 17 / 3 / 0 |
| WC-WD | physical procedures | -223 | -11.15 [-13.40, -9.10] | 0 / 0 / 20 |
| WC-WD | dedicated synchronizations | -287 | -14.35 [-16.25, -12.55] | 0 / 0 / 20 |

## 11. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Tuned T1: each waiting mode at its own training-selected planned start - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 636 | 2,918 / 338 | 24 | 1 | 262 / 689 | 244 |
| WD | 100 | 1,200 | 943 | 919 | 1,053 / 1,173 | 1,579 | 942 | 0 | 637 | 2,998 / 354 | 24 | 1 | 322 / 749 | 245 |
| MR | 100 | 1,200 | 943 | 919 | 1,053 / 1,173 | 1,579 | 942 | 0 | 637 (0) | 2,998 / 354 | 24 | 1 | 322 / 749 | 245 |
| WC | 40 | 1,200 | 947 | 923 | 1,053 / 1,173 | 1,571 | 935 | 11 | 625 | 2,866 / 321 | 24 | 1 | 263 / 693 | 243 |

Decomposition: timely keys: WD 919 -> MR 919 -> WC 923 (WC-WD +4, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 1,053 -> MR 1,053 -> WC 1,053 (WC-WD +0, paired interval includes 0, so no MR fraction is reported); physical procedures WD 1,579 / MR 1,579 / WC 1,571; dedicated syncs WD 942 / MR 942 / WC 935.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +4 | +0.20 [-0.10, +0.50] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MR | physical procedures | -8 | -0.40 [-0.75, -0.10] | 1 / 12 / 7 |
| WC-MR | dedicated synchronizations | -7 | -0.35 [-0.65, -0.05] | 1 / 12 / 7 |
| MR-WD | timely keys | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | physical procedures | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | dedicated synchronizations | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | timely keys | +4 | +0.20 [-0.10, +0.50] | 5 / 13 / 2 |
| WC-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | physical procedures | -8 | -0.40 [-0.75, -0.10] | 1 / 12 / 7 |
| WC-WD | dedicated synchronizations | -7 | -0.35 [-0.65, -0.05] | 1 / 12 / 7 |

## 12. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Tuned T2: WC's training-selected planned start shared by WD, MR and WC - bounded law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 1,120 | 1,120 | 1,173 / 1,173 | 1,856 | 1,120 | 0 | 736 | 448 / 227 | 0 | 0 | 250 / 337 | 243 |
| WD | 1500 | 1,200 | 1,180 | 1,180 | 1,094 / 1,173 | 1,802 | 1,180 | 0 | 622 | 6,001 / 684 | 0 | 0 | 1,710 / 1,797 | 368.5 |
| MR | 1500 | 1,200 | 1,175 | 1,175 | 1,144 / 1,173 | 1,857 | 1,175 | 0 | 682 (118) | 4,212 / 633 | 0 | 0 | 1,698 / 1,797 | 348.5 |
| WC | 1500 | 1,200 | 1,181 | 1,181 | 1,173 / 1,173 | 1,619 | 889 | 292 | 438 | 879 / 309 | 0 | 0 | 1,694 / 1,882 | 255 |

Decomposition: timely keys: WD 1,180 -> MR 1,175 -> WC 1,181 (WC-WD +1, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 1,094 -> MR 1,144 -> WC 1,173 (MR-WD +50 = 63% of WC-WD +79); physical procedures WD 1,802 / MR 1,857 / WC 1,619; dedicated syncs WD 1,180 / MR 1,175 / WC 889.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +6 | +0.30 [-0.05, +0.70] | 5 / 13 / 2 |
| WC-MR | satisfied targets | +29 | +1.45 [+1.00, +1.95] | 15 / 5 / 0 |
| WC-MR | physical procedures | -238 | -11.90 [-13.65, -10.20] | 0 / 0 / 20 |
| WC-MR | dedicated synchronizations | -286 | -14.30 [-15.95, -12.70] | 0 / 0 / 20 |
| MR-WD | timely keys | -5 | -0.25 [-0.50, +0.00] | 1 / 13 / 6 |
| MR-WD | satisfied targets | +50 | +2.50 [+1.75, +3.35] | 18 / 2 / 0 |
| MR-WD | physical procedures | +55 | +2.75 [+1.95, +3.60] | 18 / 2 / 0 |
| MR-WD | dedicated synchronizations | -5 | -0.25 [-0.50, +0.00] | 1 / 13 / 6 |
| WC-WD | timely keys | +1 | +0.05 [-0.40, +0.50] | 5 / 10 / 5 |
| WC-WD | satisfied targets | +79 | +3.95 [+3.10, +4.90] | 20 / 0 / 0 |
| WC-WD | physical procedures | -183 | -9.15 [-11.25, -7.10] | 0 / 1 / 19 |
| WC-WD | dedicated synchronizations | -291 | -14.55 [-16.25, -12.95] | 0 / 0 / 20 |

## 13. Original held-out seeds (20 traces per law, 1200 keys; additional comparison) - Tuned T2: WC's training-selected planned start shared by WD, MR and WC - tail law

| Mode | Planned start ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical procedures | Dedicated syncs | Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Traces with an account stop | q-o median / p95 ms | Target delay median ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ED | 40 | 1,200 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 636 | 2,918 / 338 | 24 | 1 | 262 / 689 | 244 |
| WD | 40 | 1,200 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 636 | 2,918 / 338 | 24 | 1 | 262 / 689 | 244 |
| MR | 40 | 1,200 | 945 | 921 | 1,053 / 1,173 | 1,580 | 944 | 0 | 636 (0) | 2,918 / 338 | 24 | 1 | 262 / 689 | 244 |
| WC | 40 | 1,200 | 947 | 923 | 1,053 / 1,173 | 1,571 | 935 | 11 | 625 | 2,866 / 321 | 24 | 1 | 263 / 693 | 243 |

Decomposition: timely keys: WD 921 -> MR 921 -> WC 923 (WC-WD +2, paired interval includes 0, so no MR fraction is reported); satisfied targets: WD 1,053 -> MR 1,053 -> WC 1,053 (WC-WD +0, paired interval includes 0, so no MR fraction is reported); physical procedures WD 1,580 / MR 1,580 / WC 1,571; dedicated syncs WD 944 / MR 944 / WC 935.

| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |
|---|---|---|---|---|
| WC-MR | timely keys | +2 | +0.10 [+0.00, +0.25] | 2 / 18 / 0 |
| WC-MR | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-MR | physical procedures | -9 | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| WC-MR | dedicated synchronizations | -9 | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| MR-WD | timely keys | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | physical procedures | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| MR-WD | dedicated synchronizations | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | timely keys | +2 | +0.10 [+0.00, +0.25] | 2 / 18 / 0 |
| WC-WD | satisfied targets | +0 | +0.00 [+0.00, +0.00] | 0 / 20 / 0 |
| WC-WD | physical procedures | -9 | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |
| WC-WD | dedicated synchronizations | -9 | -0.45 [-0.65, -0.25] | 0 / 11 / 9 |

## 14. MR diagnostics

| Set / law | Due | Relocations | Requalified | Due advanced | Median advance ms | Relocated & timely | Relocated & FAILED | Fallback blocked by pending relocation | Relocation attempts / refusals | Search candidates max |
|---|---|---|---|---|---|---|---|---|---|---|
| test / bounded | 900 | 70 | 70 | 70 | 469 | 70 | 0 | 0 | 2508 / 2438 | 163 |
| test / bounded | 1500 | 282 | 282 | 282 | 535 | 282 | 0 | 0 | 3757 / 3475 | 852 |
| test / tail | 40 | 0 | 0 | 0 | - | 0 | 0 | 0 | 19 / 19 | - |
| test / tail | 100 | 0 | 0 | 0 | - | 0 | 0 | 0 | 49 / 49 | - |
| test / tail | 900 | 31 | 29 | 28 | 437.5 | 27 | 4 | 2 | 1207 / 1176 | 379 |
| original_holdout / bounded | 900 | 43 | 43 | 43 | 444 | 43 | 0 | 0 | 1092 / 1049 | 53 |
| original_holdout / bounded | 1500 | 118 | 118 | 118 | 489 | 118 | 0 | 0 | 1885 / 1767 | 832 |
| original_holdout / tail | 40 | 0 | 0 | 0 | - | 0 | 0 | 0 | 9 / 9 | - |
| original_holdout / tail | 100 | 0 | 0 | 0 | - | 0 | 0 | 0 | 22 / 22 | - |
| original_holdout / tail | 900 | 21 | 21 | 21 | 413 | 21 | 0 | 0 | 570 / 549 | 21 |

Search cost (diagnostic replay of 400 MR test runs, summaries identical to the study: 400): 1801 searches, at most 1786 one-ms candidates, at most 448 us wall time, 0 searches over the adapter's 5 ms budget.

## 15. Descriptive sweep of planned starts on the test seeds

**bounded law** - timely keys / satisfied targets / physical procedures / dedicated syncs (consumed moves; MR relocations)

| Planned start ms | WD | MR | WC |
|---|---|---|---|
| ED 40 | 2,217 / 2,364 / 3,738 / 2,217 | | |
| 40 | 2,217 / 2,364 / 3,738 / 2,217 | 2,217 / 2,364 / 3,738 / 2,217 (0) | 2,220 / 2,364 / 3,721 / 2,200 (20) |
| 100 | 2,214 / 2,364 / 3,734 / 2,214 | 2,214 / 2,364 / 3,734 / 2,214 (0) | 2,221 / 2,364 / 3,690 / 2,170 (51) |
| 300 | 2,141 / 2,364 / 3,650 / 2,141 | 2,141 / 2,364 / 3,650 / 2,141 (0) | 2,154 / 2,364 / 3,537 / 2,018 (136) |
| 500 | 1,926 / 2,362 / 3,428 / 1,926 | 1,926 / 2,362 / 3,428 / 1,926 (0) | 1,911 / 2,364 / 3,245 / 1,725 (186) |
| 700 | 2,142 / 2,335 / 3,609 / 2,142 | 2,142 / 2,335 / 3,609 / 2,142 (0) | 2,111 / 2,364 / 3,346 / 1,826 (285) |
| 900 | 2,338 / 2,264 / 3,717 / 2,338 | 2,342 / 2,290 / 3,757 / 2,342 (70) | 2,245 / 2,364 / 3,377 / 1,857 (388) |
| 1100 | 2,368 / 2,231 / 3,727 / 2,368 | 2,370 / 2,292 / 3,794 / 2,370 (155) | 2,297 / 2,364 / 3,330 / 1,811 (486) |
| 1300 | 2,278 / 2,255 / 3,655 / 2,278 | 2,276 / 2,320 / 3,719 / 2,276 (174) | 2,322 / 2,364 / 3,276 / 1,759 (563) |
| 1500 | 2,325 / 2,211 / 3,641 / 2,325 | 2,329 / 2,307 / 3,749 / 2,329 (282) | 2,344 / 2,361 / 3,220 / 1,706 (638) |
| 1700 | 2,352 / 2,142 / 3,610 / 2,352 | 2,331 / 2,267 / 3,719 / 2,331 (368) | 2,353 / 2,360 / 3,132 / 1,628 (725) |
| 1900 | 2,275 / 2,106 / 3,486 / 2,275 | 2,287 / 2,278 / 3,663 / 2,287 (419) | 2,312 / 2,361 / 3,063 / 1,556 (756) |
| 2100 | 2,322 / 2,006 / 3,452 / 2,322 | 2,319 / 2,268 / 3,694 / 2,319 (499) | 2,337 / 2,362 / 3,028 / 1,519 (818) |
| 2300 | 2,338 / 1,896 / 3,359 / 2,338 | 2,303 / 2,260 / 3,674 / 2,303 (569) | 2,340 / 2,362 / 2,966 / 1,456 (884) |
| 2580 | 2,271 / 1,830 / 3,236 / 2,271 | 2,281 / 2,243 / 3,654 / 2,281 (669) | 2,319 / 2,364 / 2,888 / 1,378 (941) |

**tail law** - timely keys / satisfied targets / physical procedures / dedicated syncs (consumed moves; MR relocations)

| Planned start ms | WD | MR | WC |
|---|---|---|---|
| ED 40 | 1,870 / 2,176 / 3,259 / 1,920 | | |
| 40 | 1,870 / 2,176 / 3,259 / 1,920 | 1,870 / 2,176 / 3,259 / 1,920 (0) | 1,870 / 2,176 / 3,240 / 1,901 (19) |
| 100 | 1,866 / 2,176 / 3,253 / 1,916 | 1,866 / 2,176 / 3,253 / 1,916 (0) | 1,830 / 2,143 / 3,143 / 1,835 (46) |
| 300 | 1,543 / 1,891 / 2,674 / 1,582 | 1,543 / 1,891 / 2,674 / 1,582 (0) | 1,544 / 1,934 / 2,599 / 1,489 (94) |
| 500 | 1,045 / 1,581 / 1,891 / 1,074 | 1,045 / 1,581 / 1,891 / 1,074 (0) | 1,035 / 1,657 / 1,785 / 959 (104) |
| 700 | 961 / 1,442 / 1,620 / 987 | 961 / 1,442 / 1,620 / 987 (0) | 1,014 / 1,594 / 1,656 / 888 (153) |
| 900 | 869 / 1,256 / 1,376 / 895 | 890 / 1,284 / 1,435 / 915 (31) | 1,081 / 1,570 / 1,674 / 910 (203) |
| 1100 | 781 / 1,158 / 1,219 / 802 | 814 / 1,212 / 1,306 / 834 (64) | 1,028 / 1,525 / 1,524 / 809 (243) |
| 1300 | 841 / 1,280 / 1,351 / 863 | 849 / 1,305 / 1,399 / 869 (65) | 969 / 1,512 / 1,413 / 730 (266) |
| 1500 | 803 / 1,195 / 1,273 / 825 | 878 / 1,338 / 1,460 / 900 (116) | 949 / 1,503 / 1,362 / 690 (284) |
| 1700 | 733 / 1,127 / 1,147 / 754 | 825 / 1,261 / 1,348 / 849 (147) | 957 / 1,474 / 1,307 / 653 (328) |
| 1900 | 718 / 1,105 / 1,119 / 736 | 797 / 1,302 / 1,324 / 817 (168) | 969 / 1,504 / 1,337 / 658 (336) |
| 2100 | 722 / 1,085 / 1,102 / 744 | 776 / 1,294 / 1,272 / 798 (192) | 988 / 1,519 / 1,331 / 637 (377) |
| 2300 | 734 / 1,056 / 1,097 / 755 | 872 / 1,368 / 1,430 / 898 (229) | 1,053 / 1,585 / 1,383 / 642 (441) |
| 2580 | 210 / 671 / 366 / 243 | 292 / 948 / 566 / 323 (127) | 327 / 1,015 / 480 / 179 (189) |

## 16. Training grid used for tuning (training seeds only)

| Law | Mode | Due | Objective (timely + targets) | Timely | Targets | Physical procedures |
|---|---|---|---|---|---|---|
| bounded | WD | 40 | 2,338 | 1,115 | 1,223 | 1,864 |
| bounded | WD | 100 | 2,336 | 1,113 | 1,223 | 1,862 |
| bounded | WD | 300 | 2,280 | 1,057 | 1,223 | 1,808 |
| bounded | WD | 500 | 2,173 | 950 | 1,223 | 1,699 |
| bounded | WD | 700 | 2,262 | 1,047 | 1,215 | 1,778 |
| bounded | WD | 900 **(T1)** | 2,344 | 1,170 | 1,174 | 1,856 |
| bounded | WD | 1100 | 2,320 | 1,176 | 1,144 | 1,832 |
| bounded | WD | 1300 | 2,292 | 1,131 | 1,161 | 1,810 |
| bounded | WD | 1500 | 2,296 | 1,163 | 1,133 | 1,821 |
| bounded | WD | 1700 | 2,281 | 1,182 | 1,099 | 1,795 |
| bounded | WD | 1900 | 2,233 | 1,134 | 1,099 | 1,743 |
| bounded | WD | 2100 | 2,216 | 1,168 | 1,048 | 1,710 |
| bounded | WD | 2300 | 2,185 | 1,184 | 1,001 | 1,668 |
| bounded | WD | 2580 | 2,130 | 1,127 | 1,003 | 1,626 |
| bounded | MR | 40 | 2,338 | 1,115 | 1,223 | 1,864 |
| bounded | MR | 100 | 2,336 | 1,113 | 1,223 | 1,862 |
| bounded | MR | 300 | 2,280 | 1,057 | 1,223 | 1,808 |
| bounded | MR | 500 | 2,173 | 950 | 1,223 | 1,699 |
| bounded | MR | 700 | 2,262 | 1,047 | 1,215 | 1,778 |
| bounded | MR | 900 | 2,353 | 1,167 | 1,186 | 1,862 |
| bounded | MR | 1100 | 2,360 | 1,170 | 1,190 | 1,875 |
| bounded | MR | 1300 | 2,326 | 1,129 | 1,197 | 1,842 |
| bounded | MR | 1500 **(T1)** | 2,361 | 1,163 | 1,198 | 1,884 |
| bounded | MR | 1700 | 2,353 | 1,170 | 1,183 | 1,872 |
| bounded | MR | 1900 | 2,328 | 1,134 | 1,194 | 1,843 |
| bounded | MR | 2100 | 2,338 | 1,164 | 1,174 | 1,844 |
| bounded | MR | 2300 | 2,337 | 1,174 | 1,163 | 1,846 |
| bounded | MR | 2580 | 2,309 | 1,137 | 1,172 | 1,819 |
| bounded | WC | 40 | 2,338 | 1,115 | 1,223 | 1,853 |
| bounded | WC | 100 | 2,334 | 1,111 | 1,223 | 1,837 |
| bounded | WC | 300 | 2,278 | 1,055 | 1,223 | 1,741 |
| bounded | WC | 500 | 2,170 | 947 | 1,223 | 1,611 |
| bounded | WC | 700 | 2,275 | 1,052 | 1,223 | 1,671 |
| bounded | WC | 900 | 2,336 | 1,113 | 1,223 | 1,685 |
| bounded | WC | 1100 | 2,374 | 1,151 | 1,223 | 1,676 |
| bounded | WC | 1300 | 2,381 | 1,159 | 1,222 | 1,650 |
| bounded | WC | 1500 **(T1)** | 2,401 | 1,178 | 1,223 | 1,640 |
| bounded | WC | 1700 | 2,394 | 1,173 | 1,221 | 1,589 |
| bounded | WC | 1900 | 2,372 | 1,149 | 1,223 | 1,547 |
| bounded | WC | 2100 | 2,386 | 1,164 | 1,222 | 1,512 |
| bounded | WC | 2300 | 2,397 | 1,175 | 1,222 | 1,482 |
| bounded | WC | 2580 | 2,378 | 1,155 | 1,223 | 1,439 |
| tail | WD | 40 | 2,034 | 927 | 1,107 | 1,592 |
| tail | WD | 100 **(T1)** | 2,055 | 934 | 1,121 | 1,609 |
| tail | WD | 300 | 1,930 | 846 | 1,084 | 1,492 |
| tail | WD | 500 | 1,380 | 541 | 839 | 986 |
| tail | WD | 700 | 1,256 | 498 | 758 | 858 |
| tail | WD | 900 | 1,211 | 498 | 713 | 808 |
| tail | WD | 1100 | 1,255 | 546 | 709 | 860 |
| tail | WD | 1300 | 1,242 | 523 | 719 | 848 |
| tail | WD | 1500 | 1,167 | 484 | 683 | 781 |
| tail | WD | 1700 | 1,148 | 490 | 658 | 762 |
| tail | WD | 1900 | 1,025 | 400 | 625 | 658 |
| tail | WD | 2100 | 1,068 | 443 | 625 | 665 |
| tail | WD | 2300 | 1,050 | 447 | 603 | 647 |
| tail | WD | 2580 | 460 | 108 | 352 | 194 |
| tail | MR | 40 | 2,034 | 927 | 1,107 | 1,592 |
| tail | MR | 100 **(T1)** | 2,055 | 934 | 1,121 | 1,609 |
| tail | MR | 300 | 1,930 | 846 | 1,084 | 1,492 |
| tail | MR | 500 | 1,380 | 541 | 839 | 986 |
| tail | MR | 700 | 1,256 | 498 | 758 | 858 |
| tail | MR | 900 | 1,232 | 507 | 725 | 826 |
| tail | MR | 1100 | 1,281 | 543 | 738 | 877 |
| tail | MR | 1300 | 1,290 | 527 | 763 | 874 |
| tail | MR | 1500 | 1,280 | 520 | 760 | 879 |
| tail | MR | 1700 | 1,221 | 504 | 717 | 826 |
| tail | MR | 1900 | 1,239 | 491 | 748 | 832 |
| tail | MR | 2100 | 1,233 | 489 | 744 | 815 |
| tail | MR | 2300 | 1,315 | 551 | 764 | 891 |
| tail | MR | 2580 | 607 | 136 | 471 | 272 |
| tail | WC | 40 **(T1)** | 2,035 | 928 | 1,107 | 1,585 |
| tail | WC | 100 | 2,017 | 913 | 1,104 | 1,555 |
| tail | WC | 300 | 1,815 | 773 | 1,042 | 1,329 |
| tail | WC | 500 | 1,430 | 550 | 880 | 951 |
| tail | WC | 700 | 1,308 | 512 | 796 | 837 |
| tail | WC | 900 | 1,288 | 502 | 786 | 795 |
| tail | WC | 1100 | 1,301 | 520 | 781 | 784 |
| tail | WC | 1300 | 1,338 | 536 | 802 | 796 |
| tail | WC | 1500 | 1,396 | 556 | 840 | 813 |
| tail | WC | 1700 | 1,401 | 580 | 821 | 811 |
| tail | WC | 1900 | 1,363 | 549 | 814 | 761 |
| tail | WC | 2100 | 1,414 | 573 | 841 | 768 |
| tail | WC | 2300 | 1,424 | 586 | 838 | 767 |
| tail | WC | 2580 | 838 | 216 | 622 | 308 |
