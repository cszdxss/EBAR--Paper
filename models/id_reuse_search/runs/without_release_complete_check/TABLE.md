# Reuse of the CU UE identifier -- events by configuration (written by tabulate.py from the raw outputs)

Counts are distinct transitions on which the event fires (terminal observations: states). 0 = not reached.

| configuration | parameters | distinct states | distinct transitions | max depth | terminal | overflow | search |
|---|---|---|---|---|---|---|---|
| A1_default | `MAXFAIL=1 RC1=0` | 9,206,467 | 28,766,127 | 51 | 23,317 | 0 | no truncation |
| A2_no_du_id_reuse | `MAXFAIL=1 DUREUSE=0 RC1=0` | 8,208,955 | 26,023,149 | 49 | 14,709 | 0 | no truncation |
| A3_no_begin_after_rel | `MAXFAIL=1 BEGIN_AFTER_REL=0 RC1=0` | 5,671,797 | 17,858,637 | 45 | 16,655 | 0 | no truncation |
| A4_strict | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 RC1=0` | 5,082,371 | 16,216,011 | 45 | 11,207 | 0 | no truncation |
| A5_strict_single_path | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=0` | 826,535 | 2,211,849 | 43 | 2,733 | 0 | no truncation |
| A6_default_no_failure | `MAXFAIL=0 RC1=0` | 1,104,183 | 3,544,176 | 40 | 4,056 | 0 | no truncation |
| A7_strict_ngap_by_object | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 NGAPNUM=0 RC1=0` | 5,576,243 | 16,041,211 | 44 | 15,823 | 0 | no truncation |
| B1_strict_assoc_number_reused | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 AR=1 RC1=0` | 12,437,355 | 39,747,669 | 49 | 23,299 | 0 | no truncation |
| B2_strict_unordered | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0 RC1=0` | 5,065,877 | 14,809,395 | 44 | 8,213 | 0 | no truncation |
| B3_strict_two_failures | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=0` | 6,007,947 | 16,305,763 | 52 | 16,446 | 0 | no truncation |
| B4_unordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0 RC1=0` | 6,536,747 | 18,823,951 | 44 | 11,667 | 0 | no truncation |
| B5_ordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=0` | 930,185 | 2,448,675 | 43 | 4,081 | 0 | no truncation |
| N1_without_release_request_check | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 RR1=0 RC1=0` | 5,259,499 | 16,740,011 | 45 | 11,261 | 0 | no truncation |
| N2_crel_ignores_du_id | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_CREL_NODU=1 RC1=0` | 5,115,307 | 16,290,287 | 45 | 11,431 | 0 | no truncation |
| N3_crel_checks_holder | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_CREL_HOLDER=1 RC1=0` | 5,122,747 | 16,327,707 | 45 | 11,531 | 0 | no truncation |
| N4_settle_at_setup | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 MUT_SETTLE_AT_SETUP=1 RC1=0` | 4,940,539 | 15,807,383 | 44 | 11,207 | 0 | no truncation |
| N5_ack_without_match | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 MUT_ACK_ANY=1 RC1=0` | 6,007,947 | 16,305,763 | 52 | 16,446 | 0 | no truncation |

| event | A1 | A2 | A3 | A4 | A5 | A6 | A7 | B1 | B2 | B3 | B4 | B5 | N1 | N2 | N3 | N4 | N5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P-a  C-REL certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2,000 | 0 | 0 | 9,488 | 0 | 0 | 0 |
| P-a  C-REL certified a claim on the removal of a DIFFERENT context instance | 248 | 0 | 0 | 0 | 0 | 124 | 0 | 0 | 0 | 0 | 10,796 | 0 | 0 | 7,200 | 0 | 0 | 0 |
| P-a  registry consumed a booking whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 784 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  registry consumed a booking on the removal of a DIFFERENT context instance | 992 | 0 | 0 | 0 | 0 | 172 | 0 | 0 | 0 | 0 | 2,238 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  Reset-ACK certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  Reset-ACK certified a claim whose context was created after that Reset was processed | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  (mutant) F1 Setup certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 397,714 | 0 |
| P-b  Release Complete that neither answers a command for lifecycle Y nor removed Y's context completed the removal of Y's UE object | 28,968 | 28,968 | 16,250 | 16,250 | 932 | 6,024 | 10,112 | 28,532 | 25,712 | 3,336 | 45,930 | 932 | 33,312 | 16,250 | 16,666 | 16,182 | 3,336 |
| P-b  Release Request about lifecycle X was accepted for the UE object of lifecycle Y | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 36,218 | 0 | 42,906 | 0 | 0 | 0 | 0 |
| P-b(DU side)  Release Command issued for lifecycle X removed the DU context of lifecycle Y | 59,960 | 0 | 53,474 | 0 | 0 | 6,662 | 0 | 0 | 0 | 0 | 53,768 | 9,242 | 0 | 0 | 0 | 0 | 0 |
| P-b(NGAP)  AMF release command issued for lifecycle X was applied, by number, to the UE object of lifecycle Y | 73,792 | 63,168 | 64,960 | 55,984 | 0 | 8,022 | 0 | 95,814 | 0 | 0 | 0 | 0 | 69,196 | 55,984 | 58,248 | 53,904 | 0 |
| P-c  legitimate Release Complete processed by RRC, its own claim not certified | 96 | 0 | 0 | 0 | 0 | 48 | 0 | 67,452 | 0 | 0 | 0 | 0 | 0 | 4,680 | 7,848 | 0 | 0 |
| P-c  legitimate Release Complete dropped at the F1AP stage (tracked, not accepted) | 75,684 | 68,904 | 864 | 0 | 0 | 34,926 | 0 | 61,442 | 0 | 0 | 4,556 | 160 | 0 | 0 | 0 | 0 | 0 |
| premise  two uncertified claims carry the same CU UE number | 266,222 | 250,994 | 127,432 | 121,788 | 496 | 45,912 | 97,128 | 296,606 | 864 | 5,652 | 1,728 | 992 | 143,446 | 121,788 | 134,918 | 108,130 | 5,652 |
| premise  two uncertified claims carry the identical (number, association, epoch, DU UE id) | 4,136 | 0 | 0 | 0 | 0 | 712 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| premise  Release Complete about lifecycle X processed while the number is held by lifecycle Y | 54,806 | 46,022 | 33,586 | 26,728 | 1,976 | 10,526 | 20,402 | 49,478 | 36,944 | 7,128 | 114,904 | 4,840 | 47,880 | 26,728 | 27,528 | 26,520 | 7,128 |
| premise  Release Request about lifecycle X processed while the number is held by lifecycle Y | 47,528 | 47,528 | 42,906 | 42,906 | 0 | 10,078 | 29,172 | 62,992 | 32,816 | 0 | 70,978 | 0 | 42,906 | 42,906 | 42,906 | 42,906 | 0 |
| premise  Release Request ignored by the release-request check | 47,528 | 47,528 | 42,906 | 42,906 | 0 | 10,078 | 29,172 | 62,992 | 32,816 | 0 | 34,760 | 0 | 0 | 42,906 | 42,906 | 42,906 | 0 |
| premise  a claim certified by C-REL | 366,736 | 327,312 | 211,540 | 187,164 | 30,216 | 164,936 | 198,274 | 197,956 | 662,914 | 97,242 | 911,398 | 34,520 | 201,648 | 197,468 | 183,100 | 187,164 | 97,242 |
| premise  claim of lifecycle X certified by C-REL while the number is held by lifecycle Y | 13,820 | 13,692 | 7,848 | 7,848 | 0 | 6,910 | 4,924 | 7,848 | 0 | 0 | 0 | 0 | 14,932 | 10,692 | 0 | 7,848 | 0 |
| premise  legitimate Release Complete (real removal of the claim's own instance, same incarnation) processed | 326,508 | 294,204 | 209,992 | 187,164 | 30,216 | 146,630 | 198,274 | 265,408 | 493,346 | 97,242 | 657,436 | 34,200 | 201,648 | 186,204 | 188,900 | 187,164 | 97,242 |
| premise  legitimate Release Complete processed while the number is held by another lifecycle | 11,776 | 11,776 | 7,848 | 7,848 | 0 | 5,888 | 4,924 | 7,848 | 0 | 0 | 0 | 0 | 14,932 | 7,848 | 7,848 | 7,848 | 0 |
| observation  real removal of the claim's instance, but the association was re-established before RRC processing | 173,348 | 165,584 | 132,134 | 127,242 | 21,068 | 0 | 184,408 | 283,702 | 220,260 | 110,342 | 294,084 | 22,136 | 143,608 | 126,674 | 127,618 | 127,242 | 110,342 |
| premise  registry consumed a tracked Release Complete | 318,238 | 294,298 | 119,176 | 111,956 | 15,356 | 79,022 | 156,880 | 204,308 | 189,978 | 58,494 | 239,106 | 16,718 | 127,524 | 113,194 | 112,350 | 111,956 | 58,494 |
| premise  Reset-ACK certified at least one claim | 27,066 | 21,216 | 19,404 | 17,246 | 2,478 | 0 | 19,372 | 35,028 | 23,574 | 16,364 | 30,916 | 2,866 | 17,368 | 17,226 | 17,684 | 0 | 23,974 |
| premise  Reset-ACK ignored (no matching recovery) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7,610 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| premise  initial access deferred by the reset gate | 468 | 234 | 432 | 216 | 88 | 0 | 246 | 226 | 232 | 528 | 656 | 176 | 216 | 216 | 216 | 0 | 528 |
| observation  cookie-less release command dropped at the queue stage: tuple tracked by the registry | 890,324 | 819,286 | 558,052 | 523,680 | 169,944 | 185,872 | 536,150 | 905,040 | 829,780 | 621,764 | 977,968 | 180,312 | 532,586 | 525,000 | 525,960 | 523,680 | 621,764 |
| observation  release command dropped at the transmit stage (registry changed after the queue stage) | 1,024,842 | 949,192 | 369,206 | 351,614 | 51,772 | 31,826 | 454,030 | 645,578 | 157,018 | 360,922 | 176,424 | 54,738 | 356,568 | 354,338 | 352,198 | 351,614 | 360,922 |
| observation  Release Complete dropped at F1AP (tracked, not accepted) | 128,636 | 115,458 | 1,584 | 0 | 0 | 58,712 | 0 | 61,442 | 0 | 0 | 9,096 | 304 | 0 | 0 | 0 | 0 | 0 |
| observation  a claim certified by C-REL on an echo (DU had no such context) | 40,076 | 33,108 | 1,548 | 0 | 0 | 18,230 | 0 | 0 | 169,568 | 0 | 243,166 | 320 | 0 | 8,744 | 2,048 | 0 | 0 |
| observation  claim opened without any instance (never certifiable) | 178,314 | 151,366 | 83,810 | 72,242 | 10,864 | 0 | 58,272 | 171,950 | 27,616 | 133,740 | 32,246 | 12,608 | 73,272 | 72,242 | 72,336 | 64,302 | 133,740 |
| observation  DU removed a context on a release command without sending a Release Complete (no CU UE id stored) | 20,398 | 0 | 19,014 | 0 | 0 | 1,886 | 0 | 335,668 | 101,378 | 0 | 127,408 | 3,314 | 0 | 0 | 0 | 0 | 0 |
| observation  terminal state: uncertified claim although its DU context instance is gone | 6,900 | 4,488 | 3,324 | 2,342 | 766 | 1,584 | 2,830 | 13,964 | 2,330 | 4,844 | 3,388 | 1,060 | 2,350 | 2,412 | 2,604 | 2,342 | 4,844 |
| observation  terminal state: UE object waits for a Release Complete with an_release set | 0 | 0 | 0 | 0 | 1,432 | 0 | 0 | 0 | 4,678 | 8,616 | 6,636 | 2,096 | 0 | 0 | 0 | 0 | 8,616 |
| observation  a claim or booking settled on the removal of its OWN instance, caused by a command issued for another lifecycle | 5,432 | 0 | 3,638 | 0 | 0 | 2,464 | 0 | 0 | 0 | 0 | 18,862 | 744 | 0 | 0 | 0 | 0 | 0 |
| observation  a UE object removed on the removal of its OWN context, caused by a command issued for another lifecycle | 5,582 | 0 | 4,350 | 0 | 0 | 1,190 | 0 | 0 | 0 | 0 | 37,412 | 1,840 | 0 | 0 | 0 | 0 | 0 |
| RC check  Release Complete not applied to the holder of the number: it names a DU UE id the holder does not hold | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| RC check  Release Complete that removed the holder's OWN context was not applied (its F1 identity no longer matches) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| RC check  Release Complete of another lifecycle finished a DETACHED holder (association lost, release commanded) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
