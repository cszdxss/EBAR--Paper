WC-SB with both rules off -> with moving first alone (re-planning off) -> with both rules. Never authorized:
handover requests not authorized within their validity (corridor: 2.4 s) or neither authorized nor at their
target (random arrivals). Delay: mean confirmation delay of the confirmed keys (ms). Same planned start, totals
over the 40 test traces.

| study | cell | never authorized | targets | keys confirmed | dedicated | mean confirmation delay |
|---|---|---|---|---|---|---|
| corridor | T0 11.3 s, q 0.5, K 4, D 15 s (latest start) | 1164 -> 67 -> 30 | 4596 -> 5693 -> 5730 | 2880 -> 2880 -> 2880 | 1593 -> 1606 -> 1555 | 12801.9 -> 12846.3 -> 12871.1 |
| corridor | T0 11.3 s, q 0.5, K 4, D 25 s (latest start) | 1802 -> 4 -> 3 | 3958 -> 5756 -> 5757 | 2880 -> 2880 -> 2880 | 886 -> 886 -> 881 | 17504.6 -> 17509 -> 17517.7 |
| corridor | T0 11.3 s, q 0.5, K 4, D 40 s (latest start) | 2164 -> 0 -> 0 | 3596 -> 5760 -> 5760 | 2880 -> 2880 -> 2880 | 712 -> 712 -> 712 | 21303.9 -> 21307.9 -> 21307.9 |
| corridor | T0 11.3 s, q 0.8, K 4, D 15 s (latest start) | 437 -> 9 -> 2 | 5323 -> 5751 -> 5758 | 2880 -> 2880 -> 2880 | 778 -> 780 -> 738 | 11997.9 -> 12013.1 -> 12007.8 |
| corridor | T0 11.3 s, q 0.8, K 4, D 25 s (latest start) | 606 -> 0 -> 0 | 5154 -> 5760 -> 5760 | 2880 -> 2880 -> 2880 | 197 -> 197 -> 196 | 13781 -> 13785.4 -> 13787.6 |
| corridor | T0 11.3 s, q 0.8, K 4, D 40 s (latest start) | 657 -> 0 -> 0 | 5103 -> 5760 -> 5760 | 2880 -> 2880 -> 2880 | 96 -> 96 -> 96 | 14332.3 -> 14336.7 -> 14336.7 |
| random arrivals | Base, start 1100 ms | 7 -> 6 -> 1 | 2357 -> 2358 -> 2363 | 2400 -> 2400 -> 2400 | 1865 -> 1864 -> 1893 | 1198.2 -> 1197.8 -> 1275.9 |
| random arrivals | Base, start 2580 ms | 47 -> 0 -> 0 | 2317 -> 2364 -> 2364 | 2400 -> 2400 -> 2400 | 1425 -> 1425 -> 1425 | 2292.6 -> 2294.8 -> 2294.8 |
| random arrivals | 11% qualifying, start 1100 ms | 109 -> 67 -> 12 | 2255 -> 2297 -> 2352 | 2400 -> 2400 -> 2400 | 2303 -> 2302 -> 2307 | 1288.6 -> 1287.7 -> 1408.0 |
| random arrivals | 11% qualifying, start 2580 ms | 468 -> 68 -> 68 | 1896 -> 2296 -> 2296 | 2400 -> 2400 -> 2400 | 2223 -> 2230 -> 2230 | 2703.0 -> 2707.9 -> 2707.9 |
