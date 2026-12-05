# Runs on the builds with one check changed and on the evaluated build

Times in ms from o. Permit = EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED (the build that returns the permit at the time-out) or ORDINARY_RELEASED (release evidence); source / target context = CLEANUP_COMPLETE of UE1's context at ebarxn-target-du / ebarxn-target-du2 after the booking's time-out. A permit counts as returned within the observation when it comes back in either way. "to the end of the log": the source context is still at the DU when its log ends.

## Per scenario and build

| Scenario | Build | Runs | UE2 holds UE1's former CU UE number | UE2's reservation | Key confirmed | … ms from o | Permit returned within the observation | UE2 receives an RRC Release | … ms from o |
|---|---|---|---|---|---|---|---|---|---|
| HELD | NO_REQUEST_CHECK | 10 | 10 | INSTALL_REJECTED code 5 (10) | 0 | – | 0 | 10 | 46817.6 to 47597.5 |
| HELD | PERMIT_AT_TIMEOUT | 10 | 10 | ARMED (10) | 10 | 1067.9 to 1174.4 | 10 | 0 | – |
| NONCOMPLETE | NO_REQUEST_CHECK | 2 | 2 | ARMED (2) | 2 | 1120.3 to 1136.0 | 2 | 0 | – |
| NONCOMPLETE | PERMIT_AT_TIMEOUT | 2 | 2 | ARMED (2) | 2 | 1142.6 to 1147.4 | 2 | 0 | – |
| NONCOMPLETE | BOOKINGS_BY_F1_ID | 2 | 2 | ARMED (2) | 2 | 1105.9 to 1177.9 | 2 | 0 | – |
| NONCOMPLETE2_DELAY | EVAL | 13 | 13 | ARMED (13) | 13 | 1097.6 to 1184.8 | 13 | 0 | – |
| NONCOMPLETE2_DELAY | BOOKINGS_BY_F1_ID | 10 | 10 | INSTALL_REJECTED code 6 (10) | 0 | – | 10 | 0 | – |

## Per run

UE2's removal at the CU and the release-gate line of each run: `variants.jsonl`.

