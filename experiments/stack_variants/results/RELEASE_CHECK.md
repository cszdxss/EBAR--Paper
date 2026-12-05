# Permit of a handover that the UE does not complete, against both DU contexts

ms after the booking's ORDINARY_TIMEOUT; source = ebarxn-target-du (UE1's serving DU), target = ebarxn-target-du2. The last column says whether the permit is returned on release evidence (ORDINARY_RELEASED) after both DUs have removed their context and both Release Completes are matched; "Permit returned at the time-out" is the return of the build that returns the permit at the time-out (EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED). The time-out after o, the release gate, the RRC container of each command, the deferred and completed release, the CU's release commands and the EBAR_PT lines of each run: `release_check.jsonl`.

| Run | Build | Permit returned at the time-out | Source DU: command received | Source DU: context removed | Source Complete matched | Target DU: command received | Target DU: context removed | Target Complete matched | Permit returned on release evidence (reason) | UE1 received an RRC Release | Permit after both contexts removed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `NONCOMPLETE_S2N_i01_20261125T101620Z` | NO_REQUEST_CHECK | – | 0.6 | 1.2 | 1.5 | 0.4 | 1.4 | 1.6 | 1.6 (release_complete_late) | no | yes |
| `NONCOMPLETE_S2N_i02_20261125T101737Z` | NO_REQUEST_CHECK | – | 0.7 | 2.3 | 3.6 | 0.5 | 1.6 | 2.0 | 3.8 (release_complete_late) | no | yes |
| `HELD_S2N_n01_20261125T101854Z` | NO_REQUEST_CHECK | – | – | 53940.1 | – | 0.4 | 2.9 | 3.5 | – | no | no return on release evidence |
| `HELD_S2N_n02_20261125T102110Z` | NO_REQUEST_CHECK | – | – | 54434.8 | – | 1.2 | 3.4 | 3.8 | – | no | no return on release evidence |
| `HELD_S2N_n03_20261125T102328Z` | NO_REQUEST_CHECK | – | – | 54385.5 | – | 1.2 | 2.4 | 3.6 | – | no | no return on release evidence |
| `HELD_S2N_n04_20261125T102544Z` | NO_REQUEST_CHECK | – | – | 54503.0 | – | 0.7 | 1.6 | 1.9 | – | no | no return on release evidence |
| `HELD_S2N_n05_20261125T102801Z` | NO_REQUEST_CHECK | – | – | 54224.7 | – | 0.4 | 1.0 | 1.4 | – | no | no return on release evidence |
| `HELD_S2N_n06_20261125T103018Z` | NO_REQUEST_CHECK | – | – | 54124.2 | – | 0.7 | 1.6 | 2.2 | – | no | no return on release evidence |
| `HELD_S2N_n07_20261125T103235Z` | NO_REQUEST_CHECK | – | – | 53992.9 | – | 0.7 | 1.3 | 1.6 | – | no | no return on release evidence |
| `HELD_S2N_n08_20261125T103452Z` | NO_REQUEST_CHECK | – | – | 54821.7 | – | 0.5 | 1.2 | 2.1 | – | no | no return on release evidence |
| `HELD_S2N_n09_20261125T103708Z` | NO_REQUEST_CHECK | – | – | 54043.9 | – | 0.5 | 1.3 | 1.7 | – | no | no return on release evidence |
| `HELD_S2N_n10_20261125T103925Z` | NO_REQUEST_CHECK | – | – | 54375.5 | – | 0.5 | 1.3 | 2.0 | – | no | no return on release evidence |
| `NONCOMPLETE_S1T_i01_20261125T104142Z` | PERMIT_AT_TIMEOUT | 0.0 | 0.4 | 1.6 | 2.0 | 0.5 | 1.5 | 1.9 | 2.0 (release_complete_late) | no | yes |
| `NONCOMPLETE_S1T_i02_20261125T104259Z` | PERMIT_AT_TIMEOUT | 0.0 | 0.9 | 3.7 | 4.1 | 1.2 | 2.2 | 2.8 | 4.2 (release_complete_late) | no | yes |
| `HELD_S1T_t01_20261125T104416Z` | PERMIT_AT_TIMEOUT | 0.0 | – | 54849.9 | – | 1.3 | 3.9 | 4.5 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t02_20261125T104633Z` | PERMIT_AT_TIMEOUT | 0.0 | – | 54301.6 | – | 0.7 | 3.6 | 4.6 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t03_20261125T104850Z` | PERMIT_AT_TIMEOUT | 0.0 | – | 54394.2 | – | 0.5 | 1.9 | 2.4 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t04_20261125T105107Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 0.8 | 1.9 | 2.7 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t05_20261125T105224Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 1.0 | 2.0 | 3.0 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t06_20261125T105341Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 0.4 | 1.6 | 4.4 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t07_20261125T105458Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 1.3 | 3.3 | 4.6 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t08_20261125T105615Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 0.8 | 2.0 | 2.5 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t09_20261125T105732Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 1.2 | 3.0 | 3.7 | – | no | no return on release evidence; returned at the time-out |
| `HELD_S1T_t10_20261125T105849Z` | PERMIT_AT_TIMEOUT | 0.0 | – | – | – | 0.3 | 1.1 | 1.4 | – | no | no return on release evidence; returned at the time-out |
| `NONCOMPLETE2_DELAY_S1AB_p01_20261125T110006Z` | EVAL | – | 1.1 | 2.6 | 904.3 | 1.7 | 3.8 | 4.2 | 904.4 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_p02_20261125T110123Z` | EVAL | – | 1.6 | 2.5 | 905.0 | 0.8 | 1.7 | 4.1 | 905.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_p03_20261125T110240Z` | EVAL | – | 0.3 | 1.1 | 902.7 | 2.7 | 3.5 | 4.0 | 902.8 (release_complete_late) | no | yes |
| `NONCOMPLETE_S1AB_i01_20261125T110357Z` | BOOKINGS_BY_F1_ID | – | 1.4 | 3.3 | 3.7 | 1.5 | 2.4 | 2.7 | 3.8 (release_complete_late) | no | yes |
| `NONCOMPLETE_S1AB_i02_20261125T110514Z` | BOOKINGS_BY_F1_ID | – | 1.8 | 3.5 | 4.8 | 1.5 | 2.2 | 3.0 | 4.8 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_01_20261125T110631Z` | EVAL | – | 0.3 | 1.2 | 902.1 | 0.4 | 1.1 | 1.4 | 902.1 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_01_20261125T110748Z` | BOOKINGS_BY_F1_ID | – | 1.5 | 2.5 | 903.0 | 0.8 | 2.1 | 2.4 | 903.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_02_20261125T110905Z` | EVAL | – | 1.2 | 2.2 | 903.0 | 1.7 | 2.8 | 3.1 | 903.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_02_20261125T111021Z` | BOOKINGS_BY_F1_ID | – | 0.3 | 1.8 | 903.1 | 0.4 | 1.4 | 2.1 | 903.1 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_03_20261125T111138Z` | EVAL | – | 2.0 | 2.6 | 903.0 | 0.5 | 1.1 | 1.3 | 903.1 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_03_20261125T111255Z` | BOOKINGS_BY_F1_ID | – | 0.6 | 1.7 | 903.2 | 1.2 | 2.1 | 2.5 | 903.2 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_04_20261125T111411Z` | EVAL | – | 2.4 | 3.9 | 904.9 | 2.0 | 3.2 | 3.6 | 904.9 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_04_20261125T111528Z` | BOOKINGS_BY_F1_ID | – | 2.7 | 4.7 | 906.2 | 1.4 | 2.6 | 3.3 | 906.2 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_05_20261125T111644Z` | EVAL | – | 1.3 | 2.1 | 903.1 | 1.1 | 2.3 | 2.7 | 903.1 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_05_20261125T111800Z` | BOOKINGS_BY_F1_ID | – | 0.5 | 1.3 | 902.1 | 0.7 | 1.4 | 1.7 | 902.2 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_06_20261125T111916Z` | EVAL | – | 0.4 | 1.4 | 902.0 | 0.5 | 1.6 | 2.0 | 902.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_06_20261125T112033Z` | BOOKINGS_BY_F1_ID | – | 0.7 | 1.6 | 902.3 | 0.5 | 2.5 | 3.4 | 902.3 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_07_20261125T112149Z` | EVAL | – | 1.7 | 3.2 | 904.2 | 1.3 | 2.3 | 2.6 | 904.3 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_07_20261125T112306Z` | BOOKINGS_BY_F1_ID | – | 2.0 | 2.9 | 905.0 | 2.0 | 2.9 | 3.8 | 905.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_08_20261125T112422Z` | EVAL | – | 1.0 | 2.8 | 904.5 | 1.1 | 2.9 | 4.5 | 904.5 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_08_20261125T112538Z` | BOOKINGS_BY_F1_ID | – | 1.9 | 3.9 | 905.3 | 0.6 | 4.5 | 4.8 | 905.4 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_09_20261125T112655Z` | EVAL | – | 0.5 | 1.9 | 903.6 | 0.5 | 1.5 | 1.9 | 903.6 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_09_20261125T112812Z` | BOOKINGS_BY_F1_ID | – | 4.4 | 5.1 | 906.4 | 5.5 | 6.9 | 8.1 | 906.4 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b1_10_20261125T112928Z` | EVAL | – | 0.8 | 1.6 | 903.0 | 0.9 | 1.7 | 2.0 | 903.0 (release_complete_late) | no | yes |
| `NONCOMPLETE2_DELAY_S1AB_b0_10_20261125T113044Z` | BOOKINGS_BY_F1_ID | – | 1.1 | 2.2 | 904.4 | 1.7 | 4.4 | 5.0 | 904.4 (release_complete_late) | no | yes |
| `NONCOMPLETE_f01_20261125T113201Z` | SOURCE_COMPLETE_ONLY | – | 0.3 | 1.2 | 1.6 | 5.2 | 183.0 | 183.8 | 1.6 (release_complete_late) | yes | no (permit 1.6 before 183.8) |
| `NONCOMPLETE_f02_20261125T113550Z` | SOURCE_COMPLETE_ONLY | – | 0.8 | 2.0 | 2.4 | 2.8 | 179.1 | 180.9 | 2.4 (release_complete_late) | yes | no (permit 2.4 before 180.9) |
| `NONCOMPLETE_f03_20261125T113939Z` | SOURCE_COMPLETE_ONLY | – | 0.5 | 1.2 | 1.5 | 2.7 | 170.1 | 170.9 | 1.5 (release_complete_late) | yes | no (permit 1.5 before 170.9) |
| `NONCOMPLETE_f04_20261125T114328Z` | SOURCE_COMPLETE_ONLY | – | 1.0 | 2.3 | 2.7 | 6.2 | 180.2 | 180.7 | 2.8 (release_complete_late) | yes | no (permit 2.8 before 180.7) |
| `NONCOMPLETE_f05_20261125T115359Z` | SOURCE_COMPLETE_ONLY | – | 0.4 | 1.1 | 3.3 | 7.2 | 178.5 | 179.0 | 3.3 (release_complete_late) | yes | no (permit 3.3 before 179.0) |
| `NONCOMPLETE_f06_20261125T115752Z` | SOURCE_COMPLETE_ONLY | – | 0.6 | 1.5 | 2.5 | 5.7 | 184.3 | 186.9 | 2.5 (release_complete_late) | yes | no (permit 2.5 before 186.9) |
| `NONCOMPLETE_f07_20261125T120145Z` | SOURCE_COMPLETE_ONLY | – | 0.4 | 1.2 | 1.5 | 2.8 | 175.2 | 176.0 | 1.5 (release_complete_late) | yes | no (permit 1.5 before 176.0) |
| `NONCOMPLETE_f08_20261125T120538Z` | SOURCE_COMPLETE_ONLY | – | 0.4 | 1.4 | 1.7 | 4.4 | 164.9 | 165.4 | 1.7 (release_complete_late) | yes | no (permit 1.7 before 165.4) |
| `NONCOMPLETE_f09_20261125T120921Z` | SOURCE_COMPLETE_ONLY | – | 1.3 | 2.8 | 3.3 | 6.0 | 171.5 | 171.9 | 3.3 (release_complete_late) | yes | no (permit 3.3 before 171.9) |
| `NONCOMPLETE_f10_20261125T121313Z` | SOURCE_COMPLETE_ONLY | – | 0.6 | 1.6 | 2.0 | 4.2 | 172.3 | 174.0 | 2.0 (release_complete_late) | yes | no (permit 2.0 before 174.0) |
