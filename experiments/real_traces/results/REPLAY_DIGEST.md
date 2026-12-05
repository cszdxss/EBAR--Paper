# Replay of recorded handover sequences: digest over all cells

Source: `data/replay_{on,first,off}_{A,B}.json`, `data/start_sweep.json`, `data/openireland.json`; written by `../replay/digest.py`. The cells behind every count are listed in `REPLAY_DIGEST_CELLS.md`.

## a. Definitions

1. A cell: data set and class of the records (Vienna LTE vehicle, DoNext vehicle and railway, UCC 5G vehicle, SIGCOMM 2022 vehicle and pedestrian), N (sites per CU: 1, 3, 7, 19; stage A holds N 1, 7 and 19, stage B N 3), variant (changes as logged / returns removed), deadline D (3.1, 15, 30 s) and K = C_start (2, 4); 40 test traces, 60 keys each (2,400 keys per cell). N = 1 is a gNB of one site; for N > 1 the sites of an operator are grouped into CUs of N sites by region growing on the graph of observed changes between sites, starting from the site with the most changes and adding the neighbour with the most changes toward the CU.
2. Latest planned start: D - 500 - 20 ms. Trained: chosen on the 20 training traces (most keys confirmed by d plus satisfied targets, ties: fewer procedures, then the earlier start) over the corridor's grid of starts.
3. ED-S immediate refresh (no planned start); TC timer without reservation; TC-ST timer with starts spread by arrival order; WC EBAR with one planned start; WC-SB EBAR with further offers.
4. Count pairs: keys confirmed by d / dedicated synchronizations; inside requests delayed at least once / not authorized within their validity; outgoing requests / carried as takeover / not admitted in their validity; tasks failed before / after authorization.
5. Configurations: `on`, the evaluated configuration (the outgoing handover takes a waiting refresh over); `first`, the same with the takeover by an outgoing handover switched off (EBAR schemes only); `off`, the timer schemes with the takeover switched off.

Cells: 216 per configuration; 160 ran in `on`, 160 in `first`; 56 not run (no drawable record in the evaluation half; listed in the cells file). Tasks failed before or after authorization: 0 over every cell, scheme and configuration.

## b. WC at the latest start against ED-S, evaluated configuration: dedicated as % of ED-S's; keys confirmed by d as % of keys

