# Per-run checks over all runs

706 runs; the checks of `analysis/e2e_summarize.py` on every run (`checks_all_runs.json` lists the runs that do not pass a check). A check that only one group can fail is stated for the group it is defined for. "The configuration read from the logs is the scenario's" and "the run shows the outcome its scenario is designed to produce" are coded for the main series of experiments/stack on the evaluated build; the outcomes of the other runs are judged by the summaries of their own series and directories and by `results/OUTCOMES.md`. `RESUBMIT` moves the planned start of its refresh by design, which the check of the mode echo and the due time reports.

| Check | Passed | Checked | Runs not passing, by scenario |
|---|---|---|---|
| the run's record names the scenario and label of its plan line | 706 | 706 | – |
| the five settlement options are on (`OAI_EBAR_E1_SINGLE`, `OAI_EBAR_R_RELEASE_STATE`, `OAI_EBAR_R_RS_AGE_FLOOR`, `OAI_EBAR_R_SC_INSTANCE`, `OAI_EBAR_R_T7_FIX`) | 706 | 706 | – |
| no key confirmed after the deadline | 706 | 706 | – |
| at most one authorization and one command for the refresh | 676 | 676 | – |
| at most one key change at the UE after o, and it is the vertical one | 706 | 706 | – |
| a confirmed key has the generation and NCC of the accepted material | 706 | 706 | – |
| the CU echoed the requested mode and did not move the due time | 696 | 706 | RESUBMIT 10 |
| no release evidence without a recorded command | 706 | 706 | – |
| no DU answered a release command for an unknown context | 696 | 696 | – |
| every settled holding names its certificate | 706 | 706 | – |
| no assertion or crash in the target CU and DUs | 706 | 706 | – |
| the account is not broken at the end | 706 | 706 | – |
| the movement schedule was kept within 20 ms | 706 | 706 | – |
| the configuration read from the logs is the scenario's (K, other UE, query grid) | 607 | 706 | DUREL 10, LW_ED 4, LW_MR 4, LW_WC 4, LW_WD 4, MF3 10, MF7 10, MK0 10, MK1 10, NONCOMPLETE2_DELAY 23, SETUPLATE 10 |
| the E1 completion rule is on | 706 | 706 | – |
| a confirmed key follows the attributed E1 answer | 686 | 686 | – |
| retirement and task isolation are on | 706 | 706 | – |
| the target CU-UP runs the scenario's E1 fault setting | 706 | 706 | – |
| the run shows the outcome its scenario is designed to produce | 415 | 706 | ARMFAIL_REOFFER 10, ARMFAIL_REOFFER_CTRL 10, DUREL 10, E1F_T7 1, E1F_WC_T7 1, GAP 20, HELD 10, LW_ED 4, LW_MR 4, LW_WC 4, LW_WD 4, MF3 10, MF7 10, MK0 10, MK1 10, NONCOMPLETE2_DELAY 23, RESUBMIT 10, RE_DED 20, RE_NEAR 20, RE_RIDE 20, SETUPLATE 10, XNT_NO_ARRIVAL 10, XNT_REFUSED_EARLY 10, XNT_REFUSED_EARLY_C1 10, XNT_REFUSED_LATE 10, XNT_SAME_CELL 10, XNT_TAKEN 10, XNT_TAKEN_C0 10 |
| with one permit, UE1 is booked no earlier than the settlement of the refresh's holding | 10 | 10 | – |
| the DU answered the release command for the context it no longer held, once | 10 | 10 | – |
| a key confirmed after an Xn handover follows the other gNB's UE Context Release and the local CU-UP's release | 20 | 20 | – |
| after a refused Xn preparation, one authorization for the Xn handover, at most one for the dedicated refresh, at most one command | 30 | 30 | – |
