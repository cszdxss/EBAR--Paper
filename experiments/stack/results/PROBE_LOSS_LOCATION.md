# Lost echo requests of the 20 ms probe rounds and UE2's synchronizations

Times in ms from $o$. A lost request is attributed to a synchronization when its estimated send time lies between the synchronization's start (the UE's receipt of the command) and its start + $I_{UL}$ + 100 ms.

| Round | Mode | Synchronizations (kind @ start, $I_{UL}$) | Gap between the two starts | Lost requests | Lost in the refresh's synchronization | Lost in the handover | Lost elsewhere | Gaps between replies above 100 ms (start: length) |
|---|---|---|---|---|---|---|---|---|
| u01 | ED | refresh_intracell @ 45, 176; handover @ 865, 126 | 820.7 | 6 | 6 | 0 | 0 | 863: 170 |
| u01 | WD | refresh_intracell @ 1715, 177; handover @ 2064, 182 | 349.5 | 15 | 11 | 0 | 4 | 1710: 667 |
| u01 | MR | handover @ 862, 162; refresh_intracell @ 1167, 148 | 304.3 | 8 | 6 | 0 | 2 | 830: 326; 1156: 350 |
| u01 | WC | handover @ 863, 170 | – | 2 | 0 | 0 | 2 | 859: 448 |
| u02 | ED | refresh_intracell @ 35, 183; handover @ 862, 123 | 826.9 | 3 | 0 | 1 | 2 | 821: 438 |
| u02 | WD | refresh_intracell @ 1709, 181; handover @ 2061, 185 | 351.8 | 15 | 12 | 1 | 2 | 1707: 681 |
| u02 | MR | handover @ 859, 127; refresh_intracell @ 1194, 146 | 334.1 | 7 | 5 | 0 | 2 | 835: 283; 1176: 462 |
| u02 | WC | handover @ 862, 129 | – | 1 | 0 | 0 | 1 | 861: 304 |
| u03 | ED | refresh_intracell @ 50, 198; handover @ 864, 170 | 813.7 | 1 | 0 | 0 | 1 | 851: 311 |
| u03 | WD | refresh_intracell @ 1713, 181; handover @ 2062, 177 | 348.5 | 3 | 0 | 0 | 3 | 1666: 274; 2068: 354 |
| u03 | MR | handover @ 865, 168; refresh_intracell @ 1158, 135 | 292.9 | 8 | 4 | 1 | 3 | 828: 336; 1164: 417 |
| u03 | WC | handover @ 866, 134 | – | 1 | 0 | 0 | 1 | 856: 271 |
| u04 | ED | refresh_intracell @ 39, 138; handover @ 861, 179 | 821.9 | 1 | 0 | 1 | 0 | 859: 351 |
| u04 | WD | refresh_intracell @ 1711, 175; handover @ 1960, 136 | 249.7 | 8 | 7 | 0 | 1 | 1706: 541 |
| u04 | MR | handover @ 862, 174; refresh_intracell @ 1196, 132 | 334.1 | 7 | 5 | 0 | 2 | 858: 323; 1181: 432 |
| u04 | WC | handover @ 860, 155 | – | 1 | 0 | 0 | 1 | 862: 281 |
| u05 | ED | refresh_intracell @ 38, 173; handover @ 862, 128 | 824.6 | 1 | 0 | 0 | 1 | 851: 268 |
| u05 | WD | refresh_intracell @ 1707, 145; handover @ 2066, 134 | 358.4 | 8 | 6 | 0 | 2 | 177: 231; 1701: 438 |
| u05 | MR | handover @ 858, 173; refresh_intracell @ 1202, 176 | 343.5 | 15 | 0 | 11 | 4 | 846: 647 |
| u05 | WC | handover @ 861, 130 | – | 1 | 0 | 1 | 0 | 854: 309 |
| u06 | ED | refresh_intracell @ 40, 169; handover @ 866, 126 | 825.9 | 2 | 0 | 0 | 2 | 822: 300 |
| u06 | WD | refresh_intracell @ 1719, 141; handover @ 2061, 171 | 342.6 | 15 | 10 | 0 | 5 | 1700: 661 |
| u06 | MR | handover @ 860, 179; refresh_intracell @ 1181, 175 | 320.9 | 10 | 7 | 0 | 3 | 821: 348; 1170: 506 |
| u06 | WC | handover @ 859, 132 | – | 3 | 0 | 0 | 3 | 815: 312 |
| u07 | ED | refresh_intracell @ 39, 184; handover @ 862, 193 | 823.2 | 10 | 6 | 0 | 4 | 828: 358 |
| u07 | WD | refresh_intracell @ 1716, 184; handover @ 2059, 186 | 342.6 | 16 | 11 | 0 | 5 | 1691: 686 |
| u07 | MR | handover @ 859, 131; refresh_intracell @ 1241, 131 | 382.0 | 7 | 5 | 0 | 2 | 866: 305; 1238: 425 |
| u07 | WC | handover @ 865, 176 | – | 1 | 0 | 0 | 1 | 862: 360 |
| u08 | ED | refresh_intracell @ 39, 138; handover @ 861, 172 | 822.0 | 8 | 5 | 0 | 3 | 845: 319 |
| u08 | WD | refresh_intracell @ 1713, 168; handover @ 1960, 131 | 247.5 | 8 | 7 | 0 | 1 | 1702: 587 |
| u08 | MR | handover @ 870, 131; refresh_intracell @ 1212, 185 | 342.1 | 12 | 8 | 0 | 4 | 808: 321; 1186: 504 |
| u08 | WC | handover @ 863, 174 | – | 1 | 0 | 0 | 1 | 864: 304 |

| Mode | Runs | Lost requests (all runs) | in the refresh's synchronization | in the handover | elsewhere | Start-to-start distance of the two synchronizations (min–max) | Longest gap between replies (min–max) |
|---|---|---|---|---|---|---|---|
| ED | 8 | 32 | 17 | 2 | 13 | 813.7–826.9 | 170–438 |
| WD | 8 | 88 | 64 | 1 | 23 | 247.5–358.4 | 354–686 |
| MR | 8 | 74 | 40 | 12 | 22 | 292.9–382.0 | 350–647 |
| WC | 8 | 11 | 0 | 1 | 10 | – | 271–448 |