| data set | class | N | variant | D (s) | K 2: WC ded / ED-S ded (%) | K 2: WC conf / keys (%) | K 4: WC ded / ED-S ded (%) | K 4: WC conf / keys (%) |
|---|---|---|---|---|---|---|---|---|
| donext | railway | 1 | logged | 15 | 1794 / 2400 (74.8) | 2398 / 2400 (99.9) | 1794 / 2400 (74.8) | 2400 / 2400 (100.0) |
| donext | railway | 1 | logged | 30 | 843 / 2400 (35.1) | 2399 / 2400 (100.0) | 843 / 2400 (35.1) | 2400 / 2400 (100.0) |
| donext | railway | 1 | noreturns | 15 | 1866 / 2400 (77.8) | 2397 / 2400 (99.9) | 1866 / 2400 (77.8) | 2400 / 2400 (100.0) |
| donext | railway | 1 | noreturns | 30 | 881 / 2400 (36.7) | 2397 / 2400 (99.9) | 881 / 2400 (36.7) | 2400 / 2400 (100.0) |
| donext | railway | 3 | logged | 15 | 1529 / 2400 (63.7) | 2396 / 2400 (99.8) | 1529 / 2400 (63.7) | 2400 / 2400 (100.0) |
| donext | railway | 3 | logged | 30 | 630 / 2400 (26.2) | 2400 / 2400 (100.0) | 629 / 2400 (26.2) | 2400 / 2400 (100.0) |
| donext | railway | 3 | noreturns | 15 | 1624 / 2400 (67.7) | 2399 / 2400 (100.0) | 1620 / 2400 (67.5) | 2400 / 2400 (100.0) |
| donext | railway | 3 | noreturns | 30 | 662 / 2400 (27.6) | 2398 / 2400 (99.9) | 662 / 2400 (27.6) | 2400 / 2400 (100.0) |
| donext | railway | 7 | logged | 15 | 1347 / 2400 (56.1) | 2399 / 2400 (100.0) | 1345 / 2400 (56.0) | 2400 / 2400 (100.0) |
| donext | railway | 7 | logged | 30 | 540 / 2400 (22.5) | 2400 / 2400 (100.0) | 539 / 2400 (22.5) | 2400 / 2400 (100.0) |
| donext | railway | 7 | noreturns | 15 | 1357 / 2400 (56.5) | 2396 / 2400 (99.8) | 1352 / 2400 (56.3) | 2400 / 2400 (100.0) |
| donext | railway | 7 | noreturns | 30 | 538 / 2400 (22.4) | 2397 / 2400 (99.9) | 538 / 2400 (22.4) | 2400 / 2400 (100.0) |
| donext | vehicle | 1 | logged | 15 | 1382 / 2400 (57.6) | 2396 / 2400 (99.8) | 1381 / 2400 (57.5) | 2400 / 2400 (100.0) |
| donext | vehicle | 1 | logged | 30 | 1003 / 2400 (41.8) | 2399 / 2400 (100.0) | 1003 / 2400 (41.8) | 2400 / 2400 (100.0) |
| donext | vehicle | 1 | noreturns | 15 | 1647 / 2400 (68.6) | 2394 / 2400 (99.8) | 1647 / 2400 (68.6) | 2400 / 2400 (100.0) |
| donext | vehicle | 1 | noreturns | 30 | 1282 / 2400 (53.4) | 2399 / 2400 (100.0) | 1282 / 2400 (53.4) | 2400 / 2400 (100.0) |
| donext | vehicle | 3 | logged | 15 | 1410 / 2400 (58.8) | 2398 / 2400 (99.9) | 1409 / 2400 (58.7) | 2400 / 2400 (100.0) |
| donext | vehicle | 3 | logged | 30 | 1014 / 2400 (42.2) | 2398 / 2400 (99.9) | 1013 / 2400 (42.2) | 2400 / 2400 (100.0) |
| donext | vehicle | 3 | noreturns | 15 | 1619 / 2400 (67.5) | 2399 / 2400 (100.0) | 1616 / 2400 (67.3) | 2400 / 2400 (100.0) |
| donext | vehicle | 3 | noreturns | 30 | 1177 / 2400 (49.0) | 2399 / 2400 (100.0) | 1176 / 2400 (49.0) | 2400 / 2400 (100.0) |
| donext | vehicle | 7 | logged | 15 | 1358 / 2400 (56.6) | 2396 / 2400 (99.8) | 1356 / 2400 (56.5) | 2400 / 2400 (100.0) |
| donext | vehicle | 7 | logged | 30 | 1027 / 2400 (42.8) | 2399 / 2400 (100.0) | 1027 / 2400 (42.8) | 2400 / 2400 (100.0) |
| donext | vehicle | 7 | noreturns | 15 | 1638 / 2400 (68.2) | 2399 / 2400 (100.0) | 1638 / 2400 (68.2) | 2400 / 2400 (100.0) |
| donext | vehicle | 7 | noreturns | 30 | 1211 / 2400 (50.5) | 2399 / 2400 (100.0) | 1210 / 2400 (50.4) | 2400 / 2400 (100.0) |
| donext | vehicle | 19 | logged | 15 | 1413 / 2400 (58.9) | 2396 / 2400 (99.8) | 1408 / 2400 (58.7) | 2400 / 2400 (100.0) |
| donext | vehicle | 19 | logged | 30 | 1028 / 2400 (42.8) | 2399 / 2400 (100.0) | 1028 / 2400 (42.8) | 2400 / 2400 (100.0) |
| donext | vehicle | 19 | noreturns | 15 | 1642 / 2400 (68.4) | 2398 / 2400 (99.9) | 1641 / 2400 (68.4) | 2400 / 2400 (100.0) |
| donext | vehicle | 19 | noreturns | 30 | 1221 / 2400 (50.9) | 2397 / 2400 (99.9) | 1220 / 2400 (50.8) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | logged | 3.1 | 2313 / 2400 (96.4) | 2400 / 2400 (100.0) | 2313 / 2400 (96.4) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | logged | 15 | 1699 / 2400 (70.8) | 2399 / 2400 (100.0) | 1699 / 2400 (70.8) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | logged | 30 | 1329 / 2400 (55.4) | 2400 / 2400 (100.0) | 1329 / 2400 (55.4) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | noreturns | 3.1 | 2313 / 2400 (96.4) | 2400 / 2400 (100.0) | 2313 / 2400 (96.4) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | noreturns | 15 | 1699 / 2400 (70.8) | 2399 / 2400 (100.0) | 1699 / 2400 (70.8) | 2400 / 2400 (100.0) |
| sigcomm22 | pedestrian | 1 | noreturns | 30 | 1329 / 2400 (55.4) | 2400 / 2400 (100.0) | 1329 / 2400 (55.4) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | logged | 3.1 | 1711 / 2400 (71.3) | 2400 / 2400 (100.0) | 1711 / 2400 (71.3) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | logged | 15 | 1104 / 2400 (46.0) | 2398 / 2400 (99.9) | 1103 / 2400 (46.0) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | logged | 30 | 597 / 2400 (24.9) | 2399 / 2400 (100.0) | 597 / 2400 (24.9) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | noreturns | 3.1 | 1711 / 2400 (71.3) | 2400 / 2400 (100.0) | 1711 / 2400 (71.3) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | noreturns | 15 | 1104 / 2400 (46.0) | 2398 / 2400 (99.9) | 1103 / 2400 (46.0) | 2400 / 2400 (100.0) |
| sigcomm22 | vehicle | 1 | noreturns | 30 | 597 / 2400 (24.9) | 2399 / 2400 (100.0) | 597 / 2400 (24.9) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 1 | logged | 15 | 1050 / 2400 (43.8) | 2393 / 2400 (99.7) | 1050 / 2400 (43.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 1 | logged | 30 | 668 / 2400 (27.8) | 2399 / 2400 (100.0) | 668 / 2400 (27.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 1 | noreturns | 15 | 1492 / 2400 (62.2) | 2398 / 2400 (99.9) | 1492 / 2400 (62.2) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 1 | noreturns | 30 | 1082 / 2400 (45.1) | 2398 / 2400 (99.9) | 1082 / 2400 (45.1) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 3 | logged | 15 | 1008 / 2400 (42.0) | 2393 / 2400 (99.7) | 1007 / 2400 (42.0) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 3 | logged | 30 | 632 / 2400 (26.3) | 2398 / 2400 (99.9) | 632 / 2400 (26.3) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 3 | noreturns | 15 | 1364 / 2400 (56.8) | 2398 / 2400 (99.9) | 1363 / 2400 (56.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 3 | noreturns | 30 | 884 / 2400 (36.8) | 2398 / 2400 (99.9) | 884 / 2400 (36.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 7 | logged | 15 | 900 / 2400 (37.5) | 2398 / 2400 (99.9) | 899 / 2400 (37.5) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 7 | logged | 30 | 573 / 2400 (23.9) | 2399 / 2400 (100.0) | 573 / 2400 (23.9) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 7 | noreturns | 15 | 1374 / 2400 (57.2) | 2394 / 2400 (99.8) | 1373 / 2400 (57.2) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 7 | noreturns | 30 | 956 / 2400 (39.8) | 2399 / 2400 (100.0) | 956 / 2400 (39.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 19 | logged | 15 | 1005 / 2400 (41.9) | 2398 / 2400 (99.9) | 1004 / 2400 (41.8) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 19 | logged | 30 | 682 / 2400 (28.4) | 2399 / 2400 (100.0) | 682 / 2400 (28.4) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 19 | noreturns | 15 | 1345 / 2400 (56.0) | 2396 / 2400 (99.8) | 1342 / 2400 (55.9) | 2400 / 2400 (100.0) |
| ucc5g | vehicle | 19 | noreturns | 30 | 914 / 2400 (38.1) | 2397 / 2400 (99.9) | 914 / 2400 (38.1) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | logged | 3.1 | 1898 / 2400 (79.1) | 2400 / 2400 (100.0) | 1898 / 2400 (79.1) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | logged | 15 | 936 / 2400 (39.0) | 2400 / 2400 (100.0) | 936 / 2400 (39.0) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | logged | 30 | 497 / 2400 (20.7) | 2400 / 2400 (100.0) | 497 / 2400 (20.7) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | noreturns | 3.1 | 2020 / 2400 (84.2) | 2400 / 2400 (100.0) | 2020 / 2400 (84.2) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | noreturns | 15 | 1205 / 2400 (50.2) | 2397 / 2400 (99.9) | 1203 / 2400 (50.1) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 1 | noreturns | 30 | 787 / 2400 (32.8) | 2399 / 2400 (100.0) | 787 / 2400 (32.8) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | logged | 3.1 | 1825 / 2400 (76.0) | 2400 / 2400 (100.0) | 1825 / 2400 (76.0) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | logged | 15 | 931 / 2400 (38.8) | 2398 / 2400 (99.9) | 931 / 2400 (38.8) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | logged | 30 | 564 / 2400 (23.5) | 2399 / 2400 (100.0) | 564 / 2400 (23.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | noreturns | 3.1 | 2028 / 2400 (84.5) | 2400 / 2400 (100.0) | 2028 / 2400 (84.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | noreturns | 15 | 1116 / 2400 (46.5) | 2396 / 2400 (99.8) | 1113 / 2400 (46.4) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 3 | noreturns | 30 | 748 / 2400 (31.2) | 2399 / 2400 (100.0) | 748 / 2400 (31.2) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | logged | 3.1 | 1869 / 2400 (77.9) | 2400 / 2400 (100.0) | 1869 / 2400 (77.9) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | logged | 15 | 947 / 2400 (39.5) | 2398 / 2400 (99.9) | 947 / 2400 (39.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | logged | 30 | 543 / 2400 (22.6) | 2396 / 2400 (99.8) | 543 / 2400 (22.6) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | noreturns | 3.1 | 2004 / 2400 (83.5) | 2400 / 2400 (100.0) | 2004 / 2400 (83.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | noreturns | 15 | 1137 / 2400 (47.4) | 2398 / 2400 (99.9) | 1136 / 2400 (47.3) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 7 | noreturns | 30 | 738 / 2400 (30.8) | 2400 / 2400 (100.0) | 738 / 2400 (30.8) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | logged | 3.1 | 1845 / 2400 (76.9) | 2400 / 2400 (100.0) | 1845 / 2400 (76.9) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | logged | 15 | 856 / 2400 (35.7) | 2400 / 2400 (100.0) | 853 / 2400 (35.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | logged | 30 | 543 / 2400 (22.6) | 2400 / 2400 (100.0) | 541 / 2400 (22.5) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | noreturns | 3.1 | 2015 / 2400 (84.0) | 2400 / 2400 (100.0) | 2015 / 2400 (84.0) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | noreturns | 15 | 1113 / 2400 (46.4) | 2396 / 2400 (99.8) | 1112 / 2400 (46.3) | 2400 / 2400 (100.0) |
| vienna_lte | vehicle | 19 | noreturns | 30 | 820 / 2400 (34.2) | 2397 / 2400 (99.9) | 819 / 2400 (34.1) | 2400 / 2400 (100.0) |

Summed over the 160 cells: WC dedicated 194,153 = 50.6% of ED-S's 384,000; WC confirmed 383,861 of 384,000 keys (100.0%).

## c. WC against TC, evaluated configuration (more / same / fewer = WC against TC)

| start | cells | confirmed by d: more / same / fewer | WC total | TC total | dedicated: more / same / fewer | WC total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 160 | 105 / 55 / 0 | 383,861 | 380,763 | 105 / 55 / 0 | 194,153 | 190,884 |
| trained | 160 | 18 / 81 / 61 | 383,723 | 383,972 | 49 / 79 / 32 | 202,193 | 197,774 |
| best of latest / trained | 160 | 18 / 89 / 53 | 383,880 | 383,972 | 24 / 76 / 60 | 195,674 | 197,505 |

By K (latest and trained):

K = 2:

| start | cells | confirmed by d: more / same / fewer | WC total | TC total | dedicated: more / same / fewer | WC total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 80 / 0 / 0 | 191,861 | 188,790 | 80 / 0 / 0 | 97,103 | 93,861 |
| trained | 80 | 5 / 14 / 61 | 191,723 | 191,986 | 36 / 19 / 25 | 104,935 | 100,288 |

K = 4:

| start | cells | confirmed by d: more / same / fewer | WC total | TC total | dedicated: more / same / fewer | WC total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 25 / 55 / 0 | 192,000 | 191,973 | 25 / 55 / 0 | 97,050 | 97,023 |
| trained | 80 | 13 / 67 / 0 | 192,000 | 191,986 | 13 / 60 / 7 | 97,258 | 97,486 |

Best of latest / trained: for each scheme the start of the two that confirms the most keys, ties by fewer dedicated. In 49 of 160 cells the trained start equals the latest for both schemes, so only one start is compared there. The start sweep below compares every start of a grid.

## d1. TC-ST against TC, evaluated configuration (more / same / fewer = TC-ST against TC)

| start | cells | confirmed by d: more / same / fewer | TC-ST total | TC total | dedicated: more / same / fewer | TC-ST total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 160 | 0 / 160 / 0 | 380,763 | 380,763 | 0 / 160 / 0 | 190,884 | 190,884 |
| trained | 160 | 0 / 160 / 0 | 383,972 | 383,972 | 0 / 160 / 0 | 197,774 | 197,774 |
| best of latest / trained | 160 | 0 / 160 / 0 | 383,972 | 383,972 | 0 / 160 / 0 | 197,505 | 197,505 |

By K (latest and trained):

K = 2:

| start | cells | confirmed by d: more / same / fewer | TC-ST total | TC total | dedicated: more / same / fewer | TC-ST total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 0 / 80 / 0 | 188,790 | 188,790 | 0 / 80 / 0 | 93,861 | 93,861 |
| trained | 80 | 0 / 80 / 0 | 191,986 | 191,986 | 0 / 80 / 0 | 100,288 | 100,288 |

K = 4:

| start | cells | confirmed by d: more / same / fewer | TC-ST total | TC total | dedicated: more / same / fewer | TC-ST total | TC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 0 / 80 / 0 | 191,973 | 191,973 | 0 / 80 / 0 | 97,023 | 97,023 |
| trained | 80 | 0 / 80 / 0 | 191,986 | 191,986 | 0 / 80 / 0 | 97,486 | 97,486 |

Best of latest / trained: for each scheme the start of the two that confirms the most keys, ties by fewer dedicated. In 49 of 160 cells the trained start equals the latest for both schemes, so only one start is compared there. The start sweep below compares every start of a grid.

## d2. WC-SB against WC, evaluated configuration (more / same / fewer = WC-SB against WC)

| start | cells | confirmed by d: more / same / fewer | WC-SB total | WC total | dedicated: more / same / fewer | WC-SB total | WC total |
|---|---|---|---|---|---|---|---|
| latest | 160 | 0 / 160 / 0 | 383,861 | 383,861 | 0 / 160 / 0 | 194,153 | 194,153 |
| trained | 160 | 28 / 128 / 4 | 383,881 | 383,723 | 35 / 124 / 1 | 224,361 | 202,193 |
| best of latest / trained | 160 | 25 / 135 / 0 | 383,932 | 383,880 | 28 / 132 / 0 | 216,118 | 195,674 |

By K (latest and trained):

K = 2:

| start | cells | confirmed by d: more / same / fewer | WC-SB total | WC total | dedicated: more / same / fewer | WC-SB total | WC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 0 / 80 / 0 | 191,861 | 191,861 | 0 / 80 / 0 | 97,103 | 97,103 |
| trained | 80 | 28 / 48 / 4 | 191,881 | 191,723 | 35 / 44 / 1 | 127,103 | 104,935 |

K = 4:

| start | cells | confirmed by d: more / same / fewer | WC-SB total | WC total | dedicated: more / same / fewer | WC-SB total | WC total |
|---|---|---|---|---|---|---|---|
| latest | 80 | 0 / 80 / 0 | 192,000 | 192,000 | 0 / 80 / 0 | 97,050 | 97,050 |
| trained | 80 | 0 / 80 / 0 | 192,000 | 192,000 | 0 / 80 / 0 | 97,258 | 97,258 |

Best of latest / trained: for each scheme the start of the two that confirms the most keys, ties by fewer dedicated. In 70 of 160 cells the trained start equals the latest for both schemes, so only one start is compared there. The start sweep below compares every start of a grid.

## c'. Best start of the sweep (`data/start_sweep.json`: Vienna LTE, vehicle, changes as logged; every start of the grid)

For each scheme the start of the sweep that confirms the most keys (ties: fewer dedicated), evaluated configuration. Cells covered: N 1, D 15 s, K 2, N 1, D 15 s, K 4, N 1, D 3.1 s, K 2, N 1, D 3.1 s, K 4, N 1, D 30 s, K 2, N 1, D 30 s, K 4, N 7, D 15 s, K 2, N 7, D 15 s, K 4, N 7, D 3.1 s, K 2, N 7, D 3.1 s, K 4, N 7, D 30 s, K 2, N 7, D 30 s, K 4.

| pair | cells | confirmed: more / same / fewer | totals | dedicated: more / same / fewer | totals |
|---|---|---|---|---|---|
| WC vs TC | 12 | 0 / 10 / 2 | 28,796 / 28,800 | 0 / 5 / 7 | 13,455 / 13,892 |
| TC-ST vs TC | 12 | 0 / 12 / 0 | 28,800 / 28,800 | 0 / 12 / 0 | 13,892 / 13,892 |
| WC-SB vs WC | 12 | 2 / 10 / 0 | 28,800 / 28,796 | 2 / 10 / 0 | 16,071 / 13,455 |
| WC-SB vs TC | 12 | 0 / 12 / 0 | 28,800 / 28,800 | 2 / 5 / 5 | 16,071 / 13,892 |

## e. Requests inside the CU and outgoing handovers, evaluated configuration

| start | inside delayed: WC more / same / fewer than TC | WC total | TC total | inside never authorized: more / same / fewer | WC total | TC total |
|---|---|---|---|---|---|---|
| latest | 141 / 19 / 0 | 22,268 | 8,399 | 56 / 104 / 0 | 185 | 0 |
| trained | 121 / 25 / 14 | 18,384 | 9,146 | 36 / 123 / 1 | 78 | 1 |

| scheme | outgoing requests | carried as takeover | not admitted in validity | keys not confirmed: outgoing request expired |
|---|---|---|---|---|
| ED-S | 142,408 | 0 | 0 | 0 |
| TC, latest | 142,408 | 126,935 | 1 | 1 |
| TC, trained | 142,408 | 124,212 | 6 | 6 |
| TC-ST, latest | 142,408 | 126,935 | 1 | 1 |
| TC-ST, trained | 142,408 | 124,212 | 6 | 6 |
| WC, latest | 142,408 | 126,844 | 139 | 139 |
| WC, trained | 142,408 | 121,188 | 254 | 254 |
| WC-SB, latest | 142,408 | 126,844 | 139 | 139 |
| WC-SB, trained | 142,408 | 105,545 | 119 | 119 |

## f. WC, the evaluated configuration against the takeover by an outgoing handover switched off

| start | field | evaluated more / same / fewer | total evaluated | total takeover off | largest difference (evaluated - off), cell | smallest difference, cell |
|---|---|---|---|---|---|---|
| latest | confirmed | 136 / 24 / 0 | 383,861 | 266,884 | +1541, ucc5g|vehicle|N1|logged|D30|K4 | +0, sigcomm22|pedestrian|N1|logged|D3.1|K2 |
| latest | dedicated | 4 / 30 / 126 | 194,153 | 203,956 | +3, donext|railway|N3|noreturns|D15|K2 | -390, vienna_lte|vehicle|N1|logged|D3.1|K2 |
| latest | out_not_admitted | 0 / 4 / 156 | 139 | 119,568 | +0, sigcomm22|pedestrian|N1|noreturns|D3.1|K4 | -1541, ucc5g|vehicle|N1|logged|D30|K2 |
| latest | not_confirmed_out_expired | 0 / 24 / 136 | 139 | 117,116 | +0, vienna_lte|vehicle|N7|noreturns|D3.1|K4 | -1541, ucc5g|vehicle|N1|logged|D30|K2 |
| trained | confirmed | 65 / 93 / 2 | 383,723 | 380,005 | +184, vienna_lte|vehicle|N19|logged|D30|K2 | -2, donext|railway|N1|logged|D15|K2 |
| trained | dedicated | 0 / 5 / 155 | 202,193 | 369,288 | +0, ucc5g|vehicle|N1|logged|D15|K2 | -1852, vienna_lte|vehicle|N1|logged|D30|K2 |
| trained | out_not_admitted | 62 / 86 / 12 | 254 | 388 | +16, donext|railway|N3|noreturns|D15|K2 | -66, sigcomm22|vehicle|N1|logged|D3.1|K4 |
| trained | not_confirmed_out_expired | 62 / 98 / 0 | 254 | 1 | +16, donext|railway|N3|noreturns|D15|K2 | +0, donext|railway|N1|logged|D15|K4 |

## g. OpenIreland O-RAN (`data/openireland.json`; no UE leaves the CU)

| records | D (s) | K | scheme | start (ms) | confirmed / keys | dedicated | trained on (recorded / shuffled) |
|---|---|---|---|---|---|---|---|
| recorded | 3.1 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 3.1 | 2 | TC | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 2 | TC | 1310 | 367 / 367 | 353 | - / - |
| recorded | 3.1 | 2 | TC | 1945 | 367 / 367 | 346 | - / - |
| recorded | 3.1 | 2 | TC | 2300 | 367 / 367 | 342 | yes / yes |
| recorded | 3.1 | 2 | TC | 2580 | 362 / 367 | 333 | - / - |
| recorded | 3.1 | 2 | TC-ST | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 2 | TC-ST | 1310 | 367 / 367 | 353 | - / - |
| recorded | 3.1 | 2 | TC-ST | 1945 | 367 / 367 | 348 | - / - |
| recorded | 3.1 | 2 | TC-ST | 2300 | 367 / 367 | 343 | yes / yes |
| recorded | 3.1 | 2 | TC-ST | 2580 | 367 / 367 | 338 | - / - |
| recorded | 3.1 | 2 | WC | 40 | 356 / 367 | 356 | yes / yes |
| recorded | 3.1 | 2 | WC | 675 | 335 / 367 | 327 | - / - |
| recorded | 3.1 | 2 | WC | 1310 | 333 / 367 | 320 | - / - |
| recorded | 3.1 | 2 | WC | 1945 | 333 / 367 | 314 | - / - |
| recorded | 3.1 | 2 | WC | 2580 | 334 / 367 | 308 | - / - |
| recorded | 3.1 | 2 | WC-SB | 675 | 367 / 367 | 355 | - / - |
| recorded | 3.1 | 2 | WC-SB | 1310 | 367 / 367 | 351 | - / - |
| recorded | 3.1 | 2 | WC-SB | 1945 | 366 / 367 | 345 | - / - |
| recorded | 3.1 | 2 | WC-SB | 2100 | 365 / 367 | 343 | yes / yes |
| recorded | 3.1 | 2 | WC-SB | 2580 | 366 / 367 | 337 | - / - |
| recorded | 3.1 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 3.1 | 4 | TC | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 4 | TC | 1310 | 367 / 367 | 352 | - / - |
| recorded | 3.1 | 4 | TC | 1945 | 367 / 367 | 345 | - / - |
| recorded | 3.1 | 4 | TC | 2580 | 367 / 367 | 338 | yes / yes |
| recorded | 3.1 | 4 | TC-ST | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 4 | TC-ST | 1310 | 367 / 367 | 352 | - / - |
| recorded | 3.1 | 4 | TC-ST | 1945 | 367 / 367 | 345 | - / - |
| recorded | 3.1 | 4 | TC-ST | 2580 | 367 / 367 | 338 | yes / yes |
| recorded | 3.1 | 4 | WC | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 4 | WC | 1310 | 367 / 367 | 352 | - / - |
| recorded | 3.1 | 4 | WC | 1945 | 367 / 367 | 345 | - / - |
| recorded | 3.1 | 4 | WC | 2580 | 367 / 367 | 338 | yes / yes |
| recorded | 3.1 | 4 | WC-SB | 675 | 367 / 367 | 358 | - / - |
| recorded | 3.1 | 4 | WC-SB | 1310 | 367 / 367 | 352 | - / - |
| recorded | 3.1 | 4 | WC-SB | 1945 | 367 / 367 | 345 | - / - |
| recorded | 3.1 | 4 | WC-SB | 2580 | 367 / 367 | 338 | yes / yes |
| recorded | 15 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 15 | 2 | TC | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 2 | TC | 7260 | 367 / 367 | 294 | - / - |
| recorded | 15 | 2 | TC | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 2 | TC | 13480 | 367 / 367 | 258 | - / yes |
| recorded | 15 | 2 | TC | 13980 | 367 / 367 | 257 | yes / - |
| recorded | 15 | 2 | TC | 14480 | 362 / 367 | 249 | - / - |
| recorded | 15 | 2 | TC-ST | 3650 | 367 / 367 | 335 | - / - |
| recorded | 15 | 2 | TC-ST | 7260 | 367 / 367 | 295 | - / - |
| recorded | 15 | 2 | TC-ST | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 2 | TC-ST | 13980 | 367 / 367 | 259 | yes / yes |
| recorded | 15 | 2 | TC-ST | 14480 | 367 / 367 | 254 | - / - |
| recorded | 15 | 2 | WC | 40 | 356 / 367 | 356 | yes / yes |
| recorded | 15 | 2 | WC | 3650 | 334 / 367 | 305 | - / - |
| recorded | 15 | 2 | WC | 7260 | 334 / 367 | 267 | - / - |
| recorded | 15 | 2 | WC | 10870 | 334 / 367 | 251 | - / - |
| recorded | 15 | 2 | WC | 14480 | 334 / 367 | 234 | - / - |
| recorded | 15 | 2 | WC-SB | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 2 | WC-SB | 7260 | 367 / 367 | 293 | - / - |
| recorded | 15 | 2 | WC-SB | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 2 | WC-SB | 14480 | 367 / 367 | 254 | yes / yes |
| recorded | 15 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 15 | 4 | TC | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 4 | TC | 7260 | 367 / 367 | 294 | - / - |
| recorded | 15 | 4 | TC | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 4 | TC | 14480 | 367 / 367 | 254 | yes / yes |
| recorded | 15 | 4 | TC-ST | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 4 | TC-ST | 7260 | 367 / 367 | 294 | - / - |
| recorded | 15 | 4 | TC-ST | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 4 | TC-ST | 14480 | 367 / 367 | 254 | yes / yes |
| recorded | 15 | 4 | WC | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 4 | WC | 7260 | 367 / 367 | 294 | - / - |
| recorded | 15 | 4 | WC | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 4 | WC | 14480 | 367 / 367 | 254 | yes / yes |
| recorded | 15 | 4 | WC-SB | 3650 | 367 / 367 | 334 | - / - |
| recorded | 15 | 4 | WC-SB | 7260 | 367 / 367 | 294 | - / - |
| recorded | 15 | 4 | WC-SB | 10870 | 367 / 367 | 273 | - / - |
| recorded | 15 | 4 | WC-SB | 14480 | 367 / 367 | 254 | yes / yes |
| recorded | 30 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 30 | 2 | TC | 7400 | 367 / 367 | 293 | - / - |
| recorded | 30 | 2 | TC | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 2 | TC | 22120 | 367 / 367 | 229 | - / - |
| recorded | 30 | 2 | TC | 28980 | 367 / 367 | 209 | - / yes |
| recorded | 30 | 2 | TC | 29480 | 365 / 367 | 206 | yes / - |
| recorded | 30 | 2 | TC-ST | 7400 | 367 / 367 | 294 | - / - |
| recorded | 30 | 2 | TC-ST | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 2 | TC-ST | 22120 | 367 / 367 | 228 | - / - |
| recorded | 30 | 2 | TC-ST | 28980 | 367 / 367 | 209 | - / yes |
| recorded | 30 | 2 | TC-ST | 29480 | 367 / 367 | 208 | yes / - |
| recorded | 30 | 2 | WC | 40 | 356 / 367 | 356 | yes / yes |
| recorded | 30 | 2 | WC | 7400 | 334 / 367 | 267 | - / - |
| recorded | 30 | 2 | WC | 14760 | 334 / 367 | 234 | - / - |
| recorded | 30 | 2 | WC | 22120 | 334 / 367 | 208 | - / - |
| recorded | 30 | 2 | WC | 29480 | 334 / 367 | 191 | - / - |
| recorded | 30 | 2 | WC-SB | 7400 | 367 / 367 | 292 | - / - |
| recorded | 30 | 2 | WC-SB | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 2 | WC-SB | 22120 | 367 / 367 | 226 | - / - |
| recorded | 30 | 2 | WC-SB | 29480 | 367 / 367 | 208 | yes / yes |
| recorded | 30 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| recorded | 30 | 4 | TC | 7400 | 367 / 367 | 293 | - / - |
| recorded | 30 | 4 | TC | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 4 | TC | 22120 | 367 / 367 | 228 | - / - |
| recorded | 30 | 4 | TC | 29480 | 367 / 367 | 208 | yes / yes |
| recorded | 30 | 4 | TC-ST | 7400 | 367 / 367 | 293 | - / - |
| recorded | 30 | 4 | TC-ST | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 4 | TC-ST | 22120 | 367 / 367 | 228 | - / - |
| recorded | 30 | 4 | TC-ST | 29480 | 367 / 367 | 208 | yes / yes |
| recorded | 30 | 4 | WC | 7400 | 367 / 367 | 293 | - / - |
| recorded | 30 | 4 | WC | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 4 | WC | 22120 | 367 / 367 | 228 | - / - |
| recorded | 30 | 4 | WC | 29480 | 367 / 367 | 208 | yes / yes |
| recorded | 30 | 4 | WC-SB | 7400 | 367 / 367 | 293 | - / - |
| recorded | 30 | 4 | WC-SB | 14760 | 367 / 367 | 254 | - / - |
| recorded | 30 | 4 | WC-SB | 22120 | 367 / 367 | 228 | - / - |
| recorded | 30 | 4 | WC-SB | 29480 | 367 / 367 | 208 | yes / yes |
| shuffled | 3.1 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 3.1 | 2 | TC | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 2 | TC | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 2 | TC | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 2 | TC | 2300 | 367 / 367 | 343 | yes / yes |
| shuffled | 3.1 | 2 | TC | 2580 | 359 / 367 | 331 | - / - |
| shuffled | 3.1 | 2 | TC-ST | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 2 | TC-ST | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 2 | TC-ST | 1945 | 367 / 367 | 345 | - / - |
| shuffled | 3.1 | 2 | TC-ST | 2300 | 367 / 367 | 343 | yes / yes |
| shuffled | 3.1 | 2 | TC-ST | 2580 | 366 / 367 | 339 | - / - |
| shuffled | 3.1 | 2 | WC | 40 | 356 / 367 | 356 | yes / yes |
| shuffled | 3.1 | 2 | WC | 675 | 337 / 367 | 329 | - / - |
| shuffled | 3.1 | 2 | WC | 1310 | 334 / 367 | 318 | - / - |
| shuffled | 3.1 | 2 | WC | 1945 | 334 / 367 | 313 | - / - |
| shuffled | 3.1 | 2 | WC | 2580 | 334 / 367 | 309 | - / - |
| shuffled | 3.1 | 2 | WC-SB | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 2 | WC-SB | 1310 | 367 / 367 | 349 | - / - |
| shuffled | 3.1 | 2 | WC-SB | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 2 | WC-SB | 2100 | 366 / 367 | 342 | yes / yes |
| shuffled | 3.1 | 2 | WC-SB | 2580 | 366 / 367 | 340 | - / - |
| shuffled | 3.1 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 3.1 | 4 | TC | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 4 | TC | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 4 | TC | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 4 | TC | 2580 | 367 / 367 | 339 | yes / yes |
| shuffled | 3.1 | 4 | TC-ST | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 4 | TC-ST | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 4 | TC-ST | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 4 | TC-ST | 2580 | 367 / 367 | 339 | yes / yes |
| shuffled | 3.1 | 4 | WC | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 4 | WC | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 4 | WC | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 4 | WC | 2580 | 367 / 367 | 339 | yes / yes |
| shuffled | 3.1 | 4 | WC-SB | 675 | 367 / 367 | 358 | - / - |
| shuffled | 3.1 | 4 | WC-SB | 1310 | 367 / 367 | 350 | - / - |
| shuffled | 3.1 | 4 | WC-SB | 1945 | 367 / 367 | 344 | - / - |
| shuffled | 3.1 | 4 | WC-SB | 2580 | 367 / 367 | 339 | yes / yes |
| shuffled | 15 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 15 | 2 | TC | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 2 | TC | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 2 | TC | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 2 | TC | 13480 | 367 / 367 | 263 | - / yes |
| shuffled | 15 | 2 | TC | 13980 | 367 / 367 | 262 | yes / - |
| shuffled | 15 | 2 | TC | 14480 | 365 / 367 | 254 | - / - |
| shuffled | 15 | 2 | TC-ST | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 2 | TC-ST | 7260 | 367 / 367 | 299 | - / - |
| shuffled | 15 | 2 | TC-ST | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 2 | TC-ST | 13980 | 367 / 367 | 262 | yes / yes |
| shuffled | 15 | 2 | TC-ST | 14480 | 367 / 367 | 257 | - / - |
| shuffled | 15 | 2 | WC | 40 | 355 / 367 | 355 | yes / yes |
| shuffled | 15 | 2 | WC | 3650 | 334 / 367 | 304 | - / - |
| shuffled | 15 | 2 | WC | 7260 | 334 / 367 | 270 | - / - |
| shuffled | 15 | 2 | WC | 10870 | 334 / 367 | 251 | - / - |
| shuffled | 15 | 2 | WC | 14480 | 334 / 367 | 231 | - / - |
| shuffled | 15 | 2 | WC-SB | 3650 | 367 / 367 | 333 | - / - |
| shuffled | 15 | 2 | WC-SB | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 2 | WC-SB | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 2 | WC-SB | 14480 | 367 / 367 | 257 | yes / yes |
| shuffled | 15 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 15 | 4 | TC | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 4 | TC | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 4 | TC | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 4 | TC | 14480 | 367 / 367 | 256 | yes / yes |
| shuffled | 15 | 4 | TC-ST | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 4 | TC-ST | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 4 | TC-ST | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 4 | TC-ST | 14480 | 367 / 367 | 256 | yes / yes |
| shuffled | 15 | 4 | WC | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 4 | WC | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 4 | WC | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 4 | WC | 14480 | 367 / 367 | 256 | yes / yes |
| shuffled | 15 | 4 | WC-SB | 3650 | 367 / 367 | 334 | - / - |
| shuffled | 15 | 4 | WC-SB | 7260 | 367 / 367 | 298 | - / - |
| shuffled | 15 | 4 | WC-SB | 10870 | 367 / 367 | 278 | - / - |
| shuffled | 15 | 4 | WC-SB | 14480 | 367 / 367 | 256 | yes / yes |
| shuffled | 30 | 2 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 30 | 2 | TC | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 2 | TC | 14760 | 367 / 367 | 256 | - / - |
| shuffled | 30 | 2 | TC | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 2 | TC | 28980 | 367 / 367 | 208 | - / yes |
| shuffled | 30 | 2 | TC | 29480 | 365 / 367 | 206 | yes / - |
| shuffled | 30 | 2 | TC-ST | 7400 | 367 / 367 | 298 | - / - |
| shuffled | 30 | 2 | TC-ST | 14760 | 367 / 367 | 257 | - / - |
| shuffled | 30 | 2 | TC-ST | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 2 | TC-ST | 28980 | 367 / 367 | 209 | - / yes |
| shuffled | 30 | 2 | TC-ST | 29480 | 367 / 367 | 208 | yes / - |
| shuffled | 30 | 2 | WC | 40 | 355 / 367 | 355 | yes / yes |
| shuffled | 30 | 2 | WC | 7400 | 334 / 367 | 269 | - / - |
| shuffled | 30 | 2 | WC | 14760 | 334 / 367 | 231 | - / - |
| shuffled | 30 | 2 | WC | 22120 | 334 / 367 | 200 | - / - |
| shuffled | 30 | 2 | WC | 29480 | 334 / 367 | 193 | - / - |
| shuffled | 30 | 2 | WC-SB | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 2 | WC-SB | 14760 | 367 / 367 | 255 | - / - |
| shuffled | 30 | 2 | WC-SB | 22120 | 367 / 367 | 221 | - / - |
| shuffled | 30 | 2 | WC-SB | 29480 | 367 / 367 | 208 | yes / yes |
| shuffled | 30 | 4 | ED-S | None | 367 / 367 | 367 | - / - |
| shuffled | 30 | 4 | TC | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 4 | TC | 14760 | 367 / 367 | 256 | - / - |
| shuffled | 30 | 4 | TC | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 4 | TC | 29480 | 367 / 367 | 208 | yes / yes |
| shuffled | 30 | 4 | TC-ST | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 4 | TC-ST | 14760 | 367 / 367 | 256 | - / - |
| shuffled | 30 | 4 | TC-ST | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 4 | TC-ST | 29480 | 367 / 367 | 208 | yes / yes |
| shuffled | 30 | 4 | WC | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 4 | WC | 14760 | 367 / 367 | 256 | - / - |
| shuffled | 30 | 4 | WC | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 4 | WC | 29480 | 367 / 367 | 208 | yes / yes |
| shuffled | 30 | 4 | WC-SB | 7400 | 367 / 367 | 297 | - / - |
| shuffled | 30 | 4 | WC-SB | 14760 | 367 / 367 | 256 | - / - |
| shuffled | 30 | 4 | WC-SB | 22120 | 367 / 367 | 223 | - / - |
| shuffled | 30 | 4 | WC-SB | 29480 | 367 / 367 | 208 | yes / yes |