| Run | Build | K | Observation | UE2 holds UE1's former CU UE number | UE2's reservation (at) | Key confirmed | Booking's time-out | Permit returned | Target context removed | Source context removed | Source context present after the permit | UE2 receives an RRC Release |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `HELD_S2N_n01_20261125T101854Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.7) | – | -438.0 | – | -435.1 | 53502.1 | – | 46817.6 |
| `HELD_S2N_n02_20261125T102110Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.5) | – | -498.6 | – | -495.2 | 53936.1 | – | 47188.0 |
| `HELD_S2N_n03_20261125T102328Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.0) | – | -453.7 | – | -451.3 | 53931.8 | – | 47259.7 |
| `HELD_S2N_n04_20261125T102544Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.3) | – | -534.2 | – | -532.6 | 53968.8 | – | 47296.2 |
| `HELD_S2N_n05_20261125T102801Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (6.8) | – | -481.5 | – | -480.5 | 53743.2 | – | 47051.8 |
| `HELD_S2N_n06_20261125T103018Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.1) | – | -499.8 | – | -498.2 | 53624.4 | – | 46971.7 |
| `HELD_S2N_n07_20261125T103235Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (7.4) | – | -459.8 | – | -458.5 | 53533.1 | – | 46931.8 |
| `HELD_S2N_n08_20261125T103452Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (6.6) | – | -481.6 | – | -480.4 | 54340.1 | – | 47597.5 |
| `HELD_S2N_n09_20261125T103708Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (9.4) | – | -514.6 | – | -513.3 | 53529.3 | – | 46900.0 |
| `HELD_S2N_n10_20261125T103925Z` | NO_REQUEST_CHECK | 1 | 65000 | yes | INSTALL_REJECTED code 5 (12.0) | – | -450.3 | – | -449.0 | 53925.2 | – | 47216.2 |
| `HELD_S1T_t01_20261125T104416Z` | PERMIT_AT_TIMEOUT | 1 | 65000 | yes | ARMED (9.1) | 1132.2 | -507.3 | -507.3 at the time-out | -503.4 | 54342.6 | 54849.9 | – |
| `HELD_S1T_t02_20261125T104633Z` | PERMIT_AT_TIMEOUT | 1 | 65000 | yes | ARMED (7.0) | 1112.1 | -449.5 | -449.5 at the time-out | -445.9 | 53852.1 | 54301.5 | – |
| `HELD_S1T_t03_20261125T104850Z` | PERMIT_AT_TIMEOUT | 1 | 65000 | yes | ARMED (5.8) | 1165.1 | -500.7 | -500.7 at the time-out | -498.8 | 53893.5 | 54394.2 | – |
| `HELD_S1T_t04_20261125T105107Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (7.5) | 1162.5 | -528.6 | -528.6 at the time-out | -526.7 | – | to the end of the log | – |
| `HELD_S1T_t05_20261125T105224Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (6.3) | 1101.4 | -527.3 | -527.3 at the time-out | -525.3 | – | to the end of the log | – |
| `HELD_S1T_t06_20261125T105341Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (7.0) | 1100.4 | -466.4 | -466.4 at the time-out | -464.8 | – | to the end of the log | – |
| `HELD_S1T_t07_20261125T105458Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (7.2) | 1140.4 | -466.7 | -466.7 at the time-out | -463.4 | – | to the end of the log | – |
| `HELD_S1T_t08_20261125T105615Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (6.3) | 1174.4 | -514.7 | -514.7 at the time-out | -512.7 | – | to the end of the log | – |
| `HELD_S1T_t09_20261125T105732Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (8.2) | 1105.7 | -513.4 | -513.4 at the time-out | -510.3 | – | to the end of the log | – |
| `HELD_S1T_t10_20261125T105849Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (7.2) | 1067.9 | -475.3 | -475.3 at the time-out | -474.2 | – | to the end of the log | – |
| `NONCOMPLETE_S2N_i01_20261125T101620Z` | NO_REQUEST_CHECK | 1 | 5000 | yes | ARMED (4.1) | 1120.3 | -450.0 | -448.3 on release evidence (release_complete_late) | -448.6 | -448.8 | -0.4 | – |
| `NONCOMPLETE_S2N_i02_20261125T101737Z` | NO_REQUEST_CHECK | 1 | 5000 | yes | ARMED (11.5) | 1136.0 | -511.7 | -508.0 on release evidence (release_complete_late) | -510.2 | -509.4 | -1.5 | – |
| `NONCOMPLETE_S1T_i01_20261125T104142Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (6.7) | 1142.6 | -473.3 | -473.3 at the time-out; -471.3 on release evidence (release_complete_late) | -471.8 | -471.7 | 1.6 | – |
| `NONCOMPLETE_S1T_i02_20261125T104259Z` | PERMIT_AT_TIMEOUT | 1 | 5000 | yes | ARMED (5.7) | 1147.4 | -502.5 | -502.5 at the time-out; -498.4 on release evidence (release_complete_late) | -500.4 | -498.8 | 3.7 | – |
| `NONCOMPLETE_S1AB_i01_20261125T110357Z` | BOOKINGS_BY_F1_ID | 1 | 5000 | yes | ARMED (8.7) | 1105.9 | -458.3 | -454.5 on release evidence (release_complete_late) | -455.9 | -455.0 | -0.5 | – |
| `NONCOMPLETE_S1AB_i02_20261125T110514Z` | BOOKINGS_BY_F1_ID | 1 | 5000 | yes | ARMED (6.6) | 1177.9 | -512.4 | -507.6 on release evidence (release_complete_late) | -510.2 | -508.9 | -1.3 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_01_20261125T110631Z` | EVAL | 2 | 5000 | yes | ARMED (8.0) | 1144.5 | -481.9 | 420.2 on release evidence (release_complete_late) | -480.8 | -480.7 | -900.9 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_02_20261125T110905Z` | EVAL | 2 | 5000 | yes | ARMED (8.1) | 1151.6 | -505.9 | 397.2 on release evidence (release_complete_late) | -503.1 | -503.6 | -900.8 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_03_20261125T111138Z` | EVAL | 2 | 5000 | yes | ARMED (5.8) | 1148.1 | -548.3 | 354.7 on release evidence (release_complete_late) | -547.2 | -545.7 | -900.4 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_04_20261125T111411Z` | EVAL | 2 | 5000 | yes | ARMED (5.8) | 1184.8 | -511.7 | 393.3 on release evidence (release_complete_late) | -508.5 | -507.8 | -901.1 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_05_20261125T111644Z` | EVAL | 2 | 5000 | yes | ARMED (10.9) | 1135.8 | -544.6 | 358.5 on release evidence (release_complete_late) | -542.3 | -542.5 | -901.0 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_06_20261125T111916Z` | EVAL | 2 | 5000 | yes | ARMED (8.8) | 1097.7 | -468.8 | 433.2 on release evidence (release_complete_late) | -467.2 | -467.4 | -900.6 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_07_20261125T112149Z` | EVAL | 2 | 5000 | yes | ARMED (7.6) | 1097.6 | -500.9 | 403.4 on release evidence (release_complete_late) | -498.6 | -497.7 | -901.1 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_08_20261125T112422Z` | EVAL | 2 | 5000 | yes | ARMED (10.2) | 1109.6 | -501.8 | 402.7 on release evidence (release_complete_late) | -499.0 | -499.0 | -901.7 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_09_20261125T112655Z` | EVAL | 2 | 5000 | yes | ARMED (7.4) | 1110.7 | -504.9 | 398.7 on release evidence (release_complete_late) | -503.4 | -503.0 | -901.7 | – |
| `NONCOMPLETE2_DELAY_S1AB_b1_10_20261125T112928Z` | EVAL | 2 | 5000 | yes | ARMED (5.7) | 1104.1 | -472.7 | 430.3 on release evidence (release_complete_late) | -471.1 | -471.2 | -901.4 | – |
| `NONCOMPLETE2_DELAY_S1AB_p01_20261125T110006Z` | EVAL | 2 | 5000 | yes | ARMED (7.1) | 1104.3 | -547.0 | 357.4 on release evidence (release_complete_late) | -543.2 | -544.4 | -901.7 | – |
| `NONCOMPLETE2_DELAY_S1AB_p02_20261125T110123Z` | EVAL | 2 | 5000 | yes | ARMED (7.3) | 1141.0 | -477.0 | 428.0 on release evidence (release_complete_late) | -475.4 | -474.6 | -902.6 | – |
| `NONCOMPLETE2_DELAY_S1AB_p03_20261125T110240Z` | EVAL | 2 | 5000 | yes | ARMED (7.0) | 1143.8 | -568.7 | 334.1 on release evidence (release_complete_late) | -565.2 | -567.6 | -901.7 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_01_20261125T110748Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (8.1) | – | -456.4 | 446.7 on release evidence (release_complete_late) | -454.2 | -453.9 | -900.5 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_02_20261125T111021Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (7.4) | – | -495.6 | 407.5 on release evidence (release_complete_late) | -494.2 | -493.8 | -901.3 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_03_20261125T111255Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (6.5) | – | -533.8 | 369.4 on release evidence (release_complete_late) | -531.6 | -532.1 | -901.5 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_04_20261125T111528Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (8.3) | – | -487.4 | 418.9 on release evidence (release_complete_late) | -484.7 | -482.7 | -901.5 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_05_20261125T111800Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (8.0) | – | -514.1 | 388.0 on release evidence (release_complete_late) | -512.7 | -512.8 | -900.9 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_06_20261125T112033Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (6.4) | – | -472.5 | 429.8 on release evidence (release_complete_late) | -470.0 | -470.9 | -900.8 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_07_20261125T112306Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (6.9) | – | -500.9 | 404.1 on release evidence (release_complete_late) | -498.0 | -498.0 | -902.1 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_08_20261125T112538Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (8.3) | – | -491.1 | 414.3 on release evidence (release_complete_late) | -486.6 | -487.2 | -901.4 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_09_20261125T112812Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (5.9) | – | -475.0 | 431.4 on release evidence (release_complete_late) | -468.1 | -470.0 | -901.3 | – |
| `NONCOMPLETE2_DELAY_S1AB_b0_10_20261125T113044Z` | BOOKINGS_BY_F1_ID | 2 | 5000 | yes | INSTALL_REJECTED code 6 (6.0) | – | -471.9 | 432.6 on release evidence (release_complete_late) | -467.4 | -469.7 | -902.3 | – |
