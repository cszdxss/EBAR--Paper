# Time from the arrival o to the first handover inside the CU and to leaving

Partition 0, operators pooled. Quantiles 10/25/50/75/90% in seconds, over the arrivals in which the event is observed in the same segment; no wait W and no time-resolution rule. The first handover inside the CU counts only if it comes before leaving.

| Data set | Class | N | Variant | Arrivals | n inside | first inside: q10/25/50/75/90 | n leave | leave: q10/25/50/75/90 |
|---|---|---|---|---|---|---|---|---|
| Vienna LTE | vehicle | 1 | logged | 6059 | 1450 | 1.27 / 5.36 / 19.82 / 44.09 / 73.32 | 6036 | 1.52 / 4.03 / 13.55 / 43.81 / 93.46 |
| Vienna LTE | vehicle | 1 | noreturns | 4755 | 1374 | 1.43 / 7 / 23.09 / 48.41 / 75.67 | 4732 | 2.55 / 7.54 / 21.48 / 59.38 / 107.61 |
| Vienna LTE | vehicle | 3 | logged | 3583 | 1431 | 1.5 / 5.08 / 16.64 / 39.68 / 68.66 | 3560 | 1.66 / 4.8 / 19.76 / 72.8 / 151.62 |
| Vienna LTE | vehicle | 3 | noreturns | 2891 | 1329 | 1.52 / 6.24 / 20.15 / 44 / 73.97 | 2868 | 3.18 / 9.61 / 32.77 / 92.57 / 178.08 |
| Vienna LTE | vehicle | 7 | logged | 2318 | 1082 | 1.48 / 4.38 / 15.71 / 36.52 / 67.97 | 2295 | 1.63 / 5.51 / 23.41 / 100.99 / 232.37 |
| Vienna LTE | vehicle | 7 | noreturns | 1892 | 995 | 1.51 / 5.31 / 19.11 / 41.57 / 72.27 | 1869 | 3.56 / 10.13 / 39.32 / 126.11 / 262.09 |
| Vienna LTE | vehicle | 19 | logged | 1331 | 663 | 1.5 / 4.7 / 15.85 / 39.58 / 72.79 | 1309 | 1.8 / 5 / 27.03 / 133.01 / 384.36 |
| Vienna LTE | vehicle | 19 | noreturns | 1053 | 604 | 1.59 / 6.35 / 20.36 / 43.62 / 74.64 | 1031 | 3.54 / 11.23 / 47.95 / 184.8 / 460.92 |
| DoNext | railway | 1 | logged | 45025 | 7054 | 6 / 6 / 13 / 25 / 34 | 38747 | 6 / 6 / 18 / 48 / 136 |
| DoNext | railway | 1 | noreturns | 44249 | 6972 | 6 / 6 / 13 / 25 / 34.9 | 37982 | 6 / 6 / 18 / 49 / 139 |
| DoNext | railway | 3 | logged | 22311 | 7766 | 6 / 6 / 14 / 36 / 64.5 | 18640 | 6 / 6 / 12 / 98 / 197 |
| DoNext | railway | 3 | noreturns | 21779 | 7669 | 6 / 6 / 16 / 37 / 67 | 18121 | 6 / 6 / 12 / 115 / 203 |
| DoNext | railway | 7 | logged | 4990 | 2284 | 6 / 6 / 7 / 37 / 104 | 3382 | 6 / 6 / 7 / 140 / 439.9 |
| DoNext | railway | 7 | noreturns | 4978 | 2276 | 6 / 6 / 7 / 37 / 106 | 3370 | 6 / 6 / 7 / 140 / 439 |
| DoNext | railway | 19 | logged | 7 | 1 | 6 / 6 / 6 / 6 / 6 | 1 | 3 / 3 / 3 / 3 / 3 |
| DoNext | railway | 19 | noreturns | 7 | 1 | 6 / 6 / 6 / 6 / 6 | 1 | 3 / 3 / 3 / 3 / 3 |
| DoNext | vehicle | 1 | logged | 74804 | 14914 | 5 / 13 / 37 / 82 / 159 | 68264 | 3 / 7 / 23 / 73 / 172 |
| DoNext | vehicle | 1 | noreturns | 61588 | 14440 | 6 / 15 / 40 / 86 / 166 | 55089 | 6 / 12 / 36 / 94 / 205 |
| DoNext | vehicle | 3 | logged | 43497 | 14931 | 4 / 10 / 31 / 74 / 148 | 38058 | 3 / 9 / 30 / 106 / 260 |
| DoNext | vehicle | 3 | noreturns | 37115 | 14149 | 5 / 12 / 35 / 78 / 152 | 31710 | 6 / 14 / 43 / 132 / 298 |
| DoNext | vehicle | 7 | logged | 28041 | 11096 | 4 / 11 / 32 / 75 / 140 | 23325 | 3 / 8 / 31 / 133 / 360 |
| DoNext | vehicle | 7 | noreturns | 23667 | 10482 | 5 / 13 / 36 / 80 / 149 | 19024 | 6 / 14 / 49 / 172 / 412 |
| DoNext | vehicle | 19 | logged | 15742 | 6620 | 5 / 12 / 32 / 76 / 162 | 12436 | 3 / 8 / 31 / 130 / 382.5 |
| DoNext | vehicle | 19 | noreturns | 13504 | 6300 | 5 / 14 / 36 / 81 / 170 | 10242 | 6 / 14 / 46 / 169 / 439.9 |
| UCC 5G (LTE anchor) | static | 1 | logged | 25 | 2 | 47.1 / 47.25 / 47.5 / 47.75 / 47.9 | 21 | 2 / 3 / 6 / 19 / 73 |
| UCC 5G (LTE anchor) | static | 1 | noreturns | 17 | 2 | 47.1 / 47.25 / 47.5 / 47.75 / 47.9 | 13 | 2 / 4 / 7 / 20 / 162.6 |
| UCC 5G (LTE anchor) | static | 3 | logged | 23 | 4 | 2.6 / 3.5 / 25.5 / 47.25 / 47.7 | 19 | 2 / 3.5 / 7 / 25.5 / 76 |
| UCC 5G (LTE anchor) | static | 3 | noreturns | 15 | 4 | 2.6 / 3.5 / 25.5 / 47.25 / 47.7 | 11 | 2 / 7 / 10 / 46.5 / 185 |
| UCC 5G (LTE anchor) | static | 7 | logged | 4 | 3 | 8 / 17 / 32 / 449 / 699.2 | 1 | 4 / 4 / 4 / 4 / 4 |
| UCC 5G (LTE anchor) | static | 7 | noreturns | 2 | 2 | 88.4 / 218 / 434 / 650 / 779.6 | 0 | – / – / – / – / – |
| UCC 5G (LTE anchor) | static | 19 | logged | 21 | 4 | 2.6 / 3.5 / 25.5 / 47.25 / 47.7 | 18 | 2 / 3.25 / 7 / 16.75 / 62.5 |
| UCC 5G (LTE anchor) | static | 19 | noreturns | 13 | 4 | 2.6 / 3.5 / 25.5 / 47.25 / 47.7 | 10 | 2 / 7 / 9 / 19.75 / 84.2 |
| UCC 5G (LTE anchor) | vehicle | 1 | logged | 1515 | 239 | 2 / 13 / 39 / 76 / 161.6 | 1422 | 2 / 4 / 13 / 50 / 121.9 |
| UCC 5G (LTE anchor) | vehicle | 1 | noreturns | 1015 | 225 | 2.4 / 17 / 47 / 84 / 173 | 923 | 5 / 11 / 32 / 82 / 161.8 |
| UCC 5G (LTE anchor) | vehicle | 3 | logged | 767 | 238 | 2 / 6 / 29 / 59.75 / 114.3 | 680 | 2 / 4 / 16 / 85.75 / 231.2 |
| UCC 5G (LTE anchor) | vehicle | 3 | noreturns | 541 | 211 | 2 / 12 / 32 / 71 / 120 | 456 | 4.5 / 11 / 39 / 137.5 / 307 |
| UCC 5G (LTE anchor) | vehicle | 7 | logged | 496 | 155 | 3 / 6 / 21 / 50 / 108 | 420 | 2 / 4.75 / 14 / 80.25 / 246.6 |
| UCC 5G (LTE anchor) | vehicle | 7 | noreturns | 362 | 139 | 3 / 9.5 / 26 / 54.5 / 109 | 287 | 4 / 11 / 39 / 133 / 328.4 |
| UCC 5G (LTE anchor) | vehicle | 19 | logged | 234 | 89 | 2.8 / 5 / 17 / 59 / 127.2 | 169 | 2.8 / 5 / 17 / 129 / 340.4 |
| UCC 5G (LTE anchor) | vehicle | 19 | noreturns | 186 | 83 | 2.2 / 6 / 20 / 71.5 / 129.8 | 125 | 5 / 13 / 39 / 163 / 377.2 |
| SIGCOMM 2022 labelled files (N = 1 only) | pedestrian | 1 | logged | 72 | 14 | 0.99 / 20.87 / 51.12 / 84.44 / 92.41 | 67 | 6.02 / 15.72 / 45.88 / 159.57 / 183.69 |
| SIGCOMM 2022 labelled files (N = 1 only) | pedestrian | 1 | noreturns | 72 | 14 | 0.99 / 20.87 / 51.12 / 84.44 / 92.41 | 67 | 6.02 / 15.72 / 45.88 / 159.57 / 183.69 |
| SIGCOMM 2022 labelled files (N = 1 only) | static | 1 | logged | 0 | 0 | – / – / – / – / – | 0 | – / – / – / – / – |
| SIGCOMM 2022 labelled files (N = 1 only) | static | 1 | noreturns | 0 | 0 | – / – / – / – / – | 0 | – / – / – / – / – |
| SIGCOMM 2022 labelled files (N = 1 only) | vehicle | 1 | logged | 116 | 46 | 1.7 / 1.96 / 4.35 / 17.7 / 47.24 | 103 | 3.01 / 6.97 / 18.72 / 41.47 / 56.9 |
| SIGCOMM 2022 labelled files (N = 1 only) | vehicle | 1 | noreturns | 116 | 46 | 1.7 / 1.96 / 4.35 / 17.7 / 47.24 | 103 | 3.01 / 6.97 / 18.72 / 41.47 / 56.9 |
