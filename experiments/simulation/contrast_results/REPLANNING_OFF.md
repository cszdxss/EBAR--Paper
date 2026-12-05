WC-SB without and with the re-planning of other UEs' reservations (without -> with; one value where both are equal).
Both have the move of a UE before its refresh; same planned start, same 40 test traces. Never authorized: handover
requests not authorized within their validity (corridor: 2.4 s; random arrivals: neither authorized nor at their
target). Delay: mean confirmation delay of the confirmed keys (ms). Wait: arrival to authorization of the
authorized requests, mean / 95th percentile (ms). Re-planned: keys whose reservation was re-planned.

| study | cell | keys confirmed | accepted, not confirmed | dedicated | never authorized | delayed | wait mean / p95 | targets | mean confirmation delay | re-planned (keys) |
|---|---|---|---|---|---|---|---|---|---|---|
| corridor | centre (latest start) | 2880 | 0 | 267 -> 226 | 1 -> 0 | 549 -> 291 | 30.9 / 200 -> 8.4 / 100 | 5759 -> 5760 | 11513.8 -> 11500 | 170 |
| corridor | T0 19.3 s (latest start) | 2880 | 0 | 2880 | 3 | 356 | 25.4 / 100 -> 25.4 / 100 | 5757 | 14000.7 | 0 |
| corridor | K 2 (latest start) | 2880 | 0 | 1680 -> 904 | 834 -> 78 | 3756 -> 2875 | 390 / 1600 -> 204.2 / 900 | 4926 -> 5682 | 10813.6 -> 10371.7 | 450 |
| corridor | T0 19.3 s, K 2 (latest start) | 2880 | 0 | 2880 | 50 | 2156 | 145.8 / 800 -> 145.8 / 800 | 5710 | 11405.4 | 0 |
| corridor | K 8 (latest start) | 2880 | 0 | 0 | 0 | 0 | 0 / 0 -> 0 / 0 | 5760 | 11599.2 | 0 |
| corridor | K 16 (latest start) | 2880 | 0 | 0 | 0 | 0 | 0 / 0 -> 0 / 0 | 5760 | 11599.2 | 0 |
| corridor | q 0.8, D 15 s (latest start) | 2880 | 0 | 780 -> 738 | 9 -> 2 | 737 -> 449 | 46.1 / 300 -> 18.4 / 100 | 5751 -> 5758 | 12013.1 -> 12007.8 | 201 |
| corridor | q 0.8, D 25 s (latest start) | 2880 | 0 | 197 -> 196 | 0 | 315 -> 293 | 11 / 100 -> 9.7 / 100 | 5760 | 13785.4 -> 13787.6 | 15 |
| corridor | q 0.8, D 40 s (latest start) | 2880 | 0 | 96 | 0 | 217 | 5.8 / 0 -> 5.8 / 0 | 5760 | 14336.7 | 0 |
| corridor | q 0.5, D 15 s (latest start) | 2880 | 0 | 1606 -> 1555 | 67 -> 30 | 1181 -> 894 | 100 / 700 -> 66.7 / 400 | 5693 -> 5730 | 12846.3 -> 12871.1 | 234 |
| corridor | q 0.5, D 25 s (latest start) | 2880 | 0 | 886 -> 881 | 4 -> 3 | 705 -> 638 | 41.9 / 300 -> 36.4 / 200 | 5756 -> 5757 | 17509 -> 17517.7 | 60 |
| corridor | q 0.5, D 40 s (latest start) | 2880 | 0 | 712 | 0 | 217 | 5.8 / 0 -> 5.8 / 0 | 5760 | 21307.9 | 0 |
| corridor | N 48 (latest start) | 1920 | 0 | 1036 -> 530 | 443 -> 11 | 2300 -> 1491 | 361.2 / 1600 -> 128.3 / 600 | 3397 -> 3829 | 10888.5 -> 10399.4 | 311 |
| corridor | N 12 (latest start) | 2400 | 0 | 0 | 0 | 16 | 0.5 / 0 -> 0.5 / 0 | 4800 | 11603.3 | 0 |
| corridor | S 1 s (latest start) | 2880 | 0 | 981 -> 429 | 192 -> 1 | 2401 -> 1260 | 253.5 / 1300 -> 54.6 / 300 | 5568 -> 5759 | 11712.6 -> 11461.8 | 677 |
| random arrivals | Base, start 1100 ms | 2400 | 0 | 1864 -> 1893 | 6 -> 1 | 933 -> 527 | 230.0 / 900 -> 78.5 / 400 | 2358 -> 2363 | 1197.8 -> 1275.9 | 556 |
| random arrivals | Base, start 2580 ms | 2400 | 0 | 1425 | 0 | 738 | 162.2 / 800 -> 162.2 / 800 | 2364 | 2294.8 | 0 |
| random arrivals | Long-tailed, start 1100 ms | 1950 -> 1882 | 74 -> 86 | 1556 -> 1518 | 228 -> 198 | 959 -> 668 | 223.0 / 1000 -> 92.7 / 500 | 2136 -> 2166 | 1238.8 -> 1302.9 | 367 |
| random arrivals | Long-tailed, start 2580 ms | 1282 | 160 | 802 | 464 | 839 | 111.1 / 600 -> 111.1 / 600 | 1899 | 2233.8 | 0 |
| random arrivals | K=1, start 1100 ms | 1817 -> 1820 | 0 | 1155 -> 1163 | 543 -> 541 | 1341 -> 1336 | 693.7 / 1800 -> 696.0 / 1800 | 1821 -> 1823 | 2052.9 -> 2029.5 | 47 |
| random arrivals | K=1, start 2580 ms | 1531 -> 1553 | 0 | 934 -> 930 | 289 -> 281 | 1348 -> 1321 | 647.6 / 1700 -> 611.4 / 1700 | 2075 -> 2083 | 2199.1 -> 2163.8 | 64 |
| random arrivals | K=4, start 1100 ms | 2400 | 0 | 1930 | 0 | 283 -> 282 | 37.4 / 300 -> 37.4 / 300 | 2364 | 1212.2 | 1 |
| random arrivals | K=4, start 2580 ms | 2400 | 0 | 1438 | 0 | 266 | 33.6 / 300 -> 33.6 / 300 | 2364 | 2259.0 | 0 |
| random arrivals | Key every 400 ms, start 1100 ms | 3568 -> 3559 | 0 | 2425 -> 2401 | 531 -> 405 | 1899 -> 1772 | 590.2 / 1800 -> 504.2 / 1600 | 3044 -> 3170 | 1687.7 -> 1803.4 | 266 |
| random arrivals | Key every 400 ms, start 2580 ms | 3199 -> 3195 | 0 | 2016 -> 2003 | 61 -> 64 | 1572 -> 1515 | 400.8 / 1400 -> 361.5 / 1300 | 3514 -> 3511 | 2044.6 -> 2045.9 | 91 |
| random arrivals | 11% qualifying, start 1100 ms | 2400 | 0 | 2302 -> 2307 | 67 -> 12 | 1317 -> 921 | 477.4 / 1400 -> 297.8 / 1200 | 2297 -> 2352 | 1287.7 -> 1408.0 | 856 |
| random arrivals | 11% qualifying, start 2580 ms | 2400 | 0 | 2230 | 68 | 1254 | 439.0 / 1400 -> 439.0 / 1400 | 2296 | 2707.9 | 0 |
| random arrivals | 5% qualifying, start 1100 ms | 2400 | 0 | 2358 -> 2363 | 77 -> 12 | 1362 -> 975 | 509.8 / 1500 -> 326.2 / 1200 | 2287 -> 2352 | 1296.3 -> 1420.8 | 875 |
| random arrivals | 5% qualifying, start 2580 ms | 2400 | 0 | 2325 | 77 | 1329 | 479.7 / 1500 -> 479.7 / 1500 | 2287 | 2749.7 | 0 |
| random arrivals | D=2.1 s, start 1100 ms | 2400 | 0 | 1864 | 6 | 933 | 230.0 / 900 -> 230.0 / 900 | 2358 | 1197.8 | 0 |
| random arrivals | D=2.1 s, start 1500 ms | 2400 | 0 | 1740 | 2 | 858 | 208.8 / 900 -> 208.8 / 900 | 2362 | 1533.1 | 0 |
| random arrivals | D=1.6 s, start 900 ms | 2400 | 0 | 1960 | 10 | 962 | 240.8 / 900 -> 240.8 / 900 | 2354 | 1031.6 | 0 |
