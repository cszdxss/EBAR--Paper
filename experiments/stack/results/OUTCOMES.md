# Outcome of every run against the expected outcome of its scenario

Runs: 546 (stack 453, stack_directed 14, stack_variants 79).

| directory | series | scenario | build | runs | outcome as expected |
|---|---|---|---|---|---|
| stack | main | ED_Q | EVAL | 36 | 36 |
| stack | main | WD_Q | EVAL | 36 | 36 |
| stack | main | WC_Q | EVAL | 36 | 36 |
| stack | main | MR_Q | EVAL | 36 | 36 |
| stack | main | FALLBACK | EVAL | 10 | 10 |
| stack | main | RESERVED | EVAL | 10 | 10 |
| stack | main | RESERVED2 | EVAL | 10 | 10 |
| stack | main | R1REFUSE | EVAL | 10 | 10 |
| stack | main | R1K2 | EVAL | 10 | 10 |
| stack | main | R1RETRY | EVAL | 10 | 10 |
| stack | main | COMPLETING | EVAL | 10 | 10 |
| stack | main | NONCOMPLETE | EVAL | 10 | 10 |
| stack | main | HELD | EVAL | 20 | 20 |
| stack | main | HELD2 | EVAL | 10 | 10 |
| stack | main | DROPCONF_WC | EVAL | 10 | 10 |
| stack | main | DROPCONF_FB | EVAL | 10 | 10 |
| stack | main | FAILSETTLE | EVAL | 10 | 10 |
| stack | main | RESET | EVAL | 10 | 10 |
| stack | main | ED | EVAL | 6 | 6 |
| stack | main | WD | EVAL | 6 | 6 |
| stack | main | WC | EVAL | 6 | 6 |
| stack | main | MR | EVAL | 6 | 6 |
| stack | main | E1F_T0 | EVAL | 5 | 5 |
| stack | main | E1F_WC_T0 | EVAL | 2 | 2 |
| stack | main | E1F_T1 | EVAL | 5 | 5 |
| stack | main | E1F_WC_T1 | EVAL | 5 | 5 |
| stack | main | E1F_T2A | EVAL | 11 | 11 |
| stack | main | E1F_WC_T2A | EVAL | 2 | 2 |
| stack | main | E1F_T2B | EVAL | 6 | 6 |
| stack | main | E1F_WC_T2B | EVAL | 2 | 2 |
| stack | main | E1F_T3 | EVAL | 10 | 10 |
| stack | main | E1F_WC_T3 | EVAL | 5 | 5 |
| stack | main | E1F_T4 | EVAL | 4 | 4 |
| stack | main | E1F_WC_T4 | EVAL | 2 | 2 |
| stack | refresh_offered_again | RESUBMIT | EVAL | 10 | 10 |
| stack | deadline_15s | LW_ED | DEADLINE_15S | 4 | 4 |
| stack | deadline_15s | LW_WD | DEADLINE_15S | 4 | 4 |
| stack | deadline_15s | LW_WC | DEADLINE_15S | 4 | 4 |
| stack | deadline_15s | LW_MR | DEADLINE_15S | 4 | 4 |
| stack | setup_answer_held | SETUPLATE | EVAL | 10 | 10 |
| stack | no_takeover | MF7 | EVAL | 10 | 10 |
| stack | no_takeover | MF3 | EVAL | 10 | 10 |
| stack | replanning | MK1 | EVAL | 10 | 10 |
| stack | replanning | MK0 | EVAL | 10 | 10 |
| stack_directed | directed | E1F_WC_T7 | CUUP_ORIGINAL_ANSWER | 1 | 1 |
| stack_directed | directed | E1F_T7 | CUUP_ORIGINAL_ANSWER | 1 | 1 |
| stack_directed | directed | E1F_T5 | EVAL | 2 | 2 |
| stack_directed | directed | E1F_WC_T5 | EVAL | 2 | 2 |
| stack_directed | directed | E1F_T6 | EVAL | 2 | 2 |
| stack_directed | directed | E1F_WC_T6 | EVAL | 2 | 2 |
| stack_directed | directed | E1F_T7 | EVAL | 2 | 2 |
| stack_directed | directed | E1F_WC_T7 | EVAL | 2 | 2 |
| stack_variants | variants | NONCOMPLETE | NO_REQUEST_CHECK | 2 | 2 |
| stack_variants | variants | HELD | NO_REQUEST_CHECK | 10 | 10 |
| stack_variants | variants | NONCOMPLETE | PERMIT_AT_TIMEOUT | 2 | 2 |
| stack_variants | variants | HELD | PERMIT_AT_TIMEOUT | 10 | 10 |
| stack_variants | variants | NONCOMPLETE2_DELAY | EVAL | 13 | 13 |
| stack_variants | variants | NONCOMPLETE | BOOKINGS_BY_F1_ID | 2 | 2 |
| stack_variants | variants | NONCOMPLETE2_DELAY | BOOKINGS_BY_F1_ID | 10 | 10 |
| stack_variants | source_complete_only | NONCOMPLETE | SOURCE_COMPLETE_ONLY | 10 | 10 |
| stack_variants | source_complete_only | GAP | SOURCE_COMPLETE_ONLY | 10 | 10 |
| stack_variants | source_complete_only | GAP | EVAL | 10 | 10 |

Runs whose outcome is not the expected one: 0

