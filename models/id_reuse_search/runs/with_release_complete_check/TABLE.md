# Reuse of the CU UE identifier -- events by configuration (written by tabulate.py from the raw outputs)

Counts are distinct transitions on which the event fires (terminal observations: states). 0 = not reached.

| configuration | parameters | distinct states | distinct transitions | max depth | terminal | overflow | search |
|---|---|---|---|---|---|---|---|
| A1_default | `MAXFAIL=1 RC1=1` | 9,164,359 | 28,681,479 | 51 | 23,271 | 0 | no truncation |
| A2_no_du_id_reuse | `MAXFAIL=1 DUREUSE=0 RC1=1` | 8,166,847 | 25,938,501 | 49 | 14,663 | 0 | no truncation |
| A3_no_begin_after_rel | `MAXFAIL=1 BEGIN_AFTER_REL=0 RC1=1` | 5,640,837 | 17,789,265 | 45 | 16,583 | 0 | no truncation |
| A4_strict | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 RC1=1` | 5,051,411 | 16,146,639 | 45 | 11,135 | 0 | no truncation |
| A5_strict_single_path | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=1` | 825,467 | 2,209,621 | 43 | 2,729 | 0 | no truncation |
| A6_default_no_failure | `MAXFAIL=0 RC1=1` | 1,096,785 | 3,530,136 | 40 | 3,990 | 0 | no truncation |
| A7_strict_ngap_by_object | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 NGAPNUM=0 RC1=1` | 5,556,027 | 16,001,593 | 44 | 15,769 | 0 | no truncation |
| B1_strict_assoc_number_reused | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 AR=1 RC1=1` | 12,371,327 | 39,591,307 | 49 | 23,183 | 0 | no truncation |
| B2_strict_unordered | `MAXFAIL=1 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0 RC1=1` | 5,053,797 | 14,781,775 | 44 | 8,173 | 0 | no truncation |
| B3_strict_two_failures | `MAXFAIL=2 DUREUSE=0 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=1` | 6,003,527 | 16,296,227 | 52 | 16,430 | 0 | no truncation |
| B4_unordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0 RC1=1` | 6,524,667 | 18,796,331 | 44 | 11,627 | 0 | no truncation |
| B5_ordered_du_id_reuse | `MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 RC1=1` | 929,117 | 2,446,447 | 43 | 4,077 | 0 | no truncation |

| event | A1 | A2 | A3 | A4 | A5 | A6 | A7 | B1 | B2 | B3 | B4 | B5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P-a  C-REL certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2,000 | 0 |
| P-a  C-REL certified a claim on the removal of a DIFFERENT context instance | 248 | 0 | 0 | 0 | 0 | 124 | 0 | 0 | 0 | 0 | 10,796 | 0 |
| P-a  registry consumed a booking whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 784 | 0 |
| P-a  registry consumed a booking on the removal of a DIFFERENT context instance | 992 | 0 | 0 | 0 | 0 | 172 | 0 | 0 | 0 | 0 | 2,238 | 0 |
| P-a  Reset-ACK certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  Reset-ACK certified a claim whose context was created after that Reset was processed | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-a  (mutant) F1 Setup certified a claim whose DU context instance is still present | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-b  Release Complete that neither answers a command for lifecycle Y nor removed Y's context completed the removal of Y's UE object | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 19,788 | 0 |
| P-b  Release Request about lifecycle X was accepted for the UE object of lifecycle Y | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 36,218 | 0 |
| P-b(DU side)  Release Command issued for lifecycle X removed the DU context of lifecycle Y | 59,960 | 0 | 53,474 | 0 | 0 | 6,662 | 0 | 0 | 0 | 0 | 53,768 | 9,242 |
| P-b(NGAP)  AMF release command issued for lifecycle X was applied, by number, to the UE object of lifecycle Y | 75,190 | 64,566 | 65,354 | 56,378 | 0 | 8,078 | 0 | 96,176 | 0 | 0 | 0 | 0 |
| P-c  legitimate Release Complete processed by RRC, its own claim not certified | 96 | 0 | 0 | 0 | 0 | 48 | 0 | 67,424 | 0 | 0 | 0 | 0 |
| P-c  legitimate Release Complete dropped at the F1AP stage (tracked, not accepted) | 75,524 | 68,744 | 864 | 0 | 0 | 34,846 | 0 | 61,418 | 0 | 0 | 4,556 | 160 |
| premise  two uncertified claims carry the same CU UE number | 266,686 | 251,458 | 126,890 | 121,246 | 496 | 45,912 | 96,504 | 292,132 | 864 | 5,652 | 1,728 | 992 |
| premise  two uncertified claims carry the identical (number, association, epoch, DU UE id) | 4,136 | 0 | 0 | 0 | 0 | 712 | 0 | 0 | 0 | 0 | 0 | 0 |
| premise  Release Complete about lifecycle X processed while the number is held by lifecycle Y | 55,064 | 46,280 | 33,610 | 26,752 | 1,976 | 10,580 | 20,426 | 49,502 | 36,944 | 7,128 | 114,904 | 4,840 |
| premise  Release Request about lifecycle X processed while the number is held by lifecycle Y | 47,528 | 47,528 | 42,906 | 42,906 | 0 | 10,078 | 29,172 | 62,992 | 32,816 | 0 | 70,978 | 0 |
| premise  Release Request ignored by the release-request check | 47,528 | 47,528 | 42,906 | 42,906 | 0 | 10,078 | 29,172 | 62,992 | 32,816 | 0 | 34,760 | 0 |
| premise  a claim certified by C-REL | 364,612 | 325,188 | 210,192 | 185,816 | 30,176 | 163,874 | 197,554 | 196,168 | 661,434 | 97,122 | 909,918 | 34,480 |
| premise  claim of lifecycle X certified by C-REL while the number is held by lifecycle Y | 13,820 | 13,692 | 7,848 | 7,848 | 0 | 6,910 | 4,924 | 7,848 | 0 | 0 | 0 | 0 |
| premise  legitimate Release Complete (real removal of the claim's own instance, same incarnation) processed | 324,444 | 292,140 | 208,644 | 185,816 | 30,176 | 145,598 | 197,554 | 263,592 | 492,282 | 97,122 | 656,372 | 34,160 |
| premise  legitimate Release Complete processed while the number is held by another lifecycle | 11,776 | 11,776 | 7,848 | 7,848 | 0 | 5,888 | 4,924 | 7,848 | 0 | 0 | 0 | 0 |
| observation  real removal of the claim's instance, but the association was re-established before RRC processing | 171,650 | 163,886 | 130,906 | 126,014 | 21,036 | 0 | 183,516 | 281,176 | 219,932 | 110,182 | 293,756 | 22,104 |
| premise  registry consumed a tracked Release Complete | 317,114 | 293,174 | 118,664 | 111,444 | 15,336 | 78,782 | 156,444 | 203,716 | 189,722 | 58,422 | 238,850 | 16,698 |
| premise  Reset-ACK certified at least one claim | 27,188 | 21,338 | 19,394 | 17,236 | 2,478 | 0 | 19,390 | 34,968 | 23,494 | 16,364 | 30,836 | 2,866 |
| premise  Reset-ACK ignored (no matching recovery) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7,610 | 0 | 0 |
| premise  initial access deferred by the reset gate | 468 | 234 | 432 | 216 | 88 | 0 | 246 | 226 | 232 | 528 | 656 | 176 |
| observation  cookie-less release command dropped at the queue stage: tuple tracked by the registry | 891,824 | 820,786 | 557,928 | 523,556 | 169,944 | 186,050 | 536,134 | 904,800 | 829,756 | 621,764 | 977,944 | 180,312 |
| observation  release command dropped at the transmit stage (registry changed after the queue stage) | 1,021,494 | 945,844 | 367,968 | 350,376 | 51,724 | 31,656 | 452,994 | 644,032 | 156,794 | 360,730 | 176,200 | 54,690 |
| observation  Release Complete dropped at F1AP (tracked, not accepted) | 128,312 | 115,134 | 1,584 | 0 | 0 | 58,550 | 0 | 61,418 | 0 | 0 | 9,096 | 304 |
| observation  a claim certified by C-REL on an echo (DU had no such context) | 40,016 | 33,048 | 1,548 | 0 | 0 | 18,200 | 0 | 0 | 169,152 | 0 | 242,750 | 320 |
| observation  claim opened without any instance (never certifiable) | 178,356 | 151,408 | 83,722 | 72,154 | 10,864 | 0 | 58,272 | 171,842 | 27,616 | 133,740 | 32,246 | 12,608 |
| observation  DU removed a context on a release command without sending a Release Complete (no CU UE id stored) | 20,398 | 0 | 19,014 | 0 | 0 | 1,886 | 0 | 333,858 | 101,134 | 0 | 127,164 | 3,314 |
| observation  terminal state: uncertified claim although its DU context instance is gone | 6,892 | 4,480 | 3,326 | 2,344 | 766 | 1,568 | 2,836 | 13,924 | 2,314 | 4,844 | 3,372 | 1,060 |
| observation  terminal state: UE object waits for a Release Complete with an_release set | 0 | 0 | 0 | 0 | 1,432 | 0 | 0 | 0 | 4,678 | 8,616 | 6,636 | 2,096 |
| observation  a claim or booking settled on the removal of its OWN instance, caused by a command issued for another lifecycle | 5,432 | 0 | 3,638 | 0 | 0 | 2,464 | 0 | 0 | 0 | 0 | 18,862 | 744 |
| observation  a UE object removed on the removal of its OWN context, caused by a command issued for another lifecycle | 5,582 | 0 | 4,350 | 0 | 0 | 1,190 | 0 | 0 | 0 | 0 | 37,412 | 1,840 |
| RC check  Release Complete not applied to the holder of the number: it names a DU UE id the holder does not hold | 25,698 | 25,698 | 15,922 | 15,922 | 932 | 6,078 | 9,784 | 24,846 | 25,712 | 3,336 | 25,712 | 932 |
| RC check  Release Complete that removed the holder's OWN context was not applied (its F1 identity no longer matches) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| RC check  Release Complete of another lifecycle finished a DETACHED holder (association lost, release commanded) | 3,528 | 3,528 | 352 | 352 | 0 | 0 | 352 | 3,710 | 0 | 0 | 430 | 0 |
